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

# ---- infrastructure inputs
def tmp_json(td, name, data):
    path = os.path.join(td, name)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh)
    return path


def infra_questions(data, cloud=None):
    with tempfile.TemporaryDirectory() as td:
        args = [os.path.join(ROOT, "scripts", "infra_inputs.py"), tmp_json(td, "i.json", data)] + ([cloud] if cloud else [])
        return json.loads(subprocess.run([PY, *args], capture_output=True, text=True).stdout)


example_infra = os.path.join(ROOT, "examples", "infrastructure.json")
full = json.loads(run(os.path.join(ROOT, "scripts", "infra_inputs.py"), example_infra))
check("infra: the example file is valid and fully answered", full["errors"] == [] and full["missing"] == [])
empty = infra_questions({}, "azure")
paths = {q["path"] for q in empty["missing"]}
check("infra: an empty file asks the core questions", {"compute.service", "database.max_connections", "measured.rps_per_instance", "cache.present"} <= paths)
check("infra: conditional questions are not asked until triggered", "compute.autoscale.min" not in paths and "cache.service" not in paths)
check("infra: compute.service offers Azure options", next(q for q in empty["missing"] if q["path"] == "compute.service")["options"][0] == "app_service")
trig = {q["path"] for q in infra_questions({"compute": {"autoscale": {"enabled": True}}, "cache": {"present": True}})["missing"]}
check("infra: autoscale and cache follow-ups appear when answered yes", {"compute.autoscale.min", "compute.autoscale.max", "cache.service"} <= trig)
unknown = {q["path"] for q in infra_questions({"measured": {"rps_per_instance": None}})["missing"]}
check("infra: null means unknown and is not asked again", "measured.rps_per_instance" not in unknown)
bad = infra_questions({"compute": {"instances": "two"}, "compte": {}})
check("infra: wrong types and unknown sections are reported", len(bad["errors"]) == 2 and bad["missing"] == [])

