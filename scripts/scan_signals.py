#!/usr/bin/env python3
"""Scan a repo for scalability anti-pattern candidates.

Usage: python scan_signals.py <repo-path> > signals.json
Stdlib only. Every hit is a CANDIDATE: read the code before reporting it.
Add patterns to PATTERNS; keep each one narrow to limit false positives.
"""
import json
import os
import re
import sys

SKIP_DIRS = {".git", "node_modules", "bin", "obj", "dist", "build", ".venv", "venv",
             "__pycache__", ".next", ".angular", "target", "vendor", "scalability-review",
             ".demo-build", "publish", "coverage", ".gradle", "Pods"}  # build and publish output
# Test code is not production load: skip these directories and file names.
TEST_DIRS = {"test", "tests", "__tests__", "spec", "specs", "e2e", "__mocks__"}
TEST_FILE_RE = re.compile(r"(^test_.*\.py$|_test\.py$|\.(test|spec)\.[jt]sx?$|[a-z0-9](Tests?|IT)\.(java|kt|cs)$)")
MAX_FILE = 600_000
MINIFIED_LINE = 800  # a source line this long means a bundle, not code someone wrote
# Generated service-worker files and the copy of the web build inside a Capacitor project.
GENERATED_RE = re.compile(r"(^|/)(ngsw-worker|safety-worker|worker-basic\.min)\.js$|/assets/public/|/App/App/public/")
MAX_HITS_PER_ID = 60
JS = {".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".vue"}
PY = {".py"}
CS = {".cs"}
JV = {".java", ".kt"}
SRC = JS | PY | CS | JV
CFG = {".yml", ".yaml", ".properties", ".xml", ""}  # "" = Dockerfile  # only files named like CFG_FILE_RE are scanned
CFG_FILE_RE = re.compile(r"^((application|bootstrap)[\w.-]*\.(ya?ml|properties)|logback[\w.-]*\.xml|Dockerfile[\w.-]*|docker-compose[\w.-]*\.ya?ml)$", re.I)

# id, layer, title, regex, extensions, why
PATTERNS = [
    ("APP-BLOCK", "app", "Synchronous I/O in server code", r"\b(readFileSync|writeFileSync|execSync|spawnSync)\b", JS,
     "Blocks the event loop; throughput collapses under concurrency."),
    ("APP-BLOCK", "app", "Blocking call on async result", r"(Async\([^()]*\)|\bTask\w*|\bawait\b[^;]*)\.Result\b|\.GetAwaiter\(\)\.GetResult\(\)|\.Wait\(\)", CS,
     "Thread-pool starvation under load."),
    ("APP-BLOCK", "app", "time.sleep in server code", r"\btime\.sleep\(", PY,
     "Blocks a worker; fatal inside async routes."),
    ("APP-STATE", "app", "In-memory state/session/cache", r"MemoryStore|LocMemCache|IMemoryCache|ConcurrentHashMap<|lru_cache|stickySession|ARRAffinity|SessionAffinity", SRC,
     "Per-instance state breaks when scaled out; check whether it is only a cache."),
    ("APP-STATE", "app", "Local file writes for uploads", r"\b(multer\(\{\s*dest|diskStorage|save\(.*\.(jpg|png|pdf)|Path\.Combine\(.*wwwroot)", SRC,
     "Local disk is not shared between instances."),
    ("DATA-UNBOUNDED", "data", "Unbounded SELECT *", r"(?i)select\s+\*\s+from", SRC,
     "Fetches every column; add projection and paging."),
    ("DATA-UNBOUNDED", "data", "find-all without paging", r"\.(findAll|findMany|find_all)\(\s*\)|\.objects\.all\(\)|\.ToList\(\)|\.all\(\)\s*$", SRC,
     "Loads whole tables as they grow."),
    ("DATA-POOL", "data", "Direct connection creation", r"createConnection\(|psycopg2\.connect\(|new SqlConnection\(|DriverManager\.getConnection\(|mysql\.connector\.connect\(", SRC,
     "Check connections are pooled and pool size x instances stays under the DB limit."),
    ("RES-TIMEOUT", "resilience", "HTTP call without timeout", r"\brequests\.(get|post|put|delete|patch)\((?!.*timeout)", PY,
     "A slow dependency ties up workers indefinitely."),
    ("RES-TIMEOUT", "resilience", "axios call without timeout", r"\baxios\.(get|post|put|delete|patch)\((?!.*timeout)", JS,
     "A slow dependency holds the request open; set a timeout (a global axios.defaults.timeout also counts: confirm before reporting)."),
    ("APP-BLOCK", "app", "Blocking HTTP client in an async route", r"\brequests\.(get|post|put|delete|patch)\(", PY,
     "requests is synchronous; inside async def it stalls the event loop. Use httpx.AsyncClient or a plain def route."),
    ("RES-TIMEOUT", "resilience", "New HttpClient per use", r"new HttpClient\(", CS,
     "Socket exhaustion; use IHttpClientFactory with timeout/retry policies."),
    ("DATA-LAZY", "data", "EF Core lazy-loading proxies", r"UseLazyLoadingProxies\(", CS,
     "Every navigation property access can run a hidden query (N+1); use Include or projections."),
    ("RES-RETRY", "resilience", "EF Core SQL Server without retry on transient failure", r"UseSqlServer\((?!.*EnableRetryOnFailure)", CS,
     "Brief connection drops during failover or scale events become user errors; enable EnableRetryOnFailure (check multi-line options before reporting)."),
    ("APP-PATH", "app", "Client-supplied name used in a file path", r"Path\.Combine\(.*\.FileName|File\.(Create|OpenWrite|WriteAllBytes)\(.*\.FileName|path\.(join|resolve)\(.*(originalname|req\.(params|query|body))|(createWriteStream|createReadStream|writeFile|readFile|sendFile)\(.*req\.(params|query|body)|os\.path\.join\(.*(request\.(GET|POST|args|form)|\.filename)|(new File|Paths\.get)\(.*(getOriginalFilename|getParameter)", SRC,
     "Path traversal (../) lets a client read or overwrite files outside the folder. Mostly a security problem, not scalability: note it, do not score it; it also hints that uploads sit on local disk."),
    ("OBS-LOGS", "observability", "Unstructured logging", r"\bconsole\.log\(|\bprint\(|System\.out\.println\(|Console\.WriteLine\(", SRC,
     "Hard to search and correlate at scale (report count, not every hit)."),
    ("FE-BUNDLE", "frontend", "Whole-library import", r"from\s+['\"](lodash|moment|rxjs/Rx)['\"]|require\(['\"](lodash|moment)['\"]\)", JS,
     "Large bundle; import specific functions or use lighter libraries."),
    # Java / Spring source
    ("OBS-LOGS", "observability", "Log message built by string concatenation", r"\blog(ger)?\.(trace|debug|info|warn|error)\(\s*\"[^\"]*\"\s*\+", JV,
     "Builds the string even when the level is off; use {} placeholders. Per-request logging at high RPS is costly."),
    ("OBS-LOGS", "observability", "Exception logged without stack trace", r"\blog(ger)?\.error\(\s*\w+\.getMessage\(\)\s*\)", JV,
     "Loses the stack trace; log.error(\"msg\", e) keeps it."),
    ("DATA-TXN", "data", "@Transactional without readOnly", r"^\s*@Transactional\s*$", JV,
     "Every method, including reads, runs in a read-write transaction; mark read paths readOnly = true (also needed for replica routing)."),
    ("DATA-EAGER", "data", "Eager fetch", r"FetchType\.EAGER", JV,
     "Loads the association on every query; a common source of N+1 and wide joins."),
    ("APP-SCHED", "app", "@Scheduled job", r"@Scheduled\(", JV,
     "Runs on every instance once scaled out; needs a lock (ShedLock) or a single scheduler."),
    # Config files (application*.yml/.properties, logback*.xml)
    ("DATA-SCHEMA", "data", "Hibernate changes the schema at startup", r"ddl-auto\s*[:=]\s*(update|create|create-drop)\b", CFG,
     "Every instance may alter the schema at boot; use versioned migrations and ddl-auto validate/none."),
    ("DATA-OSIV", "data", "open-in-view enabled", r"open-in-view\s*[:=]\s*true", CFG,
     "Holds a DB connection for the whole request, including view rendering and remote calls."),
    ("OBS-LOGS", "observability", "Verbose log level or SQL logging in main config", r"<root\s+level=\"(DEBUG|TRACE)\"|show[-_]sql\s*[:=]\s*true", CFG,
     "Log volume and cost grow with traffic; keep INFO or higher in production profiles."),
    ("INFRA-IMAGE", "infra", "Deprecated or end-of-life base image", r"^\s*FROM\s+(--platform=\S+\s+)?(openjdk|adoptopenjdk|centos)\b", CFG,
     "The image is deprecated upstream and gets no security updates; use eclipse-temurin, a distroless or a maintained OS image."),
    ("INFRA-IMAGE", "infra", "Image tag is latest", r"^\s*(FROM\s+(--platform=\S+\s+)?|image:\s*)\S+:latest\b", CFG,
     "Builds are not reproducible and a rollback cannot restore the same image; pin a version or digest."),
    ("FE-POLL", "frontend", "Polling loop", r"setInterval\(", JS,
     "Check if it calls the API; use push or longer intervals with backoff."),
]
COMPILED = [(i, l, t, re.compile(r), e, w) for i, l, t, r, e, w in PATTERNS]
IMPORT_RE = re.compile(r"^(import\s|from\s+\S+\s+import\s|using\s+[\w.]+;)")
# Code that runs once or by hand, not on the request path: hits there are usually noise for these ids.
NOISE_IDS = {"APP-BLOCK", "OBS-LOGS"}
NOISE_DIRS = {"scripts", "script", "cli", "tools", "migrations", "seeds", "seed", "bin"}
NOISE_STEM_RE = re.compile(r"^(boot|bootstrap|seed|migrate|migration|setup|cli|manage)\b", re.I)


def likely_startup_or_cli(rel):
    parts = rel.lower().split("/")
    return any(d in NOISE_DIRS for d in parts[:-1]) or bool(NOISE_STEM_RE.match(os.path.splitext(parts[-1])[0]))
LOOP_RE = {
    "js": re.compile(r"\b(for|while)\s*\(|\.forEach\(|\.map\("),
    "py": re.compile(r"^\s*(for|while)\s"),
    "cs": re.compile(r"\b(foreach|for|while)\s*\("),
    "jv": re.compile(r"\b(for|while)\s*\(|\.forEach\("),
}
QUERY_RE = re.compile(r"\.(find|findOne|findUnique|findFirst|findById|query|execute|get|first|filter|select|"
                      r"FirstOrDefault|Single|Load|getOne|getById|save)\w*\(|\bfetch\(|axios\.|requests\.|"
                      r"HttpClient|\.(Get|Post)Async\(")


def is_test_path(rel):
    parts = rel.lower().split("/")
    if any(d in TEST_DIRS for d in parts[:-1]):
        return True
    return bool(TEST_FILE_RE.search(rel.split("/")[-1]))


def is_config(name):
    return bool(CFG_FILE_RE.match(name))


def is_generated(rel, lines):
    return bool(GENERATED_RE.search(rel)) or any(len(ln) > MINIFIED_LINE for ln in lines)


def kind(ext):
    return "js" if ext in JS else "py" if ext in PY else "cs" if ext in CS else "jv" if ext in JV else None


def scan_file(path, rel, hits, counts):
    ext = os.path.splitext(path)[1].lower()
    if ext not in SRC and not is_config(os.path.basename(path)):
        return
    try:
        if os.path.getsize(path) > MAX_FILE:
            return
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            lines = f.read().splitlines()
    except OSError:
        return
    if is_generated(rel, lines):
        return
    k = kind(ext)
    is_async_py = ext in PY and any("async def" in ln for ln in lines)
    for n, line in enumerate(lines, 1):
        stripped = line.strip()
        if not stripped or stripped.startswith(("//", "#", "*", "/*", "<!--")):
            continue
        if ext not in JS and IMPORT_RE.match(stripped):
            continue  # an import line is not a use (JS keeps them: FE-BUNDLE reads imports)
        for pid, layer, title, rx, exts, why in COMPILED:
            if ext not in exts or not rx.search(line):
                continue
            if pid == "APP-BLOCK" and ext in PY and not is_async_py:
                continue
            if pid == "RES-RETRY" and (any("EnableRetryOnFailure" in w for w in lines[n - 1:n + 8])
                                       or any("IDesignTimeDbContextFactory" in w for w in lines)):
                continue  # retry set in the options lambda a few lines below, or design-time tooling only
            add(hits, counts, pid, layer, title, why, rel, n, stripped)
        # Query or remote call inside a loop (N+1 candidate)
        if k and QUERY_RE.search(line) and not LOOP_RE[k].search(line):
            window = lines[max(0, n - 5):n - 1]
            if any(LOOP_RE[k].search(w) for w in window):
                add(hits, counts, "DATA-N1", "data", "Query or call inside a loop",
                    "Possible N+1: one query/call per item. Confirm it is a loop over data rows.",
                    rel, n, stripped)
        if k == "js" and "await " in line and any(re.search(r"\bfor\s*\(|\bfor\s+await", w)
                                                  for w in lines[max(0, n - 3):n - 1]):
            add(hits, counts, "APP-LOOPAWAIT", "app", "await inside loop",
                "Sequential awaits per item; batch or run with bounded concurrency.", rel, n, stripped)


def add(hits, counts, pid, layer, title, why, rel, n, snippet):
    counts[pid] = counts.get(pid, 0) + 1
    if sum(1 for h in hits if h["id"] == pid) < MAX_HITS_PER_ID:
        hit = {"id": pid, "layer": layer, "title": title, "file": rel, "line": n,
               "snippet": snippet[:160], "why": why}
        if pid in NOISE_IDS and likely_startup_or_cli(rel):
            hit["likely_noise"] = "start-up or command-line code, not the request path; confirm, then dismiss"
        hits.append(hit)


def main(root):
    root = os.path.abspath(root)
    hits, counts = [], {}
    skipped_tests = []
    for dp, dns, fns in os.walk(root):
        dns[:] = [d for d in dns if d not in SKIP_DIRS]
        for fn in fns:
            full = os.path.join(dp, fn)
            rel = os.path.relpath(full, root).replace(os.sep, "/")
            if (os.path.splitext(fn)[1].lower() in SRC or is_config(fn)) and is_test_path(rel):
                skipped_tests.append(rel)
                continue
            scan_file(full, rel, hits, counts)
    json.dump({"hits": hits, "counts": counts, "skipped_test_files": len(skipped_tests),
               "note": f"Candidates only (max {MAX_HITS_PER_ID} hits listed per id; counts are totals). "
                       "Test files are skipped (see skipped_test_files); say so in the coverage notes. Confirm each by reading the code. Absences (no queue, no cache, one instance) are not detected here; see inventory.json."},
              sys.stdout, indent=2)
    print()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
