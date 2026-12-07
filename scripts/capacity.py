#!/usr/bin/env python3
"""Turn traffic and growth parameters into capacity targets.

Usage: python capacity.py params.json [infrastructure.json] > capacity.json
With an infrastructure file, measured RPS per instance, p95 latency and the database connection
limit replace guesses (and say so in notes), current instances give a gap to the target, and
components that already exist (cache, queue, replicas, autoscale) are not recommended again.
Stdlib only. All outputs are rules of thumb; figures that depend on the
per-instance RPS guess are marked unverified until you measure it.
"""
import json
import math
import sys

from infra_inputs import load_infrastructure, value

# (flag, infrastructure path, predicate on its value, reason). Existing infrastructure retires a recommendation.
EXISTING = [
    ("needs_cache", "cache.present", lambda v: v is True, "A shared cache already exists; check it is used on the hot reads."),
    ("needs_queue", "queue.present", lambda v: v is True, "A queue already exists; check deferrable work uses it."),
    ("needs_read_replica", "database.read_replicas", lambda v: bool(v), "Read replicas already exist; check reads are routed to them."),
    ("needs_autoscaling", "compute.autoscale.enabled", lambda v: v is True, "Autoscaling is already enabled; verify the rules and the scale-out time against spike length."),
]
# (params key, infrastructure path): the measured value wins over params.json
MEASURED = [("rps_per_instance", "measured.rps_per_instance"), ("p95_latency_s", "measured.p95_latency_s"),
            ("db_max_connections", "database.max_connections")]


def num(params, key, default=None):
    value = params.get(key, default)
    return default if value is None else float(value)


def apply_infrastructure(p, infra, notes):
    """Copy measured infrastructure values into params; note any that replace a different params value."""
    p = dict(p)
    for key, path in MEASURED:
        v = value(infra, path)
        if v is None:
            continue
        if p.get(key) is not None and float(p[key]) != float(v):
            notes.append(f"{key}: infrastructure file says {v}, params.json says {p[key]}; using the infrastructure file")
        p[key] = v
    return p