with tempfile.TemporaryDirectory() as td:
    pj = tmp_json(td, "params.json", dict(peak_rps=100, growth_multiplier=10, traffic_shape="steady", monthly_budget_usd=1000,
                                          rps_per_instance=100, db_max_connections=50))
    ij = tmp_json(td, "infra.json", json.load(open(example_infra, encoding="utf-8")))
    c = json.loads(run(os.path.join(ROOT, "scripts", "capacity.py"), pj, ij))
    check("capacity+infra: measured RPS makes figures verified", c["inputs"]["rps_per_instance"] == 150 and c["unverified"] == [])
    check("capacity+infra: a differing params value is reported and the file wins",
          any("rps_per_instance" in n and "using the infrastructure file" in n for n in c["notes"]) and c["inputs"]["p95_latency_s"] == 0.25)
    check("capacity+infra: gap to target uses today's instances", c["current"]["instances"] == 2 and c["current"]["instances_gap"] == c["targets"]["instances_needed"] - 2)
    check("capacity+infra: existing queue and autoscale retire those flags",
          c["flags"]["needs_queue"]["status"] == "not_needed" and c["flags"]["needs_autoscaling"]["status"] == "not_needed")
    check("capacity+infra: database limit from the file replaces params (400 not 50)", c["flags"]["db_connections_over_limit"]["status"] == "not_needed")
    check("capacity+infra: cost is compared with the budget", any("$450" in n and "$550" in n for n in c["notes"]))
    c0 = json.loads(run(os.path.join(ROOT, "scripts", "capacity.py"), pj))
    check("capacity without infra still works and has no current block", c0["current"] is None and c0["infrastructure_used"] is False)
    shutil_dir = os.path.join(td, "rv")
    os.makedirs(shutil_dir)
    for n in ["params.json", "findings.json"]:
        with open(os.path.join(ROOT, "examples", n), encoding="utf-8") as src, open(os.path.join(shutil_dir, n), "w", encoding="utf-8") as dst:
            dst.write(src.read())
    with open(os.path.join(shutil_dir, "capacity.json"), "w") as fh:
        fh.write(run(os.path.join(ROOT, "scripts", "capacity.py"), os.path.join(shutil_dir, "params.json"), example_infra))
    run(os.path.join(ROOT, "scripts", "render_report.py"), shutil_dir)
    rep = open(os.path.join(shutil_dir, "scalability-report.md"), encoding="utf-8").read()
    check("report shows today's instances and gap", "- Today: 2 instance(s), gap to target" in rep)

    inv_none = tmp_json(td, "inv_none.json", {"detected": {"caches": [], "queues": []}, "kubernetes_signals": {}})
    inv_has = tmp_json(td, "inv_has.json", {"detected": {"caches": ["redis"], "queues": ["bullmq"]}, "kubernetes_signals": {}})
    claims = tmp_json(td, "claims.json", {"cache": {"present": True}, "queue": {"present": False}})
    cmp1 = json.loads(run(os.path.join(ROOT, "scripts", "infra_compare.py"), inv_none, claims))
    check("compare: file claims a cache the manifests lack", [m["field"] for m in cmp1["mismatches"]] == ["cache.present"])
    cmp2 = json.loads(run(os.path.join(ROOT, "scripts", "infra_compare.py"), inv_has, claims))
    check("compare: file denies a queue the manifests have, and says to ask the user",
          [m["field"] for m in cmp2["mismatches"]] == ["queue.present"] and "Ask the user" in cmp2["mismatches"][0]["action"])
    kfile = tmp_json(td, "k.json", {"compute": {"service": "aks", "instances": 3, "autoscale": {"enabled": True}}})
    kinv = tmp_json(td, "kinv.json", {"detected": {}, "kubernetes_signals": {"hpa": False, "replicas_1": True}})
    cmp3 = json.loads(run(os.path.join(ROOT, "scripts", "infra_compare.py"), kinv, kfile))
    check("compare: Kubernetes autoscale and replica mismatches are found",
          {m["field"] for m in cmp3["mismatches"]} == {"compute.autoscale.enabled", "compute.instances"})
    cmp4 = json.loads(run(os.path.join(ROOT, "scripts", "infra_compare.py"), inv_has, tmp_json(td, "ok.json", {"cache": {"present": True}, "queue": {"present": True}})))
    check("compare: matching file and repo give no mismatches", cmp4["mismatches"] == [] and cmp4["not_checked"])

# ---- greenfield hosting plan
gf_params = os.path.join(ROOT, "tests", "fixtures", "greenfield", "params.json")
catalog = json.load(open(os.path.join(ROOT, "references", "hosting-options.json"), encoding="utf-8"))
check("catalog: every component lists all three providers with complete options",
      all(set(c["options"]) == {"azure", "aws", "selfhosted"} and all(o["ops"] in ("low", "medium", "high") and o["service"] and o["notes"] and isinstance(o["cost_drivers"], list) and o["cost_drivers"]
          for opts in c["options"].values() for o in opts) for c in catalog["components"].values()))
check("catalog: contains no prices", "$" not in open(os.path.join(ROOT, "references", "hosting-options.json"), encoding="utf-8").read())


offered = " ".join(o["service"] for comp in catalog["components"].values() for opts in comp["options"].values() for o in opts)
check("catalog: retired or closed services are not recommended and are listed as excluded",
      not any(x in offered for x in ("App Runner", "Azure Cache for Redis", "Single Server", "X-Ray SDK"))
      and {"AWS App Runner", "Azure Cache for Redis"} <= {e["service"] for e in catalog["excluded"]}
      and all(e["why"] and e["checked"] for e in catalog["excluded"]))


def plan_for(params_path, infra=None):
    with tempfile.TemporaryDirectory() as td:
        args = [os.path.join(ROOT, "scripts", "plan_infra.py"), params_path]
        if infra is not None:
            args.append(tmp_json(td, "i.json", infra))
        return json.loads(run(*args))


plan = plan_for(gf_params, {"compute": {"service": "none"}})
caps = json.loads(run(os.path.join(ROOT, "scripts", "capacity.py"), gf_params))
check("plan: stages are Launch, Growth, Target for 20x growth", [s["name"] for s in plan["stages"]] == ["Launch", "Growth", "Target"])
check("plan: the Target stage matches capacity.py and every stage has at least 2 instances",
      plan["stages"][-1]["target_rps"] == caps["targets"]["target_rps"] and all(s["instances"] >= 2 for s in plan["stages"]))
