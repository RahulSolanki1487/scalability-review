#!/usr/bin/env python3
"""Turn traffic and growth parameters into capacity targets.

Usage: python capacity.py params.json > capacity.json
Stdlib only. All outputs are rules of thumb; figures that depend on the
per-instance RPS guess are marked unverified until you measure it.
"""
import json
import math
import sys


def num(params, key, default=None):
    value = params.get(key, default)
    return default if value is None else float(value)


def main(path):
    with open(path, encoding="utf-8") as f:
        p = json.load(f)

    notes = []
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
        "notes": notes,
        "disclaimer": "Thresholds are rules of thumb. Calibrate with load tests.",
    }
    json.dump(out, sys.stdout, indent=2)
    print()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
