#!/usr/bin/env python3
"""Smoke tests: planted problems are found, capacity math is right, report renders.
Run: python tests/run_tests.py   (from the repo root)"""
import json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = sys.executable
fixture = os.path.join(ROOT, "tests", "fixtures", "node-api")


def run(*args):
    return subprocess.run([PY, *args], capture_output=True, text=True, check=True).stdout


def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        check.failed = True
check.failed = False

cap = json.loads(run(os.path.join(ROOT, "scripts", "capacity.py"), os.path.join(ROOT, "examples", "params.json")))
t = cap["targets"]
check("target_rps = 400 x 10 x 1.3 = 5200", t["target_rps"] == 5200.0)
check("instances = ceil(5200/200) = 26", t["instances_needed"] == 26)
check("rows at horizon = 29,000,000", t["rows_at_horizon"] == 29_000_000)
check("per-instance verified so nothing flagged unverified", cap["unverified"] == [])

inv = json.loads(run(os.path.join(ROOT, "scripts", "inventory.py"), fixture))
check("inventory detects node", "node" in inv["stacks"])
check("inventory flags missing queue", any("queue" in h for h in inv["absence_hints"]))

sig = json.loads(run(os.path.join(ROOT, "scripts", "scan_signals.py"), fixture))
ids = set(sig["counts"])
for pid in ["APP-BLOCK", "APP-STATE", "DATA-N1", "DATA-UNBOUNDED", "APP-LOOPAWAIT", "FE-BUNDLE"]:
    check("scanner finds " + pid, pid in ids)

check("scanner skips __tests__ dir", not any("__tests__" in h["file"] for h in sig["hits"]))
check("scanner reports skipped test files", sig["skipped_test_files"] >= 1)

jsig = json.loads(run(os.path.join(ROOT, "scripts", "scan_signals.py"), os.path.join(ROOT, "tests", "fixtures", "java-api")))
jfiles = {h["file"] for h in jsig["hits"] if h["id"] == "DATA-UNBOUNDED"}
check("java: production findAll() is flagged", jfiles == {"src/main/java/demo/Svc.java"})
check("java: *Test.java and *IT.java are skipped", jsig["skipped_test_files"] == 2)

rank = os.path.join(ROOT, "tests", "fixtures", "ranking")
with tempfile.TemporaryDirectory() as rd:
    with open(os.path.join(rank, "findings.json"), encoding="utf-8") as src, open(os.path.join(rd, "findings.json"), "w", encoding="utf-8") as dst:
        dst.write(src.read())
    run(os.path.join(ROOT, "scripts", "render_report.py"), rd)
    rmd = open(os.path.join(rd, "scalability-report.md"), encoding="utf-8").read()
    top = rmd.split("## Top findings")[1].split("## Fix now")[0]
    check("ranking: fix_now impact-5 beats watch impact/effort-3 ratio", top.index("DATA-01") < top.index("DATA-02"))

with tempfile.TemporaryDirectory() as d:
    for n in ["params.json", "findings.json"]:
        with open(os.path.join(ROOT, "examples", n), encoding="utf-8") as src, open(os.path.join(d, n), "w", encoding="utf-8") as dst:
            dst.write(src.read())
    with open(os.path.join(d, "capacity.json"), "w") as f:
        f.write(run(os.path.join(ROOT, "scripts", "capacity.py"), os.path.join(d, "params.json")))
    run(os.path.join(ROOT, "scripts", "render_report.py"), d)
    md = open(os.path.join(d, "scalability-report.md"), encoding="utf-8").read()
    html = open(os.path.join(d, "scalability-report.html"), encoding="utf-8").read()
    check("markdown has Fix now bucket", "## Fix now" in md)
    check("markdown ranks DATA-01 or APP-01 first", md.index("DATA-01") < md.index("INFRA-01"))
    check("html has diagram and no unreplaced placeholders", "<svg" in html and "{{" not in html)

sys.exit(1 if check.failed else 0)