az = plan["components"]["compute"]["clouds"]["azure"]
check("plan: a team of 1 gets App Service first and AKS is avoided with a reason",
      az["primary"]["service"].startswith("Azure App Service") and any("AKS" in a["service"] and "operations capacity" in a["why"] for a in az["avoid"]))
check("plan: self-hosted database is not offered at low ops, but a closest option is named",
      plan["components"]["database"]["clouds"]["selfhosted"]["primary"] is None and plan["components"]["database"]["clouds"]["selfhosted"]["closest"])
check("plan: queue is included once deferrable work is confirmed at 500+ RPS",
      next(c for c in plan["stages"][-1]["components"] if c["component"] == "queue")["status"] == "include")
check("plan: the single-VPS option is called out as a single point of failure", any("single machine" in n for n in plan["notes"]))
high = plan_for(gf_params, {"constraints": {"ops_capacity": "high", "vendor_preference": "aws"}})
check("plan: high ops capacity allows AKS and self-run databases", not any("AKS" in a["service"] for a in high["components"]["compute"]["clouds"]["azure"]["avoid"])
      and high["components"]["database"]["clouds"]["selfhosted"]["primary"])
check("plan: the preferred vendor is marked and all three providers are always compared",
      high["providers"]["aws"]["preferred"] and not high["providers"]["azure"]["preferred"] and set(high["providers"]) == {"azure", "aws", "selfhosted"})
sqlp = plan_for(gf_params, {"database": {"engine": "sqlserver"}})
sdb = sqlp["components"]["database"]["clouds"]["azure"]
check("plan: the database engine filters options", sdb["primary"]["service"] == "Azure SQL Database" and any("does not support sqlserver" in a["why"] for a in sdb["avoid"]))
check("plan: unknown ops capacity is derived from team size and flagged", plan["inputs"]["ops_capacity"] == "low" and any("derived from team_size" in n for n in plan["notes"]))

gq = {q["path"] for q in infra_questions({"compute": {"service": "none"}})["missing"]}
check("greenfield questions: skips today's-infrastructure questions and asks constraints",
      "compute.sku" not in gq and "measured.rps_per_instance" not in gq and {"constraints.ops_capacity", "constraints.region", "constraints.compliance", "constraints.vendor_preference"} <= gq)
check("greenfield questions: constraints are not asked for an existing deployment", not any(p.startswith("constraints.") for p in
      {q["path"] for q in infra_questions({"compute": {"service": "app_service"}})["missing"]}))

with tempfile.TemporaryDirectory() as gd:
    for src_name, dst_name in [(gf_params, "params.json")]:
        with open(src_name, encoding="utf-8") as src, open(os.path.join(gd, dst_name), "w", encoding="utf-8") as dst:
            dst.write(src.read())
    with open(os.path.join(ROOT, "examples", "findings.json"), encoding="utf-8") as src, open(os.path.join(gd, "findings.json"), "w", encoding="utf-8") as dst:
        dst.write(src.read())
    with open(os.path.join(gd, "infra-plan.json"), "w") as fh:
        fh.write(run(os.path.join(ROOT, "scripts", "plan_infra.py"), os.path.join(gd, "params.json")))
    run(os.path.join(ROOT, "scripts", "render_report.py"), gd)
    gmd = open(os.path.join(gd, "scalability-report.md"), encoding="utf-8").read()
    ghtml = open(os.path.join(gd, "scalability-report.html"), encoding="utf-8").read()
    check("report: markdown has the hosting plan with a provider comparison table",
          "## Hosting plan (new app, no hosting yet)" in gmd and "| Component | Azure | AWS | Self-hosted |" in gmd and "First-deploy checklist" in gmd)
    check("report: html has the hosting plan and no unreplaced placeholders", "Hosting plan" in ghtml and "{{" not in ghtml)
    check("report: the plan lists services left out on purpose", "Left out on purpose" in gmd and "AWS App Runner" in gmd and "Left out on purpose" in ghtml)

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
for sample_name in ("sample-review", "sample-greenfield"):
    sample = os.path.join(ROOT, "examples", sample_name)
    with tempfile.TemporaryDirectory() as sd:
        for n in ["params.json", "capacity.json", "findings.json", "notes.md", "infra-plan.json"]:
            if os.path.exists(os.path.join(sample, n)):
                with open(os.path.join(sample, n), encoding="utf-8") as src, open(os.path.join(sd, n), "w", encoding="utf-8") as dst:
                    dst.write(src.read())
        run(os.path.join(ROOT, "scripts", "render_report.py"), sd)
        same = all(open(os.path.join(sd, n), encoding="utf-8").read() == open(os.path.join(sample, n), encoding="utf-8").read()
                   for n in ["scalability-report.md", "scalability-report.html"])
        check(f"{sample_name} is up to date with render_report.py", same)
