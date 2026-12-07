#!/usr/bin/env python3
"""Compare infrastructure.json with what inventory.py found in the repo.

Usage: python infra_compare.py inventory.json infrastructure.json > infra-mismatches.json
Stdlib only. A mismatch is not an error: the file may describe production while the repo is
stale, or the reverse. The reviewer must ask the user which one is correct, every time.
"""
import json
import sys

from infra_inputs import load_infrastructure, value

KUBERNETES = {"aks", "eks", "kubernetes", "k8s", "gke"}


def presence_check(infra, detected, flag_path, label, category):
    claimed = value(infra, flag_path)
    found = detected.get(category, [])
    if claimed is True and not found:
        return {"field": flag_path, "file_says": f"{label} exists",
                "repo_shows": f"no {label} library or client in the manifests"}
    if claimed is False and found:
        return {"field": flag_path, "file_says": f"no {label}",
                "repo_shows": f"{label} library found: {', '.join(found)}"}
    return None


def compare(inventory, infra):
    detected = inventory.get("detected", {})
    k8s = inventory.get("kubernetes_signals", {})
    found = [
        presence_check(infra, detected, "cache.present", "cache", "caches"),
        presence_check(infra, detected, "queue.present", "queue", "queues"),
    ]
    if str(value(infra, "compute.service") or "").lower() in KUBERNETES:
        autoscale = value(infra, "compute.autoscale.enabled")
        if autoscale is True and not k8s.get("hpa"):
            found.append({"field": "compute.autoscale.enabled", "file_says": "autoscaling enabled",
                          "repo_shows": "no HorizontalPodAutoscaler or ScaledObject in the manifests"})
        if autoscale is False and k8s.get("hpa"):
            found.append({"field": "compute.autoscale.enabled", "file_says": "autoscaling off",
                          "repo_shows": "an autoscaler is defined in the manifests"})
        instances = value(infra, "compute.instances")
        if instances and instances > 1 and k8s.get("replicas_1"):
            found.append({"field": "compute.instances", "file_says": f"{instances} instances",
                          "repo_shows": "manifests set replicas: 1"})
    mismatches = [dict(m, action="Ask the user which is correct and record the answer in notes.md") for m in found if m]
    return {"mismatches": mismatches,
            "not_checked": ["compute.sku, compute.instances (outside Kubernetes), database.* and cdn.*: "
                            "compare by hand against Bicep, Terraform, Helm values or app config if present"]}


def main(inventory_path, infra_path):
    with open(inventory_path, encoding="utf-8") as f:
        inventory = json.load(f)
    json.dump(compare(inventory, load_infrastructure(infra_path)), sys.stdout, indent=2)
    print()


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
