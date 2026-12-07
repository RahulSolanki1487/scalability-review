#!/usr/bin/env python3
"""Inventory a repo: stacks, datastores, queues, deploy files, entry points.

Usage: python inventory.py <repo-path> > inventory.json
Stdlib only. Heuristic: it reports what it finds by file name and keyword.
"""
import json
import os
import re
import sys

SKIP_DIRS = {".git", "node_modules", "bin", "obj", "dist", "build", ".venv", "venv",
             "__pycache__", ".next", ".angular", "target", "vendor", ".idea", ".vscode",
             "scalability-review"}
MAX_READ = 400_000

MANIFESTS = {
    "package.json": "node", "requirements.txt": "python", "pyproject.toml": "python",
    "Pipfile": "python", "pom.xml": "java", "build.gradle": "java", "build.gradle.kts": "java",
    "angular.json": "angular", "go.mod": "go", "Gemfile": "ruby", "composer.json": "php",
}
KEYWORDS = {
    "frameworks": ["express", "fastify", "@nestjs", "next", "nuxt", "django", "fastapi", "flask",
                   "spring-boot", "Microsoft.AspNetCore", "react", "vue", "@angular/core"],
    "datastores": ["postgres", "pg", "mysql", "mongodb", "mongoose", "sequelize", "typeorm", "prisma",
                   "sqlalchemy", "psycopg", "Microsoft.EntityFrameworkCore", "Microsoft.Data.SqlClient",
                   "hibernate", "spring-data", "cosmos", "dynamodb", "sqlite"],
    "caches": ["redis", "ioredis", "memcached", "IDistributedCache", "IMemoryCache", "LocMemCache"],
    "queues": ["bullmq", "bull", "bee-queue", "celery", "rq", "dramatiq", "rabbitmq", "amqplib",
               "kafka", "ServiceBus", "azure-servicebus", "sqs", "hangfire", "masstransit"],
    "resilience": ["express-rate-limit", "rate-limiter", "slowapi", "polly", "resilience4j",
                   "opossum", "tenacity", "AspNetCoreRateLimit"],
    "observability": ["opentelemetry", "prom-client", "prometheus", "applicationinsights",
                      "datadog", "newrelic", "sentry", "serilog", "winston", "pino"],
    "load_testing": ["k6", "locust", "jmeter", "gatling", "artillery", "nbomber"],
}
DEPLOY_NAMES = {"Dockerfile", "docker-compose.yml", "docker-compose.yaml", "Chart.yaml",
                "azure-pipelines.yml", "Jenkinsfile", "serverless.yml", "host.json"}
DEPLOY_EXT = {".tf": "terraform", ".bicep": "bicep"}
ROUTE_RE = re.compile(r"(@(Get|Post|Put|Delete|Patch)Mapping|@app\.(get|post|put|delete|route)|"
                      r"\b(app|router)\.(get|post|put|delete|patch)\(|\[Http(Get|Post|Put|Delete)|"
                      r"path\(|@Controller|MapGet\(|MapPost\()")


def read(path):
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            return f.read(MAX_READ)
    except OSError:
        return ""


def main(root):
    root = os.path.abspath(root)
    stacks, deploy, manifests, routes = set(), [], [], {}
    found = {k: set() for k in KEYWORDS}
    k8s = {"replicas_1": False, "hpa": False, "probes": False, "resources": False}
    ext_count = {}
    for dp, dns, fns in os.walk(root):
        dns[:] = [d for d in dns if d not in SKIP_DIRS]
        for fn in fns:
            full = os.path.join(dp, fn)
            rel = os.path.relpath(full, root).replace(os.sep, "/")
            ext = os.path.splitext(fn)[1].lower()
            ext_count[ext] = ext_count.get(ext, 0) + 1
            if fn in MANIFESTS or ext in (".csproj", ".sln"):
                stacks.add("dotnet" if ext in (".csproj", ".sln") else MANIFESTS[fn])
                manifests.append(rel)
                text = read(full).lower()
                for cat, words in KEYWORDS.items():
                    for w in words:
                        if w.lower() in text:
                            found[cat].add(w)
            if fn in DEPLOY_NAMES or ext in DEPLOY_EXT:
                deploy.append(rel)
            if ext in (".yml", ".yaml") and ("k8s" in rel.lower() or "kube" in rel.lower()
                                             or "helm" in rel.lower() or "deploy" in rel.lower()):
                t = read(full)
                if re.search(r"replicas:\s*1\b", t): k8s["replicas_1"] = True
                if "HorizontalPodAutoscaler" in t or "ScaledObject" in t: k8s["hpa"] = True
                if "readinessProbe" in t or "livenessProbe" in t: k8s["probes"] = True
                if "resources:" in t and "limits:" in t: k8s["resources"] = True
            if ext in (".js", ".ts", ".py", ".cs", ".java", ".kt", ".go", ".rb", ".php"):
                n = len(ROUTE_RE.findall(read(full)))
                if n:
                    routes[rel] = n
            if fn.lower().startswith(("k6", "locustfile")) or "loadtest" in rel.lower():
                found["load_testing"].add(rel)
    top_route_files = sorted(routes.items(), key=lambda kv: -kv[1])[:10]
    shape = "monorepo" if len([m for m in manifests if m.endswith("package.json")]) > 2 or \
        len([m for m in manifests if m.endswith(".csproj")]) > 3 else "single-or-small"
    out = {
        "root": root,
        "stacks": sorted(stacks),
        "manifests": manifests[:50],
        "detected": {k: sorted(v) for k, v in found.items()},
        "deploy_files": deploy[:50],
        "kubernetes_signals": k8s,
        "architecture_shape_guess": shape,
        "busiest_route_files": [{"file": f, "routes": n} for f, n in top_route_files],
        "extension_counts": dict(sorted(ext_count.items(), key=lambda kv: -kv[1])[:12]),
        "absence_hints": [h for h in [
            "no queue/worker library found" if not found["queues"] else None,
            "no cache library found" if not found["caches"] else None,
            "no rate limiting library found" if not found["resilience"] else None,
            "no metrics/tracing library found" if not found["observability"] else None,
            "no load test config found" if not found["load_testing"] else None,
            "no deploy/IaC files found" if not deploy else None,
        ] if h],
        "note": "Heuristic output. Confirm by reading the code.",
    }
    json.dump(out, sys.stdout, indent=2)
    print()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