gf_sample = json.load(open(os.path.join(ROOT, "examples", "sample-greenfield", "infra-plan.json"), encoding="utf-8"))
check("sample-greenfield: plan compares all three providers", set(gf_sample["providers"]) == {"azure", "aws", "selfhosted"} and gf_sample["mode"] == "greenfield")
skill = open(os.path.join(ROOT, "SKILL.md"), encoding="utf-8").read()
check("SKILL.md: wires in infrastructure inputs and always asks on conflicts",
      "infra_inputs.py" in skill and "infra_compare.py" in skill and "every time" in skill)
check("SKILL.md: has a greenfield mode that compares all three providers", "plan_infra.py" in skill and "Greenfield" in skill and "Azure, AWS and self-hosted" in skill)
dn = json.loads(run(os.path.join(ROOT, "scripts", "inventory.py"), os.path.join(ROOT, "tests", "dummies", "dotnet-problems")))
check("inventory: lifecycle_to_check lists the .NET TargetFramework", dn["lifecycle_to_check"] == ["net8.0 (TargetFramework in Api.csproj)"])
pn = json.loads(run(os.path.join(ROOT, "scripts", "scan_signals.py"), os.path.join(ROOT, "tests", "dummies", "node-problems")))
noise = {(h["file"], h["id"]) for h in pn["hits"] if h.get("likely_noise")}
check("scanner: start-up and CLI hits carry likely_noise, request-path hits do not",
      noise == {("src/boot.js", "APP-BLOCK"), ("scripts/seed.js", "OBS-LOGS")})
pp = json.loads(run(os.path.join(ROOT, "scripts", "scan_signals.py"), os.path.join(ROOT, "tests", "dummies", "python-problems")))
check("scanner: a Python import line is not a use (lru_cache import not flagged)",
      [h["line"] for h in pp["hits"] if h["id"] == "APP-STATE" and h["file"] == "app/main.py"] == [13])
check("scanner: requests inside an async route is APP-BLOCK, and axios without timeout is RES-TIMEOUT",
      any(h["id"] == "APP-BLOCK" and "requests" in h["snippet"] for h in pp["hits"])
      and any(h["id"] == "RES-TIMEOUT" and "axios" in h["snippet"] for h in pn["hits"]))
for proj, stack in (("azure-bicep-problems", "bicep"), ("aws-terraform-problems", "terraform")):
    check(f"inventory: {proj} is detected as {stack}", stack in json.loads(run(os.path.join(ROOT, "scripts", "inventory.py"), os.path.join(ROOT, "tests", "dummies", proj)))["stacks"])
