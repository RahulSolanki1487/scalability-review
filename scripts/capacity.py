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
    headroom = num(p, "headroom", 1.0 if spiky else 0.3)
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

    deferrable = bool(p.get("has_deferrable_work", True))
    flags = {
        "needs_read_replica": target_rps > 1000 and workload == "read_heavy",
        "needs_partitioning": bool(rows_horizon and rows_horizon > 50_000_000),
        "needs_queue": target_rps > 500 and deferrable,
        "needs_cache": target_rps > 200,
        "needs_autoscaling": spiky or growth >= 3,
        "db_connections_over_limit": bool(db_max and db_conns > 0.8 * float(db_max)),
    }

    out = {
        "inputs": {"peak_rps": peak_rps, "growth_multiplier": growth, "headroom": headroom,
                   "p95_latency_s": p95, "rps_per_instance": per_instance,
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
