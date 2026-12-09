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


def iac_checks(infra, iac):
    """Compare the file's compute claims with the Bicep or Terraform the repo defines (iac_facts.py)."""
    if not iac or not iac.get("compute"):
        return []
    found = []
    skus = {str(c["sku"]).lower() for c in iac["compute"] if c.get("sku")}
    claimed_sku = value(infra, "compute.sku")
    if claimed_sku and skus and str(claimed_sku).lower() not in skus:
        found.append({"field": "compute.sku", "file_says": str(claimed_sku),
                      "repo_shows": f"templates define {', '.join(sorted(skus))}"})
    counts = {c["instances"] for c in iac["compute"] if c.get("instances") is not None}
    claimed_n = value(infra, "compute.instances")
    if claimed_n and counts and claimed_n not in counts:
        found.append({"field": "compute.instances", "file_says": f"{claimed_n} instances",
                      "repo_shows": f"templates set {', '.join(str(n) for n in sorted(counts))}"})
    autoscale = value(infra, "compute.autoscale.enabled")
    if autoscale is True and not iac.get("autoscale"):
        found.append({"field": "compute.autoscale.enabled", "file_says": "autoscaling enabled",
                      "repo_shows": "no autoscale setting or scaling range in the Bicep or Terraform"})
    if autoscale is False and iac.get("autoscale"):
        found.append({"field": "compute.autoscale.enabled", "file_says": "autoscaling off",
                      "repo_shows": "an autoscale setting or scaling range is defined in the Bicep or Terraform"})
    return found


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
    found += iac_checks(infra, inventory.get("iac"))
    mismatches = [dict(m, action="Ask the user which is correct and record the answer in notes.md") for m in found if m]
    return {"mismatches": mismatches,
            "not_checked": ["database.* and cdn.* (and compute values the templates leave to parameters): "
                            "compare by hand against the Bicep, Terraform, Helm values or app config"]}


def main(inventory_path, infra_path):
    with open(inventory_path, encoding="utf-8") as f:
        inventory = json.load(f)
    json.dump(compare(inventory, load_infrastructure(infra_path)), sys.stdout, indent=2)
    print()


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