pi = json.loads(run(os.path.join(ROOT, "scripts", "inventory.py"), os.path.join(ROOT, "tests", "dummies", "python-problems")))
check("inventory: lifecycle_to_check lists the Django pin", pi["lifecycle_to_check"] == ["Django 5.0.6 (requirements.txt)"])
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import iac_facts, unreferenced
with tempfile.TemporaryDirectory() as itd:
    bicep = os.path.join(itd, "main.bicep")
    with open(bicep, "w") as fh:
        fh.write("resource plan 'Microsoft.Web/serverfarms@2023-01-01' = {\n  sku: { name: 'P1v3', capacity: 3 }\n}\n"
                 "resource a 'Microsoft.Insights/autoscalesettings@2022-10-01' = {\n}\n"
                 "resource i 'Microsoft.Insights/components@2020-02-02' = {\n}\n")
    ok = iac_facts.collect(itd)
    check("iac: a redundant, autoscaled and monitored Bicep plan gives no hints",
          ok["hints"] == [] and ok["compute"][0]["sku"] == "P1v3" and ok["compute"][0]["instances"] == 3)
    with open(bicep, "w") as fh:
        fh.write("resource plan 'Microsoft.Web/serverfarms@2023-01-01' = {\n  sku: { name: capacitySku }\n}\n")
    unk = iac_facts.collect(itd)
    check("iac: a value that comes from a parameter is unknown, not guessed",
          unk["compute"][0]["instances"] is None and "IAC-SINGLE" not in {h["id"] for h in unk["hints"]})
check("iac: a repo without Bicep or Terraform has no iac block", iac_facts.collect(os.path.join(ROOT, "tests", "dummies", "node-ok")) is None)
with tempfile.TemporaryDirectory() as utd:
    os.makedirs(os.path.join(utd, "src"))
    for name, body in (("Used.cs", "public class Used { }\n"), ("Dead.cs", "public class Dead { }\n"), ("Main.cs", "var u = new Used();\n")):
        with open(os.path.join(utd, "src", name), "w") as fh:
            fh.write(body)
    check("unreferenced: finds the class nothing mentions, not the one that is used", [d["name"] for d in unreferenced.find(utd)] == ["Dead"])
with tempfile.TemporaryDirectory() as ptd:
    for name, body in (("a.js", "const p = path.join(dir, req.params.name);\n"), ("a.py", "p = os.path.join(base, request.GET['f'])\n"),
                       ("A.java", "var f = new File(dir, file.getOriginalFilename());\n"),
                       ("ok.js", "const p = path.join(dir, 'static');\n")):
        with open(os.path.join(ptd, name), "w") as fh:
            fh.write(body)
    ps = json.loads(run(os.path.join(ROOT, "scripts", "scan_signals.py"), ptd))
    check("scanner: client-supplied names in JS, Python and Java paths are APP-PATH, a constant path is not",
          {h["file"] for h in ps["hits"] if h["id"] == "APP-PATH"} == {"a.js", "a.py", "A.java"})
with tempfile.TemporaryDirectory() as ctd:
    cf = tmp_json(ctd, "cf.json", {"compute": {"sku": "P2v3", "instances": 4, "autoscale": {"enabled": True}}})
    civ = {"detected": {}, "kubernetes_signals": {}, "iac": iac_facts.collect(os.path.join(ROOT, "tests", "dummies", "azure-bicep-problems"))}
    civ_path = tmp_json(ctd, "civ.json", civ)
    cmp5 = json.loads(run(os.path.join(ROOT, "scripts", "infra_compare.py"), civ_path, cf))
    check("compare: file vs Bicep finds a different SKU, a different instance count and autoscaling that is not defined",
          {m["field"] for m in cmp5["mismatches"]} == {"compute.sku", "compute.instances", "compute.autoscale.enabled"})
    okf = tmp_json(ctd, "okf.json", {"compute": {"sku": "B1", "instances": 1, "autoscale": {"enabled": False}}})
    check("compare: file matching the Bicep gives no compute mismatches",
          json.loads(run(os.path.join(ROOT, "scripts", "infra_compare.py"), civ_path, okf))["mismatches"] == [])
