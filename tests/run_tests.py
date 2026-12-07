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

def cap_for(**params):
    with tempfile.TemporaryDirectory() as td:
        path = os.path.join(td, "params.json")
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(params, fh)
        return json.loads(run(os.path.join(ROOT, "scripts", "capacity.py"), path))


base = dict(peak_rps=100, growth_multiplier=10, workload="read_heavy", rps_per_instance=100)
c = cap_for(traffic_shape="spiky", **base)
check("headroom: spiky default is 50% (target 1500)", c["targets"]["target_rps"] == 1500.0 and c["inputs"]["headroom_source"] == "default")
check("headroom: default is announced in notes", any("headroom not given" in n for n in c["notes"]))
c = cap_for(traffic_shape="spiky", headroom=0.2, **base)
check("headroom: given value is used and not flagged", c["targets"]["target_rps"] == 1200.0 and c["inputs"]["headroom_source"] == "given"
      and not any("headroom not given" in n for n in c["notes"]))
check("flags: queue is a candidate when deferrable work is unknown", cap_for(traffic_shape="spiky", **base)["flags"]["needs_queue"]["status"] == "candidate")
check("flags: queue is recommended when deferrable work is confirmed", cap_for(has_deferrable_work=True, **base)["flags"]["needs_queue"]["status"] == "recommended")
check("flags: queue is not_needed when there is no deferrable work", cap_for(has_deferrable_work=False, **base)["flags"]["needs_queue"]["status"] == "not_needed")
rr = cap_for(team_size=1, **base)["flags"]["needs_read_replica"]
check("flags: read replica is only a candidate and says to try paging and caching first", rr["status"] == "candidate" and "paging" in rr["reason"] and "small team" in rr["reason"])
check("flags: autoscaling is recommended for 10x growth", cap_for(**base)["flags"]["needs_autoscaling"]["status"] == "recommended")
small = cap_for(peak_rps=10, growth_multiplier=1, traffic_shape="steady")["flags"]
check("flags: a small steady workload flags nothing", all(v["status"] == "not_needed" for v in small.values()))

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
check("java: *Test.java, *IT.java and test config are skipped", jsig["skipped_test_files"] == 3)

jids = set(jsig["counts"])
for pid in ["DATA-TXN", "DATA-EAGER", "APP-SCHED", "DATA-SCHEMA", "DATA-OSIV", "OBS-LOGS"]:
    check("java: scanner finds " + pid, pid in jids)
img = [h for h in jsig["hits"] if h["id"] == "INFRA-IMAGE"]
check("images: deprecated openjdk base image and :latest compose tag are flagged",
      {h["file"] for h in img} == {"Dockerfile", "docker-compose.yml"})
obs = [h for h in jsig["hits"] if h["id"] == "OBS-LOGS"]
check("java: log concat, getMessage and root DEBUG all flagged", {h["title"][:12] for h in obs} >= {"Log message ", "Exception lo", "Verbose log "})
check("java: commented logger and # show-sql are ignored", len(obs) == 3)
check("java: test config (create-drop) is skipped", not any("test/resources" in h["file"] for h in jsig["hits"]))

okfix = os.path.join(ROOT, "tests", "fixtures", "java-api-ok")
oksig = json.loads(run(os.path.join(ROOT, "scripts", "scan_signals.py"), okfix))
check("java-ok: well-configured Spring code has zero hits", oksig["hits"] == [])

jinv = json.loads(run(os.path.join(ROOT, "scripts", "inventory.py"), os.path.join(ROOT, "tests", "fixtures", "java-api")))
hints = " ".join(jinv["absence_hints"])
check("inventory: spring block detected", jinv["spring"] and jinv["spring"]["data_jpa"] and jinv["spring"]["actuator"])
check("inventory: flags missing Hikari and management config; open-in-view is set so not flagged here",
      "Hikari" in hints and "management" in hints and "open-in-view" not in hints)
check("inventory: lifecycle_to_check lists Java, Spring Boot and base image versions",
      jinv["lifecycle_to_check"] == ["Java 17 (pom.xml)", "Spring Boot 3.3.1 (pom.xml parent)", "base image openjdk:17.0.2-jdk-slim (Dockerfile)"])
okinv = json.loads(run(os.path.join(ROOT, "scripts", "inventory.py"), okfix))
check("inventory: configured Spring repo gets no Spring hints", not any("Spring Boot" in h or "actuator" in h for h in okinv["absence_hints"]))

rank = os.path.join(ROOT, "tests", "fixtures", "ranking")
with tempfile.TemporaryDirectory() as rd:
    with open(os.path.join(rank, "findings.json"), encoding="utf-8") as src, open(os.path.join(rd, "findings.json"), "w", encoding="utf-8") as dst:
        dst.write(src.read())
    run(os.path.join(ROOT, "scripts", "render_report.py"), rd)
    rmd = open(os.path.join(rd, "scalability-report.md"), encoding="utf-8").read()
    top = rmd.split("## Top findings")[1].split("## Fix now")[0]
    check("ranking: fix_now impact-5 beats watch impact/effort-3 ratio", top.index("DATA-01") < top.index("DATA-02"))

with tempfile.TemporaryDirectory() as bd:
    bad = json.load(open(os.path.join(rank, "findings.json"), encoding="utf-8"))
    bad[0]["id"], bad[0]["layer"] = "DATA-04", "app"
    with open(os.path.join(bd, "findings.json"), "w", encoding="utf-8") as fh:
        json.dump(bad, fh)
    r = subprocess.run([PY, os.path.join(ROOT, "scripts", "render_report.py"), bd], capture_output=True, text=True)
    check("render rejects an id prefix that does not match the layer", r.returncode != 0 and "prefix" in r.stderr)

azure = open(os.path.join(ROOT, "references", "cloud-azure.md"), encoding="utf-8").read()
check("cloud-azure.md has small-team defaults and says to avoid AKS and Redis until measured",
      "Team of 1-2" in azure and "AKS" in azure.split("Team of 1-2")[1] and "Redis" in azure.split("Team of 1-2")[1])
sample = os.path.join(ROOT, "examples", "sample-review")
with tempfile.TemporaryDirectory() as sd:
    for n in ["params.json", "capacity.json", "findings.json", "notes.md"]:
        with open(os.path.join(sample, n), encoding="utf-8") as src, open(os.path.join(sd, n), "w", encoding="utf-8") as dst:
            dst.write(src.read())
    run(os.path.join(ROOT, "scripts", "render_report.py"), sd)
    same = all(open(os.path.join(sd, n), encoding="utf-8").read() == open(os.path.join(sample, n), encoding="utf-8").read()
               for n in ["scalability-report.md", "scalability-report.html"])
    check("sample review is up to date with render_report.py", same)
skill = open(os.path.join(ROOT, "SKILL.md"), encoding="utf-8").read()
check("SKILL.md: tells the reviewer to check lifecycle_to_check against vendor dates", "lifecycle_to_check" in skill)
check("SKILL.md: asks for data_rows_table and limits silent defaults", "data_rows_table" in skill and "silently" in skill)
check("SKILL.md: warns about the untracked output folder and id prefixes", "untracked" in skill and "prefix must match the layer" in skill)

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
    check("markdown shows advisory flags and marks default headroom", "Capacity flags (advisory" in md and "headroom (default" in md)
    check("markdown ranks DATA-01 or APP-01 first", md.index("DATA-01") < md.index("INFRA-01"))
    check("html has diagram and no unreplaced placeholders", "<svg" in html and "{{" not in html)

sys.exit(1 if check.failed else 0)
