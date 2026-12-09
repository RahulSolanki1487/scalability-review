#!/usr/bin/env python3
"""Read Bicep and Terraform files into facts and hints about scale.

Usage: python iac_facts.py <repo-path> > iac.json
Stdlib only. Text heuristics, not a parser: it reads the resource blocks it knows (see PARSERS)
and reports what the template says. Modules, loops and parameters are not followed, so a value
that comes from a parameter is "unknown", never guessed. Every hint is a candidate to confirm.

Add a file type by adding a parser to PARSERS; add a hint by adding a function to RULES.
"""
import json
import os
import re
import sys

SKIP_DIRS = {".git", "node_modules", "bin", "obj", "dist", "build", ".terraform", "vendor", "scalability-review"}
MAX_READ = 400_000
SMALL_DB = re.compile(r"(?i)\b(basic|free|b_gen5_1|db\.t[234]g?\.(micro|small|nano)|micro)\b")


def blocks(text, start_re):
    """Yield (match, body) where body is the text from one resource header to the next."""
    heads = list(start_re.finditer(text))
    for i, m in enumerate(heads):
        end = heads[i + 1].start() if i + 1 < len(heads) else len(text)
        yield m, text[m.end():end]


def num(body, key):
    m = re.search(rf"\b{key}\s*[:=]\s*'?(\d+)'?", body)
    return int(m.group(1)) if m else None


def flag(body, key):
    m = re.search(rf"\b{key}\s*[:=]\s*(true|false)\b", body, re.I)
    return None if not m else m.group(1).lower() == "true"


def flag_state(body, key):
    """True or False when the template says so, "unknown" when the value comes from a parameter, None when the key is absent."""
    on = flag(body, key)
    if on is not None:
        return on
    return "unknown" if re.search(rf"\b{key}\s*[:=]", body) else None


def parse_bicep(text):
    f = new_facts("azure")
    for m, body in blocks(text, re.compile(r"^resource\s+(\w+)\s+'([^'@]+)@[^']*'", re.M)):
        kind = m.group(2).lower()
        if kind == "microsoft.web/serverfarms":
            sku = re.search(r"sku\s*:\s*\{[^}]*name\s*:\s*'([^']+)'", body)
            f["compute"].append({"resource": f"app service plan {m.group(1)}", "sku": sku.group(1) if sku else None,
                                 "instances": num(body, "capacity")})
        elif kind == "microsoft.web/sites":
            f["health_check"] = bool(re.search(r"healthCheckPath\s*:", body)) and flag(body, "alwaysOn") is not False
        elif kind == "microsoft.insights/autoscalesettings":
            f["autoscale"] = True
        elif kind == "microsoft.sql/servers/databases":
            sku = re.search(r"sku\s*:\s*\{[^}]*name\s*:\s*'([^']+)'", body)
            tier = re.search(r"tier\s*:\s*'([^']+)'", body)
            f["database"].append({"resource": "azure sql database", "sku": sku.group(1) if sku else None,
                                  "small": bool(SMALL_DB.search((tier.group(1) if tier else "") + " " + (sku.group(1) if sku else ""))),
                                  "redundant": flag_state(body, "zoneRedundant"), "backups": None})
        elif kind == "microsoft.storage/storageaccounts":
            if flag(body, "allowBlobPublicAccess") is True:
                f["public"].append("storage account allows public blob access")
        elif kind in ("microsoft.insights/components", "microsoft.insights/metricalerts", "microsoft.operationalinsights/workspaces"):
            f["monitoring"] = True
    return f


def parse_terraform(text):
    f = new_facts("aws")
    for m, body in blocks(text, re.compile(r'^resource\s+"(\w+)"\s+"([^"]+)"', re.M)):
        kind = m.group(1)
        if kind == "aws_instance":
            t = re.search(r'instance_type\s*=\s*"([^"]+)"', body)
            f["compute"].append({"resource": f"ec2 instance {m.group(2)}", "sku": t.group(1) if t else None, "instances": 1})
        elif kind == "aws_ecs_service":
            f["compute"].append({"resource": f"ecs service {m.group(2)}", "sku": None, "instances": num(body, "desired_count")})
        elif kind == "aws_autoscaling_group":
            lo, hi = num(body, "min_size"), num(body, "max_size")
            f["compute"].append({"resource": "auto scaling group", "sku": None, "instances": lo})
            if lo is not None and hi is not None and hi > lo:
                f["autoscale"] = True
            if re.search(r'health_check_type\s*=\s*"ELB"', body):
                f["health_check"] = True
        elif kind in ("aws_appautoscaling_target", "aws_appautoscaling_policy"):
            f["autoscale"] = True
        elif kind == "aws_db_instance":
            cls = re.search(r'instance_class\s*=\s*"([^"]+)"', body)
            f["database"].append({"resource": "rds instance", "sku": cls.group(1) if cls else None,
                                  "small": bool(cls and SMALL_DB.search(cls.group(1))),
                                  "redundant": flag_state(body, "multi_az"), "backups": num(body, "backup_retention_period")})
            if flag(body, "publicly_accessible") is True:
                f["public"].append("database is publicly accessible")
        elif kind in ("aws_s3_bucket_acl", "aws_s3_bucket"):
            if re.search(r'acl\s*=\s*"public-read(-write)?"', body):
                f["public"].append("bucket ACL is public-read")
        elif kind in ("aws_cloudwatch_metric_alarm", "aws_cloudwatch_dashboard"):
            f["monitoring"] = True
    return f