def write_files(base, files):
    for name, body in files.items():
        path = os.path.join(base, *name.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(body)


with tempfile.TemporaryDirectory() as ntd:
    write_files(ntd, {
        "wwwroot/chunk.js": "console.log(1);" + "a" * 900 + "\n",                    # minified bundle
        "wwwroot/ngsw-worker.js": "console.log('worker');\n",                         # generated service worker
        "android/app/src/main/assets/public/main.js": "console.log('copy');\n",       # Capacitor copy of the web build
        ".demo-build/publish/x.js": "console.log('built');\n",                        # publish output
        "src/real.js": "console.log('real');\n",
        "Svc.cs": "class A { void M() { var a = ctx.Result is null; var b = http.GetStringAsync(u).Result; } }\n",
        "Retry.cs": "class B { void M(DbContextOptionsBuilder o) {\n  o.UseSqlServer(cs, sql =>\n  {\n    sql.EnableRetryOnFailure();\n  });\n} }\n",
        "Bare.cs": "class C { void M(DbContextOptionsBuilder o) { o.UseSqlServer(cs); } }\n",
        "Factory.cs": "class F : IDesignTimeDbContextFactory<Db> { Db Create() { var o = new B().UseSqlServer(cs); return null; } }\n",
    })
    sc = json.loads(run(os.path.join(ROOT, "scripts", "scan_signals.py"), ntd))
    check("scanner: minified, generated and publish output is skipped, real source is not",
          {h["file"] for h in sc["hits"] if h["id"] == "OBS-LOGS"} == {"src/real.js"})
    blocks = [h for h in sc["hits"] if h["id"] == "APP-BLOCK"]
    check("scanner: .Result on a task is APP-BLOCK, a property named Result is not",
          len(blocks) == 1 and "GetStringAsync" in blocks[0]["snippet"])
    check("scanner: UseSqlServer is RES-RETRY only without EnableRetryOnFailure in its options or a design-time factory",
          {h["file"] for h in sc["hits"] if h["id"] == "RES-RETRY"} == {"Bare.cs"})

with tempfile.TemporaryDirectory() as dtd:
    write_files(dtd, {
        "Api/Program.cs": "var app = Build();\napp.UseRateLimiter();\napp.MapGet(\"/\", () => 1);\n",
        "Api/Api.csproj": "<Project><PropertyGroup><TargetFramework>net10.0</TargetFramework></PropertyGroup></Project>\n",
        "Api/Ext.cs": "public static class WebExtensions { public static void Go(this App a) { } }\n",
        "Api/Used.cs": "public class Used { }\n",
        "Api/Main.cs": "var u = new Used();\n",
        "Api/Helper.cs": "public class OnlyTested { }\n",
        "Api/Design.cs": "public class DbFactory : IDesignTimeDbContextFactory<Db> { }\n",
        "Api.Tests/T.cs": "public class T { OnlyTested x; }\n",
        "Api.Tests/Fake.cs": "public class FakeThing { }\n",
    })
    ref = unreferenced.find(dtd)
    check("unreferenced: extension classes, design-time factories and test projects are not candidates",
          [d["name"] for d in ref] == ["OnlyTested"] and ref[0].get("only_in_tests") is True)
    dinv = json.loads(run(os.path.join(ROOT, "scripts", "inventory.py"), dtd))
    check("inventory: the built-in ASP.NET Core rate limiter counts as rate limiting",
          "no rate limiting library found" not in dinv["absence_hints"] and "AspNetCore RateLimiter (built in)" in dinv["detected"]["resilience"])

with tempfile.TemporaryDirectory() as btd:
    write_files(btd, {
        "infra/main.bicep": "resource db 'Microsoft.Sql/servers/databases@2023-08-01-preview' = {\n  properties: { zoneRedundant: zoneRedundant }\n}\n"
                            "resource plan 'Microsoft.Web/serverfarms@2023-01-01' = {\n  sku: { name: 'P1v3', capacity: 1 }\n}\n",
        "infra/main.prod.bicepparam": "using './main.bicep'\nparam sizeProfile = 'launch' // later 'scale'\nparam location = 'centralindia'\n",
    })
    bf = iac_facts.collect(btd)
    check("iac: a zoneRedundant value that comes from a parameter is unknown, not reported as missing",
          "IAC-DBHA" not in {h["id"] for h in bf["hints"]} and bf["database"][0]["redundant"] == "unknown")
    check("iac: .bicepparam values are recorded and the plan is named in the hint",
          bf["parameters"]["infra/main.prod.bicepparam"]["sizeProfile"] == "launch"
          and any("plan plan" in h["text"] for h in bf["hints"] if h["id"] == "IAC-SINGLE"))
check("SKILL.md: covers likely_noise hits and code-derived per-instance limits", "likely_noise" in skill and "capacity.py` does not read code" in skill)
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

# ---- dummy projects (tests/dummies): scanner and inventory checked against PLANTED markers
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dummies_check
dummies_check.run(check)

# ---- local CI (ci/local_ci.py): checks, and the gated pr and merge flows with a fake shell
import importlib.util
spec = importlib.util.spec_from_file_location("local_ci", os.path.join(ROOT, "ci", "local_ci.py"))
lc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lc)


