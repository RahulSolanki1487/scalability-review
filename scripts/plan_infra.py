#!/usr/bin/env python3
"""Plan hosting for an app that is not deployed yet, compared across Azure, AWS and self-hosted.

Usage: python plan_infra.py params.json [infrastructure.json] > infra-plan.json
Stdlib only. Reads references/hosting-options.json. Stages (launch, growth, target) come from the
same capacity numbers as capacity.py. Rules of thumb only, no prices: each option lists the cost
drivers to check against the budget, and the reviewer must confirm every service is currently
offered. Options above the team's operations capacity are listed under `avoid` with the reason.
"""
import json
import os
import sys

from capacity import build
from infra_inputs import load_infrastructure, value

CATALOG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "references", "hosting-options.json")
OPS_RANK = {"low": 0, "medium": 1, "high": 2}
CLOUDS = ("azure", "aws", "selfhosted")
MIN_INSTANCES = 2  # heuristic: one instance can restart or fail while the other serves
GROWTH_STAGE_MULTIPLIER = 3.0


def load_catalog(path=CATALOG):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def ops_capacity(infra, params):
    """Return (level, source). An explicit answer wins; otherwise derive it from team size."""
    explicit = value(infra, "constraints.ops_capacity")
    if explicit in OPS_RANK:
        return explicit, "given"
    team = params.get("team_size")
    if team is None:
        return "low", "assumed (team size unknown)"
    team = float(team)
    return ("low" if team <= 2 else "medium" if team <= 6 else "high"), f"derived from team_size {team:g}"


def choose(options, allowed, engine):
    """Split options into a primary pick, alternatives and options to avoid (with the reason)."""
    usable, avoid = [], []
    for o in options:
        if engine and o.get("engines") and engine not in o["engines"]:
            avoid.append({"service": o["service"], "why": f"does not support {engine}"})
        elif OPS_RANK[o["ops"]] > OPS_RANK[allowed]:
            avoid.append({"service": o["service"], "why": f"needs {o['ops']} operations capacity; yours is {allowed}"})
        else:
            usable.append(o)
    result = {"primary": usable[0] if usable else None, "also": usable[1:], "avoid": avoid}
    if not usable:
        fallback = [o for o in options if not (engine and o.get("engines") and engine not in o["engines"])]
        result["closest"] = min(fallback, key=lambda o: OPS_RANK[o["ops"]]) if fallback else None
    return result


def stage_defs(growth):
    stages = [("Launch", 1.0)]
    if growth > GROWTH_STAGE_MULTIPLIER:
        stages.append(("Growth", GROWTH_STAGE_MULTIPLIER))
    if growth > 1:
        stages.append(("Target", growth))
    return stages


def status(flag, include_when_recommended=True):
    s = flag["status"]
    if s == "recommended" and include_when_recommended:
        return "include", flag["reason"]
    if s == "candidate":
        return "consider", flag["reason"]
    return "not_yet", flag["reason"]


def stage_components(index, flags, has_frontend):
    comps = [
        {"component": "compute", "status": "include", "why": f"At least {MIN_INSTANCES} instances; autoscaling: " + flags["needs_autoscaling"]["reason"]
         if flags["needs_autoscaling"]["status"] == "recommended" else f"At least {MIN_INSTANCES} instances."},
        {"component": "database", "status": "include", "why": "Managed where operations capacity is low; scale the tier up before adding replicas."},
        {"component": "observability", "status": "include", "why": "Without metrics and a load test every capacity figure stays unverified."},
    ]
    for comp, flag in (("cache", "needs_cache"), ("queue", "needs_queue")):
        st, why = status(flags[flag])
        comps.append({"component": comp, "status": st, "why": why})
    if has_frontend:
        comps.append({"component": "cdn", "status": "consider" if index == 0 else "include",
                      "why": "Static assets served by a CDN offload the app; at launch only if users are spread across regions."})
    else:
        comps.append({"component": "cdn", "status": "not_yet", "why": "No frontend assets served by this app."})
    replica_status, replica_why = status(flags["needs_read_replica"])
    comps.append({"component": "database_replica", "status": replica_status if replica_status != "include" else "consider", "why": replica_why})
    return comps


