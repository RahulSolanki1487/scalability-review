#!/usr/bin/env python3
"""Checks for the dummy projects in tests/dummies, driven by PLANTED markers in the code.

Marker (in any comment syntax):
  PLANTED:<ID>            a real problem the scanner must report (ID is a scan_signals.py id)
  PLANTED:FALSEPOS:<ID>   code that is fine but that the scanner flags; documents known noise
  PLANTED:GAP             a real problem the scanner cannot see today; documents a known gap

Usage: python tests/dummies_check.py        prints a table of planted counts and the known gaps.
run_tests.py imports run() to assert everything below.
"""
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BASE = os.path.join(HERE, "dummies")
MARK = re.compile(r"PLANTED:(FALSEPOS:)?([A-Z]+-[A-Z0-9]+|GAP)")
SKIP = {"node_modules", "__pycache__", ".git"}
# Scanner ids that the dummy projects (every stack except Java, which has tests/fixtures/java-api) must each exercise.
REQUIRED_IDS = {"APP-BLOCK", "APP-STATE", "DATA-UNBOUNDED", "DATA-POOL", "DATA-N1", "APP-LOOPAWAIT", "RES-TIMEOUT",
                "OBS-LOGS", "DATA-LAZY", "RES-RETRY", "APP-PATH", "FE-BUNDLE", "FE-POLL", "INFRA-IMAGE",
                "CODE-UNUSED", "IAC-SINGLE", "IAC-AUTOSCALE", "IAC-HEALTH", "IAC-DBTIER", "IAC-DBHA", "IAC-BACKUP",
                "IAC-PUBLIC", "IAC-MONITOR"}


def projects():
    return sorted(d for d in os.listdir(BASE) if os.path.isdir(os.path.join(BASE, d)))


def markers(project):
    """Return (true positives, false positives, gaps) planted in a project."""
    tp, fp, gaps = set(), set(), []
    root = os.path.join(BASE, project)
    for dp, dns, fns in os.walk(root):
        dns[:] = [d for d in dns if d not in SKIP]
        for fn in fns:
            path = os.path.join(dp, fn)
            rel = os.path.relpath(path, root).replace(os.sep, "/")
            try:
                with open(path, encoding="utf-8") as f:
                    lines = f.read().splitlines()
            except (UnicodeDecodeError, OSError):
                continue
            for line in lines:
                for m in MARK.finditer(line):
                    if m.group(2) == "GAP":
                        gaps.append((rel, line.strip()))
                    elif m.group(1):
                        fp.add((m.group(2), rel))
                    else:
                        tp.add((m.group(2), rel))
    return tp, fp, gaps


def run_script(name, target):
    p = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", name), target], capture_output=True, text=True, check=True)
    return json.loads(p.stdout)


def is_inventory_id(pid):
    """Problems that inventory.py reports (IaC hints, dead code) rather than scan_signals.py."""
    return pid.startswith("IAC-") or pid == "CODE-UNUSED"


def inventory_hits(inv):
    hits = {(h["id"], h["file"]) for h in (inv.get("iac") or {}).get("hints", [])}
    return hits | {("CODE-UNUSED", u["file"]) for u in inv.get("unreferenced_types", [])}


def expected(project):
    with open(os.path.join(BASE, project, "expected.json"), encoding="utf-8") as f:
        return json.load(f)


def inventory_problems(inv, exp):
    problems = []
    for stack in exp.get("stacks", []):
        if stack not in inv["stacks"]:
            problems.append(f"stack {stack} not detected")
    hints = " | ".join(inv["absence_hints"])
    for h in exp.get("inventory_hints", []):
        if h not in hints:
            problems.append(f"missing hint '{h}'")
    if exp.get("no_inventory_hints") and inv["absence_hints"]:
        problems.append(f"unexpected hints {inv['absence_hints']}")
    for f in exp.get("deploy_files", []):
        if f not in inv["deploy_files"]:
            problems.append(f"deploy file {f} not found")
    for k, v in exp.get("kubernetes_signals", {}).items():
        if inv["kubernetes_signals"].get(k) != v:
            problems.append(f"kubernetes_signals.{k} is {inv['kubernetes_signals'].get(k)}, expected {v}")
    return problems


def run(check):
    all_tp_ids = set()
    names = projects()
    check("dummies: a problems project and an ok twin exist for every technology",
          all(n.replace("-problems", "-ok") in names for n in names if n.endswith("-problems")) and len(names) >= 18)
    for name in names:
        tp, fp, gaps = markers(name)
        scan = run_script("scan_signals.py", os.path.join(BASE, name))
        hits = {(h["id"], h["file"]) for h in scan["hits"]}
        inv = run_script("inventory.py", os.path.join(BASE, name))
        inv_hits = inventory_hits(inv)
        tp_inv = {t for t in tp if is_inventory_id(t[0])}
        tp = tp - tp_inv
        if name.endswith("-ok"):
            check(f"dummy {name}: well-built twin has no planted markers, scanner hits, IaC hints or unused classes",
                  not tp and not tp_inv and not fp and not gaps and not hits and not inv_hits)
        else:
            all_tp_ids |= {i for i, _ in tp | tp_inv}
            missed_inv, extra_inv = tp_inv - inv_hits, inv_hits - tp_inv
            check(f"dummy {name}: inventory IaC hints and unused classes match the planted markers"
                  f"{'' if not (missed_inv or extra_inv) else f' [missed {sorted(missed_inv)}, unexpected {sorted(extra_inv)}]'}",
                  not missed_inv and not extra_inv)
            missing, unexpected = (tp | fp) - hits, hits - (tp | fp)
            detail = "" if not (missing or unexpected) else f" [missed {sorted(missing)}, unexpected {sorted(unexpected)}]"
            check(f"dummy {name}: scanner hits match the planted markers{detail}", not missing and not unexpected)
            check(f"dummy {name}: plants at least 3 scenarios", len(tp) + len(tp_inv) + len(fp) + len(gaps) >= 3)
        problems = inventory_problems(inv, expected(name))
        check(f"dummy {name}: inventory matches expectations{'' if not problems else ' [' + '; '.join(problems) + ']'}", not problems)
    uncovered = REQUIRED_IDS - all_tp_ids
    check(f"dummies: every scanner pattern is exercised by a planted true positive{'' if not uncovered else ' [missing ' + ', '.join(sorted(uncovered)) + ']'}", not uncovered)


def main():
    print(f"{'project':<26}{'true pos':>9}{'false pos':>10}{'gaps':>6}")
    total_gaps = []
    for name in projects():
        tp, fp, gaps = markers(name)
        print(f"{name:<26}{len(tp):>9}{len(fp):>10}{len(gaps):>6}")
        total_gaps += [(name, f, text) for f, text in gaps]
    print(f"\nKnown gaps ({len(total_gaps)}): problems a reviewer must find by hand because no detector exists yet\n")
    for name, f, text in total_gaps:
        print(f"- {name}/{f}: {re.sub(r'^.*?PLANTED:GAP\s*', '', text).rstrip(' ->')}")


if __name__ == "__main__":
    main()