class FakeShell:
    def __init__(self, replies=None):
        self.replies, self.calls = replies or {}, []

    def run(self, args, cwd=None):
        self.calls.append(list(args))
        for prefix, reply in self.replies.items():
            if tuple(args[:len(prefix)]) == prefix:
                return reply
        return 0, "", ""

    def ran(self, *prefix):
        return any(tuple(c[:len(prefix)]) == prefix for c in self.calls)


def make_repo(td, files):
    for name, text in files.items():
        full = os.path.join(td, name)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as fh:
            fh.write(text)
    return lc.Context(td, FakeShell())


good_skill = "---\nname: scalability-review\ndescription: does things\n---\n# x\n"
with tempfile.TemporaryDirectory() as td:
    ctx = make_repo(td, {"SKILL.md": good_skill, "a.json": "{}", "README.md": "[ok](SKILL.md) [web](https://x.y) [anchor](SKILL.md#top)",
                         "scripts/ok.py": "x = 1\n"})
    check("local ci: a clean repo passes json, skill, links and compile",
          all(r.ok for r in lc.run_checks(ctx, lc.CHECKS, only=["json", "skill", "links", "compile"])))
with tempfile.TemporaryDirectory() as td:
    ctx = make_repo(td, {"SKILL.md": "---\nname: other\n---\n", "bad.json": "{oops", "README.md": "[gone](nope.md)", "scripts/bad.py": "def (:\n"})
    res = {r.name: r for r in lc.run_checks(ctx, lc.CHECKS, only=["json", "skill", "links", "compile"])}
    check("local ci: bad JSON, bad frontmatter, a broken link and a syntax error each fail",
          not any(r.ok for r in res.values()) and "bad.json" in res["json"].detail and "name must be" in res["skill"].detail
          and "nope.md" in res["links"].detail and "bad.py" in res["compile"].detail)
check("local ci: a skill change without a changelog entry fails", lc.changelog_rule(["scripts/capacity.py"])[0] is False)
check("local ci: a skill change with its changelog entry passes", lc.changelog_rule(["scripts/capacity.py", "CHANGELOG.md"])[0] is True)
check("local ci: docs-only and ci-only changes need no changelog", lc.changelog_rule(["README.md", "ci/local_ci.py"])[0] is True)
with tempfile.TemporaryDirectory() as td:
    c2 = make_repo(td, {"x.py": "a\n"})
    c2.shell = FakeShell({("git", "ls-files"): (0, "scripts/__pycache__/x.pyc\nx.py\n", "")})
    check("local ci: tracked build artefacts fail the hygiene check", not lc.check_hygiene(c2).ok)
    c3 = make_repo(td, {"y.md": "<<<<<<< HEAD\nx\n"})
    c3.shell = FakeShell({("git", "ls-files"): (0, "y.md\n", "")})
    check("local ci: conflict markers fail the hygiene check", not lc.check_hygiene(c3).ok)
check("local ci: the real repo passes the quick checks (run as the CLI)",
      subprocess.run([PY, os.path.join(ROOT, "ci", "local_ci.py"), "check", "--only", "compile", "json", "skill", "links"], capture_output=True, text=True).returncode == 0)

ok_checks = [("a", lambda c: lc.Result("a", True, "fine"))]
bad_checks = [("a", lambda c: lc.Result("a", False, "broken")), ("b", lambda c: 1 / 0)]
check("local ci: a crashing check counts as a failure", not lc.run_checks(lc.Context(ROOT, FakeShell()), bad_checks)[1].ok)


