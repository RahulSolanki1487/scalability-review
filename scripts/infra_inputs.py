#!/usr/bin/env python3
"""Load and check infrastructure.json and list the questions still unanswered.

Usage: python infra_inputs.py [infrastructure.json] [cloud] > infra-questions.json
Stdlib only. Output: {"provided": {...}, "errors": [...], "missing": [question, ...]}.

Meaning of a key: absent = not asked yet; null = the user said "unknown" (do not ask again).
Other scripts import load_infrastructure() and get().
"""
import json
import os
import sys

SECTIONS = ("compute", "database", "cache", "queue", "cdn", "measured")
SERVICES = {
    "azure": ["app_service", "container_apps", "aks", "vm", "functions"],
    "aws": ["ecs", "eks", "ec2", "lambda", "elastic_beanstalk"],
    "selfhosted": ["vm", "docker_compose", "kubernetes"],
}
# path, prompt, type, optional `when` = (other path, required value)
QUESTIONS = [
    {"path": "compute.service", "type": "str", "prompt": "What runs the app today?", "options_by_cloud": SERVICES},
    {"path": "compute.sku", "type": "str", "prompt": "Instance size or plan (e.g. the App Service plan, container CPU/memory, VM size)?"},
    {"path": "compute.instances", "type": "int", "prompt": "How many app instances run at peak today?"},
    {"path": "compute.autoscale.enabled", "type": "bool", "prompt": "Is autoscaling configured?"},
    {"path": "compute.autoscale.min", "type": "int", "prompt": "Autoscale minimum instances?", "when": ("compute.autoscale.enabled", True)},
    {"path": "compute.autoscale.max", "type": "int", "prompt": "Autoscale maximum instances?", "when": ("compute.autoscale.enabled", True)},
    {"path": "database.engine", "type": "str", "prompt": "Database engine (postgres, mysql, sqlserver, mongodb, ...)?"},
    {"path": "database.service", "type": "str", "prompt": "Managed service or self-run (e.g. flexible_server, azure_sql, rds, self_hosted)?"},
    {"path": "database.sku", "type": "str", "prompt": "Database tier or size?"},
    {"path": "database.max_connections", "type": "int", "prompt": "Maximum connections the database allows (from its tier or settings)?"},
    {"path": "database.read_replicas", "type": "int", "prompt": "How many read replicas exist (0 if none)?"},
    {"path": "database.pooler", "type": "str", "prompt": "Is a connection pooler in front of it (pgbouncer, rds_proxy, none)?"},
    {"path": "cache.present", "type": "bool", "prompt": "Is there a shared cache such as Redis?"},
    {"path": "cache.service", "type": "str", "prompt": "Which cache service and tier?", "when": ("cache.present", True)},
    {"path": "queue.present", "type": "bool", "prompt": "Is there a message queue or job broker?"},
    {"path": "queue.service", "type": "str", "prompt": "Which queue service?", "when": ("queue.present", True)},
    {"path": "cdn.present", "type": "bool", "prompt": "Is there a CDN or edge layer for static assets?"},
    {"path": "cdn.service", "type": "str", "prompt": "Which CDN or edge service?", "when": ("cdn.present", True)},
    {"path": "measured.rps_per_instance", "type": "num", "prompt": "Measured sustainable RPS per instance from a load test (null if never measured)?"},
    {"path": "measured.p95_latency_s", "type": "num", "prompt": "Measured p95 latency in seconds at peak?"},
    {"path": "measured.cpu_percent_at_peak", "type": "num", "prompt": "App CPU percent at today's peak?"},
    {"path": "measured.monthly_cost_usd", "type": "num", "prompt": "Current monthly infrastructure cost in USD?"},
]
TYPES = {"str": (str,), "int": (int,), "num": (int, float), "bool": (bool,)}


def get(data, path):
    """Return (found, value) for a dotted path."""
    node = data
    for part in path.split("."):
        if not isinstance(node, dict) or part not in node:
            return False, None
        node = node[part]
    return True, node


def value(data, path):
    return get(data, path)[1]


def validate(data):
    errors = []
    if not isinstance(data, dict):
        return ["infrastructure.json must be a JSON object"]
    for key in data:
        if key not in SECTIONS and not key.startswith("_"):
            errors.append(f"unknown top-level key '{key}' (expected one of {', '.join(SECTIONS)})")
    for q in QUESTIONS:
        found, val = get(data, q["path"])
        if not found or val is None:
            continue
        ok = isinstance(val, TYPES[q["type"]])
        if q["type"] in ("int", "num") and isinstance(val, bool):
            ok = False
        if not ok:
            errors.append(f"{q['path']} must be {q['type']}, got {val!r}")
        elif q["type"] in ("int", "num") and val < 0:
            errors.append(f"{q['path']} must not be negative")
    return errors


def load_infrastructure(path):
    """Read and validate a file; exit with a readable message when it is invalid."""
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, json.JSONDecodeError) as exc:
        sys.exit(f"cannot read {path}: {exc}")
    errors = validate(data)
    if errors:
        sys.exit("invalid infrastructure file:\n- " + "\n- ".join(errors))
    return data


def missing_questions(data, cloud=None):
    out = []
    for q in QUESTIONS:
        if get(data, q["path"])[0]:
            continue
        when = q.get("when")
        if when and get(data, when[0])[1] != when[1]:
            continue
        item = {"path": q["path"], "prompt": q["prompt"], "type": q["type"]}
        options = q.get("options_by_cloud", {}).get(cloud)
        if options:
            item["options"] = options
        out.append(item)
    return out


def main(argv):
    path = argv[1] if len(argv) > 1 else None
    cloud = argv[2].lower() if len(argv) > 2 else None
    data, errors = {}, []
    if path and os.path.exists(path):
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
        except json.JSONDecodeError as exc:
            sys.exit(f"cannot parse {path}: {exc}")
        errors = validate(data)
    json.dump({"provided": data, "errors": errors,
               "missing": missing_questions(data, cloud) if not errors else [],
               "note": "absent = ask; null = user said unknown. Ask every missing question in one message and offer 'unknown' as an answer."},
              sys.stdout, indent=2)
    print()
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
