#!/usr/bin/env python3
"""List classes whose name appears nowhere else in the repo (dead-code candidates).

Usage: python unreferenced.py <repo-path> > unreferenced.json
Stdlib only. A class is a candidate when its name occurs once in its own file (the definition)
and in no other non-test source file. Dependency injection by interface, reflection and framework
discovery can use a class without naming it, so every candidate needs a read before it is reported.
"""
import json
import os
import re
import sys

SKIP_DIRS = {".git", "node_modules", "bin", "obj", "dist", "build", ".venv", "venv", "__pycache__",
             ".next", ".angular", "target", "vendor", "scalability-review", "migrations"}
TEST_DIRS = {"test", "tests", "__tests__", "spec", "specs", "e2e", "__mocks__", "loadtest", "loadtests", "load-test"}
SRC_EXT = {".cs", ".java", ".kt", ".py", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".vue"}
MAX_READ = 400_000
CLASS_RE = re.compile(r"^\s*(?:(?:public|internal|private|protected|static|abstract|sealed|partial|final|export|default|data|open)\s+)*"
                      r"class\s+([A-Z]\w*)", re.M)
TOKEN_RE = re.compile(r"[A-Za-z_]\w*")
# Found by name from outside the code: entry points, framework discovery, DI by annotation.
EXEMPT_NAME = re.compile(r"^(Program|Startup|Application|App|Main)$|(Controller|Config|Configuration|Module|Hub|Migration|Test|Tests|Exception|Error"
                         r"|Extensions?|ModelSnapshot|Activity|Fragment|Receiver)$")
# Found by tooling or the platform through a base type, not by name.
DISCOVERED_BASE = re.compile(r"\b(IDesignTimeDbContextFactory|Migration|ModelSnapshot|Activity|Fragment|BroadcastReceiver|IHostedService|BackgroundService)\b")
EXEMPT_FILE = {"models.py", "admin.py", "apps.py", "forms.py", "serializers.py", "urls.py", "settings.py", "__init__.py"}
ANNOTATED = re.compile(r"@(Component|Service|Repository|Configuration|RestController|Controller|Entity|SpringBootApplication"
                       r"|Injectable|NgModule|Directive|Pipe|Transactional|Scheduled)\b|\[(ApiController|Table)\b")


def is_test(rel):
    parts = rel.lower().split("/")
    name = rel.split("/")[-1]
    in_test_project = any(d.endswith((".tests", ".test", "tests")) for d in parts[:-1])
    return in_test_project or any(d in TEST_DIRS for d in parts[:-1]) or bool(re.search(r"(^test_|_test\.py$|\.(test|spec)\.[jt]sx?$|(Tests?|IT)\.(java|kt|cs)$|^locustfile)", name))


def find(root):
    root = os.path.abspath(root)
    files, test_files = {}, {}
    for dp, dns, fns in os.walk(root):
        dns[:] = [d for d in dns if d not in SKIP_DIRS]
        for fn in fns:
            if os.path.splitext(fn)[1].lower() not in SRC_EXT:
                continue
            full = os.path.join(dp, fn)
            rel = os.path.relpath(full, root).replace(os.sep, "/")
            try:
                with open(full, encoding="utf-8", errors="ignore") as f:
                    (test_files if is_test(rel) else files)[rel] = f.read(MAX_READ)
            except OSError:
                pass
    tokens = {rel: TOKEN_RE.findall(t) for rel, t in files.items()}
    sets = {rel: set(t) for rel, t in tokens.items()}
    test_sets = [set(TOKEN_RE.findall(t)) for t in test_files.values()]
    out = []
    for rel, text in files.items():
        if os.path.basename(rel).lower() in EXEMPT_FILE:
            continue
        lines = text.splitlines()
        for m in CLASS_RE.finditer(text):
            name = m.group(1)
            if EXEMPT_NAME.search(name):
                continue
            line_no = text.count("\n", 0, m.start()) + 1
            above = "\n".join(lines[max(0, line_no - 4):line_no])
            if ANNOTATED.search(above):
                continue
            declaration = lines[line_no - 1]
            if re.search(r"\bstatic\b", declaration) and "(this " in text:
                continue  # extension methods are called on a value, never through the class name
            if DISCOVERED_BASE.search(declaration) or (line_no < len(lines) and DISCOVERED_BASE.search(lines[line_no])
                                                       and ":" in declaration[declaration.find(name):]):
                continue
            if tokens[rel].count(name) > 1:
                continue  # used elsewhere in its own file (a constructor, a type argument, a call)
            if any(name in s for other, s in sets.items() if other != rel):
                continue
            entry = {"name": name, "file": rel, "line": line_no}
            if any(name in s for s in test_sets):
                entry["only_in_tests"] = True  # a test aid or dead code: the test project is the only user
            out.append(entry)
    return sorted(out, key=lambda d: (d["file"], d["line"]))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    json.dump({"unreferenced_types": find(sys.argv[1]),
               "note": "Candidates only: DI by interface, reflection and framework discovery can use a class without naming it. Read the code, then say so in the report."},
              sys.stdout, indent=2)
    print()