def build(p, infra):
    """Compute the capacity document from a params dict and an infrastructure dict (no I/O)."""
    notes = []
    p = apply_infrastructure(p, infra, notes)
    spiky = str(p.get("traffic_shape", "spiky")).lower() == "spiky"
    workload = str(p.get("workload", "read_heavy")).lower()

    peak_rps = p.get("peak_rps")
    if peak_rps is None:
        users = num(p, "peak_concurrent_users")
        if users is None:
            sys.exit("params need peak_rps or peak_concurrent_users")
        think = num(p, "think_time_s", 10)
        peak_rps = users / think
        notes.append(f"peak_rps estimated as users / think_time ({users:.0f} / {think:.0f}s)")
    peak_rps = float(peak_rps)

    growth = num(p, "growth_multiplier", 1)
    headroom_given = p.get("headroom") is not None
    headroom = num(p, "headroom", 0.5 if spiky else 0.3)
    if not headroom_given:
        notes.append(f"headroom not given: default {int(headroom * 100)}% for {'spiky' if spiky else 'steady'} traffic "
                     "(ask the user; it multiplies the target)")
    p95 = num(p, "p95_latency_s", 0.2)
    per_instance = p.get("rps_per_instance")
    per_instance_verified = per_instance is not None
    per_instance = float(per_instance) if per_instance_verified else 100.0
    if not per_instance_verified:
        notes.append("rps_per_instance not given: assumed 100 (unverified, measure with a load test)")
    pool = num(p, "db_pool_size_per_instance", 10)
    db_max = p.get("db_max_connections")

    target_rps = peak_rps * growth * (1 + headroom)
    in_flight = target_rps * p95
    instances = math.ceil(target_rps / per_instance)
    db_conns = instances * pool

    rows_now = num(p, "data_rows_now")
    per_month = num(p, "data_growth_per_month", 0)
    horizon = num(p, "horizon_months", 12)
    rows_horizon = None if rows_now is None else rows_now + per_month * horizon
    if rows_now is None:
        notes.append("data_rows_now not given: data checks have lower confidence")

    deferrable = p.get("has_deferrable_work")  # True, False or absent (unknown)
    team = p.get("team_size")
    small_team = team is not None and float(team) <= 2

    def flag(status, reason):
        return {"status": status, "reason": reason}

    def threshold_flag(met, confirmed, over, under, unknown):
        """not_needed below the threshold; recommended once confirmed; candidate until the code confirms it."""
        if not met:
            return flag("not_needed", under)
        if confirmed is True:
            return flag("recommended", over)
        return flag("candidate", unknown)

    replica_reason = ("Target above 1,000 RPS on a read-heavy workload. Try paging, indexes and caching first; "
                      "a replica adds cost and operational work" + (" (small team)." if small_team else "."))
    flags = {
        "needs_read_replica": threshold_flag(
            target_rps > 1000 and workload == "read_heavy", None, "", "Below 1,000 RPS or not read-heavy.", replica_reason),
        "needs_partitioning": threshold_flag(
            bool(rows_horizon and rows_horizon > 50_000_000), True,
            "A table is projected above 50,000,000 rows at the horizon.", "No table projected above 50,000,000 rows.", ""),
        "needs_queue": threshold_flag(
            target_rps > 500, deferrable,
            "Target above 500 RPS and deferrable work (email, reports, file processing, webhooks) is confirmed.",
            "Target is at or below 500 RPS.",
            "Target above 500 RPS, but deferrable work is not confirmed. Read the code, then set has_deferrable_work "
            "(true or false) and re-run." if deferrable is None else "Target above 500 RPS, but the repo has no deferrable work."),
        "needs_cache": threshold_flag(
            target_rps > 200, None, "", "Target is at or below 200 RPS.",
            "Target above 200 RPS. Recommend only if hot endpoints repeat identical reads; confirm in code."),
        "needs_autoscaling": threshold_flag(
            spiky or growth >= 3, True, "Spiky traffic or growth of 3x or more.", "Steady traffic and growth under 3x.", ""),
        "db_connections_over_limit": threshold_flag(
            bool(db_max and db_conns > 0.8 * float(db_max)), True,
            "Estimated connections exceed 80% of db_max_connections (estimate rests on unverified per-instance RPS).",
            "Within 80% of db_max_connections, or the limit was not given.", ""),
    }
    if deferrable is False and flags["needs_queue"]["status"] == "candidate":
        flags["needs_queue"] = flag("not_needed", "Target above 500 RPS, but the repo has no deferrable work.")
    for name, ipath, applies, reason in EXISTING:
        if flags[name]["status"] != "not_needed" and applies(value(infra, ipath)):
            flags[name] = flag("not_needed", reason)

    current = None
    now = value(infra, "compute.instances")
    if now is not None:
        current = {"instances": now, "instances_gap": instances - int(now),
                   "capacity_rps_now": round(now * per_instance, 1), "verified": per_instance_verified}
    cost = value(infra, "measured.monthly_cost_usd")
    budget = p.get("monthly_budget_usd")
    if cost is not None and budget is not None:
        notes.append(f"current cost ${cost:,.0f} of ${float(budget):,.0f} monthly budget; scaling to the target must fit the remaining ${float(budget) - cost:,.0f}")

    out = {
        "inputs": {"peak_rps": peak_rps, "growth_multiplier": growth, "headroom": headroom,
                   "headroom_source": "given" if headroom_given else "default", "p95_latency_s": p95, "rps_per_instance": per_instance,
                   "rps_per_instance_verified": per_instance_verified},
        "targets": {
            "target_rps": round(target_rps, 1),
            "requests_in_flight": round(in_flight, 1),
            "instances_needed": instances,
            "db_connections": round(db_conns),
            "rows_at_horizon": None if rows_horizon is None else round(rows_horizon),
        },
        "unverified": [] if per_instance_verified else ["instances_needed", "db_connections"],
        "flags": flags,
        "infrastructure_used": bool(infra),
        "current": current,
        "notes": notes,
        "disclaimer": "Thresholds are rules of thumb. Calibrate with load tests.",
    }
    return out


def main(path, infra_path=None):
    with open(path, encoding="utf-8") as f:
        p = json.load(f)
    infra = load_infrastructure(infra_path) if infra_path else {}
    json.dump(build(p, infra), sys.stdout, indent=2)
    print()


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    main(*sys.argv[1:])