def parse_bicepparam(text):
    """A .bicepparam file picks values for a template (a size profile, an environment): record them as facts."""
    f = new_facts("azure")
    f["parameters"] = dict(re.findall(r"^param\s+(\w+)\s*=\s*'?([^'\s/]+)'?", text, re.M))
    return f


PARSERS = {".bicep": parse_bicep, ".tf": parse_terraform, ".bicepparam": parse_bicepparam}


def new_facts(provider):
    return {"provider": provider, "compute": [], "database": [], "public": [],
            "autoscale": False, "health_check": None, "monitoring": False}


def merge(parts):
    out = {"files": [], "providers": [], "compute": [], "database": [], "public": [], "parameters": {},
           "autoscale": False, "health_check": None, "monitoring": False}
    for rel, f in parts:
        out["files"].append(rel)
        if f["provider"] not in out["providers"]:
            out["providers"].append(f["provider"])
        for k in ("compute", "database", "public"):
            out[k] += f[k]
        if f.get("parameters"):
            out["parameters"][rel] = f["parameters"]
        out["autoscale"] = out["autoscale"] or f["autoscale"]
        out["monitoring"] = out["monitoring"] or f["monitoring"]
        if f["health_check"] is not None:
            out["health_check"] = bool(out["health_check"]) or f["health_check"]
    return out


# ---- hint rules: each takes the merged facts and returns hint texts (id, text) ----
def rule_single(f):
    one = [c for c in f["compute"] if c["instances"] is not None and c["instances"] <= 1]
    return [("IAC-SINGLE", f"{c['resource']} runs {c['instances']} instance(s){' (' + c['sku'] + ')' if c['sku'] else ''}: no redundancy during a failure or deploy") for c in one]


def rule_autoscale(f):
    return [("IAC-AUTOSCALE", "no autoscale setting or scaling group range is defined, so a spike cannot add instances")] if f["compute"] and not f["autoscale"] else []


def rule_health(f):
    return [("IAC-HEALTH", "Azure App Service has no healthCheckPath or alwaysOn is off: cold starts and dead instances stay in rotation")] \
        if "azure" in f["providers"] and f["health_check"] is False else []


def rule_db_tier(f):
    return [("IAC-DBTIER", f"{d['resource']} is on a small tier ({d['sku']})") for d in f["database"] if d["small"]]


def rule_db_ha(f):
    return [("IAC-DBHA", f"{d['resource']} is not zone redundant / multi-AZ") for d in f["database"] if d["redundant"] in (False, None)]


def rule_backup(f):
    return [("IAC-BACKUP", f"{d['resource']} has automated backups off (retention 0)") for d in f["database"] if d["backups"] == 0]


def rule_public(f):
    return [("IAC-PUBLIC", p) for p in f["public"]]


def rule_monitor(f):
    return [("IAC-MONITOR", "no alarms or monitoring resource is defined, so nobody is told when latency or errors rise")] if f["compute"] and not f["monitoring"] else []


RULES = [rule_single, rule_autoscale, rule_health, rule_db_tier, rule_db_ha, rule_backup, rule_public, rule_monitor]


def collect(root):
    """Return the facts for every Bicep and Terraform file under root, with hints, or None if there are none."""
    root = os.path.abspath(root)
    parts = []
    for dp, dns, fns in os.walk(root):
        dns[:] = [d for d in dns if d not in SKIP_DIRS]
        for fn in sorted(fns):
            parser = PARSERS.get(os.path.splitext(fn)[1].lower())
            if not parser:
                continue
            full = os.path.join(dp, fn)
            try:
                with open(full, encoding="utf-8", errors="ignore") as fh:
                    text = fh.read(MAX_READ)
            except OSError:
                continue
            parts.append((os.path.relpath(full, root).replace(os.sep, "/"), parser(text)))
    if not parts:
        return None
    facts = merge(parts)
    # Hints are reported against the first IaC file: the facts are merged across files.
    facts["hints"] = [{"id": i, "file": facts["files"][0], "text": t} for rule in RULES for i, t in rule(facts)]
    facts["note"] = ("Candidates from text heuristics: modules, loops and parameters are not followed. A value that comes from a parameter or a "
                     "profile variable is unknown (see `parameters` for what the .bicepparam files select). Read the template before reporting.")
    return facts


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    json.dump(collect(sys.argv[1]), sys.stdout, indent=2)
    print()