def build_plan(params, infra, catalog):
    level, source = ops_capacity(infra, params)
    engine = (value(infra, "database.engine") or params.get("database_engine") or "") or None
    engine = engine.lower() if engine else None
    has_frontend = params.get("has_frontend", True)
    notes = ["Rules of thumb, not measurements. Confirm with a load test before committing to a tier.",
             "No prices are given. Check each option's cost drivers against current provider pricing and monthly_budget_usd.",
             "Confirm every service named here is currently offered and not in maintenance or retirement on the provider's site; names and products change."]
    if "has_frontend" not in params:
        notes.append("has_frontend not given: assumed the app serves frontend assets (affects the CDN row).")
    if not engine:
        notes.append("database_engine not given: the first database option per provider is shown; choose by engine (postgres, mysql, sqlserver, mongodb, nosql).")
    if source != "given":
        notes.append(f"ops_capacity {level} is {source}; ask the user and set constraints.ops_capacity.")
    if params.get("monthly_budget_usd") is not None:
        notes.append(f"Budget ${float(params['monthly_budget_usd']):,.0f} per month: compare it with the cost drivers of the chosen options at each stage.")

    stages, used = [], set()
    for idx, (name, mult) in enumerate(stage_defs(float(params.get("growth_multiplier", 1) or 1))):
        cap = build(dict(params, growth_multiplier=mult), infra)
        t, inputs = cap["targets"], cap["inputs"]
        instances = max(t["instances_needed"], MIN_INSTANCES)
        comps = stage_components(idx, cap["flags"], has_frontend)
        used |= {c["component"] for c in comps if c["status"] in ("include", "consider")}
        stages.append({
            "name": name, "growth_multiplier": mult, "target_rps": t["target_rps"], "instances": instances,
            "db_connections": round(instances * float(params.get("db_pool_size_per_instance", 10))),
            "verified": inputs["rps_per_instance_verified"], "components": comps,
            "move_up_when": ("Load test on the current setup shows p95 above your goal "
                             f"({inputs['p95_latency_s']}s) or errors rising at {t['target_rps']} RPS."
                             if name != "Target" else "This is the planned end state; keep re-measuring as traffic grows.")})
    components = {}
    for key, comp in catalog["components"].items():
        if key not in used:
            continue
        components[key] = {"label": comp["label"], "clouds": {c: choose(comp["options"][c], level, engine) for c in CLOUDS}}
    if "database_replica" in used:
        components["database"]["note"] = "Read replicas use the same database service; add them only after paging, indexes and caching."
    preferred = value(infra, "constraints.vendor_preference")
    providers = {c: dict(catalog["providers"][c], preferred=(preferred == c)) for c in CLOUDS}
    spof = [c for c, v in components.get("compute", {"clouds": {}})["clouds"].items()
            if v["primary"] and v["primary"].get("single_point_of_failure")]
    for c in spof:
        notes.append(f"{providers[c]['label']}: the lowest-operations compute option is a single machine, so the {MIN_INSTANCES}-instance minimum is not met; "
                     "raise ops capacity or choose a managed platform for anything availability matters for.")
    return {"mode": "greenfield",
            "inputs": {"ops_capacity": level, "ops_capacity_source": source, "vendor_preference": preferred,
                       "region": value(infra, "constraints.region"), "compliance": value(infra, "constraints.compliance"),
                       "team_size": params.get("team_size"), "database_engine": engine, "has_frontend": has_frontend},
            "stages": stages, "components": components, "providers": providers,
            "excluded": catalog.get("excluded", []), "checklist": catalog["checklist"], "notes": notes}


def main(params_path, infra_path=None):
    with open(params_path, encoding="utf-8") as f:
        params = json.load(f)
    infra = load_infrastructure(infra_path) if infra_path else {}
    json.dump(build_plan(params, infra, load_catalog()), sys.stdout, indent=2)
    print()


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    main(*sys.argv[1:])