def pr_ctx(branch="feature/x", dirty="", pr_exists=False):
    sh = FakeShell({("git", "rev-parse", "--abbrev-ref"): (0, branch + "\n", ""), ("git", "status", "--porcelain"): (0, dirty, ""),
                    ("git", "log"): (0, "My change\n", ""), ("gh", "pr", "view"): (0 if pr_exists else 1, "{}", ""),
                    ("gh", "pr", "create"): (0, "https://example.test/pr/9\n", "")})
    return lc.Context(ROOT, sh)


quiet = lambda *_: None
c = pr_ctx("main")
check("pr flow: refuses on main and does nothing else", lc.pr_flow(c, ok_checks, out=quiet) == 1 and not c.shell.ran("git", "push"))
c = pr_ctx(dirty=" M file.py\n")
check("pr flow: refuses with uncommitted changes", lc.pr_flow(c, ok_checks, out=quiet) == 1 and not c.shell.ran("git", "push"))
c = pr_ctx()
check("pr flow: failing checks mean no push and no PR", lc.pr_flow(c, bad_checks, out=quiet) == 1 and not c.shell.ran("git", "push") and not c.shell.ran("gh", "pr", "create"))
c = pr_ctx()
rc = lc.pr_flow(c, ok_checks, out=quiet)
create = next(call for call in c.shell.calls if call[:3] == ["gh", "pr", "create"])
check("pr flow: passing checks push the branch, then open the PR with the results and the git subject as title",
      rc == 0 and c.shell.ran("git", "push", "-u", "origin", "feature/x") and "Local CI passed" in create[create.index("--body") + 1]
      and create[create.index("--title") + 1] == "My change")
c = pr_ctx(pr_exists=True)
check("pr flow: an existing PR is not duplicated", lc.pr_flow(c, ok_checks, out=quiet) == 0 and not c.shell.ran("gh", "pr", "create"))


def merge_ctx(head="abc", state="OPEN", dirty=""):
    sh = FakeShell({("gh", "pr", "view"): (0, json.dumps({"state": state, "headRefOid": "abc", "title": "T"}), ""),
                    ("git", "rev-parse", "HEAD"): (0, head + "\n", ""), ("git", "status", "--porcelain"): (0, dirty, "")})
    return lc.Context(ROOT, sh)


c = merge_ctx(head="zzz")
check("merge flow: refuses when the checked-out commit is not the PR head", lc.merge_flow(c, ok_checks, 7, True, out=quiet) == 1 and not c.shell.ran("gh", "pr", "merge"))
c = merge_ctx(state="MERGED")
check("merge flow: refuses a PR that is not open", lc.merge_flow(c, ok_checks, 7, True, out=quiet) == 1 and not c.shell.ran("gh", "pr", "merge"))
c = merge_ctx()
check("merge flow: failing checks mean no merge", lc.merge_flow(c, bad_checks, 7, True, out=quiet) == 1 and not c.shell.ran("gh", "pr", "merge"))
c = merge_ctx()
check("merge flow: answering no means no merge", lc.merge_flow(c, ok_checks, 7, False, confirm=lambda _: "n", out=quiet) == 1 and not c.shell.ran("gh", "pr", "merge"))
c = merge_ctx()
check("merge flow: answering yes merges with a merge commit and updates main",
      lc.merge_flow(c, ok_checks, 7, False, confirm=lambda _: "y", out=quiet) == 0 and c.shell.ran("gh", "pr", "merge", "7", "--merge") and c.shell.ran("git", "pull", "origin", "main"))

ci_dir = os.path.join(ROOT, ".github", "workflows", "ci.yml")
wf = open(ci_dir, encoding="utf-8").read()
check("workflow: GitHub CI is off (manual trigger only) and runs the local CI script",
      "workflow_dispatch:" in wf and not any(ln.strip().startswith(("pull_request:", "push:")) for ln in wf.splitlines()) and "ci/local_ci.py check" in wf)

sys.exit(1 if check.failed else 0)
