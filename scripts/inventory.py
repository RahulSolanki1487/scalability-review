#!/usr/bin/env python3
"""Inventory a repo: stacks, datastores, queues, deploy files, entry points.

Usage: python inventory.py <repo-path> > inventory.json
Stdlib only. Heuristic: it reports what it finds by file name and keyword.
"""
import json
import os
import re
import sys

import iac_facts
import unreferenced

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
    "java_starters": ["spring-boot-starter-data-jpa", "spring-boot-starter-actuator"],
    "load_testing": ["k6", "locust", "jmeter", "gatling", "artillery", "nbomber"],
}
DEPLOY_NAMES = {"Dockerfile", "docker-compose.yml", "docker-compose.yaml", "Chart.yaml",
                "azure-pipelines.yml", "Jenkinsfile", "serverless.yml", "host.json"}
DEPLOY_EXT = {".tf": "terraform", ".bicep": "bicep"}
CONFIG_RE = re.compile(r"^(application|bootstrap)[\w.-]*\.(ya?ml|properties)$", re.I)
TEST_DIRS = {"test", "tests", "__tests__", "spec", "specs", "e2e"}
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
    config_texts, config_files = [], []
    base_images, java_version, boot_version = [], None, None
    dotnet_targets, runtimes = {}, []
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
            if CONFIG_RE.match(fn) and not any(d in TEST_DIRS for d in rel.lower().split("/")[:-1]):
                config_files.append(rel)
                config_texts.append(read(full).lower())
            if fn.lower().startswith("dockerfile"):
                base_images += re.findall(r"^\s*FROM\s+(?:--platform=\S+\s+)?(\S+)", read(full), re.M | re.I)
            if ext == ".csproj":
                m = re.search(r"<TargetFrameworks?>\s*([^<\s;]+)", read(full))
                if m:
                    dotnet_targets[rel] = m.group(1)
            if fn == "pom.xml":
                t = read(full)
                m = re.search(r"<java\.version>\s*([^<\s]+)", t)
                java_version = java_version or (m.group(1) if m else None)
                m = re.search(r"spring-boot-starter-parent</artifactId>\s*<version>\s*([^<\s]+)", t)
                boot_version = boot_version or (m.group(1) if m else None)
            if ext in DEPLOY_EXT:
                stacks.add(DEPLOY_EXT[ext])
            if fn == "package.json":
                m = re.search(r'"node"\s*:\s*"([^"]+)"', read(full))
                if m:
                    runtimes.append(f"Node {m.group(1)} (engines in {rel})")
            if fn == ".python-version":
                runtimes.append(f"Python {read(full).strip()} ({rel})")
            if fn == "pyproject.toml":
                m = re.search(r'requires-python\s*=\s*"([^"]+)"', read(full))
                if m:
                    runtimes.append(f"Python {m.group(1)} (requires-python in {rel})")
            if fn == "requirements.txt":
                m = re.search(r"^django==([\w.]+)", read(full), re.M | re.I)
                if m:
                    runtimes.append(f"Django {m.group(1)} ({rel})")
            if fn in DEPLOY_NAMES or ext in DEPLOY_EXT:
                deploy.append(rel)
            if ext in (".yml", ".yaml") and ("k8s" in rel.lower() or "kube" in rel.lower()
                                             or "helm" in rel.lower() or "deploy" in rel.lower()):
                t = "\n".join(ln for ln in read(full).splitlines() if not ln.lstrip().startswith("#"))  # ignore comments
                if re.search(r"replicas:\s*1\b", t): k8s["replicas_1"] = True
                if "HorizontalPodAutoscaler" in t or "ScaledObject" in t: k8s["hpa"] = True
                if "readinessProbe" in t or "livenessProbe" in t: k8s["probes"] = True
                if "resources:" in t and "limits:" in t: k8s["resources"] = True
            if ext in (".js", ".ts", ".py", ".cs", ".java", ".kt", ".go", ".rb", ".php"):
                src = read(full)
                if ext == ".cs" and ("AddRateLimiter" in src or "UseRateLimiter" in src):
                    found["resilience"].add("AspNetCore RateLimiter (built in)")
                n = len(ROUTE_RE.findall(src))
                if n:
                    routes[rel] = n
            if fn.lower().startswith(("k6", "locustfile")) or "loadtest" in rel.lower():
                found["load_testing"].add(rel)
    spring = None
    if "spring-boot" in found["frameworks"]:
        cfg = "\n".join(config_texts)
        starters = found["java_starters"]
        spring = {
            "config_files": config_files,
            "data_jpa": "spring-boot-starter-data-jpa" in starters,
            "actuator": "spring-boot-starter-actuator" in starters,
            "hikari_configured": "hikari" in cfg,
            "management_configured": bool(re.search(r"^\s*management[:.]", cfg, re.M)),
            "open_in_view_set": "open-in-view" in cfg,
        }
    spring_hints = []
    if spring:
        if spring["data_jpa"] and not spring["hikari_configured"]:
            spring_hints.append("Spring Boot + JPA: no Hikari pool settings in application config (default maximum-pool-size is 10)")
        if spring["data_jpa"] and not spring["open_in_view_set"]:
            spring_hints.append("Spring Boot + JPA: spring.jpa.open-in-view not set (defaults to true: a DB connection is held for the whole request)")
        if spring["actuator"] and not spring["management_configured"]:
            spring_hints.append("actuator dependency present but no management.* config (no metrics export, default endpoint exposure)")
    lifecycle = [f"{tf} (TargetFramework in {f})" for f, tf in sorted(dotnet_targets.items())] + sorted(runtimes) + \
                ([f"Java {java_version} (pom.xml)"] if java_version else []) + \
                ([f"Spring Boot {boot_version} (pom.xml parent)"] if boot_version else []) + \
                [f"base image {i} (Dockerfile)" for i in base_images if i.lower() != "scratch"]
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
        "spring": spring,
        "lifecycle_to_check": lifecycle,
        "iac": iac_facts.collect(root),
        "unreferenced_types": unreferenced.find(root),
        "busiest_route_files": [{"file": f, "routes": n} for f, n in top_route_files],
        "extension_counts": dict(sorted(ext_count.items(), key=lambda kv: -kv[1])[:12]),
        "absence_hints": [h for h in [
            "no queue/worker library found" if not found["queues"] else None,
            "no cache library found" if not found["caches"] else None,
            "no rate limiting library found" if not found["resilience"] else None,
            "no metrics/tracing library found" if not found["observability"] else None,
            "no load test config found" if not found["load_testing"] else None,
            "no deploy/IaC files found" if not deploy else None,
        ] if h] + spring_hints,
        "note": "Heuristic output. Confirm by reading the code.",
    }
    json.dump(out, sys.stdout, indent=2)
    print()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
