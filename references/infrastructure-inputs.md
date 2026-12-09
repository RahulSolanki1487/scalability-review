# Infrastructure inputs

Read when: step 1 (collecting inputs) and step 3 (capacity). The skill makes better recommendations when it knows what is actually deployed, not only what the repo contains.

## Where the inputs come from

1. A file: the user passes a path, or `scalability-review/infrastructure.json` already exists. Copy it into the review folder; never edit the original. See `examples/infrastructure.json`.
2. Questions: run `python scripts/infra_inputs.py scalability-review/infrastructure.json <cloud>`. Its `missing` list holds every unanswered question with a prompt and, for the compute service, suggested options. Ask them all in one message, together with the step-1 questions, and offer "unknown" as an answer. Save the answers into `infrastructure.json`.

A key that is absent has not been asked. `null` means the user said "unknown": do not ask again. Only ask the conditional questions (autoscale min and max, cache service) when the answer that triggers them is yes.

## Fields

| Field | Used for |
| --- | --- |
| compute.service, sku | Names the right platform advice (App Service plan limits, Container Apps scale rules, AKS node pools) |
| compute.instances | Gap between today and the instances needed for the target (`current` in capacity.json) |
| compute.autoscale.* | Retires the needs_autoscaling flag; check the rules and scale-out time against spike length instead |
| database.max_connections | Checks instances x pool size against the real limit instead of a guess |
| database.read_replicas, pooler | Retires the replica flag; if a pooler exists, connection counts are less binding |
| cache, queue, cdn present | Do not recommend what exists; check it is used where it matters |
| measured.rps_per_instance, p95_latency_s | Turns instance and connection figures from "unverified" into verified numbers |
| measured.cpu_percent_at_peak | If high today, treat headroom as already spent; weigh scale-out above code fixes |
| measured.monthly_cost_usd | Compared with monthly_budget_usd: scaling must fit the remainder |

## Conflicts with the repo

After inventory, run `python scripts/infra_compare.py scalability-review/inventory.json scalability-review/infrastructure.json`. It lists places where the file and the repo disagree (a cache the file has but the manifests lack, autoscaling that the manifests do not define). For each mismatch, ask the user which is correct, every time; do not decide for them. Record the answer in notes.md and fix infrastructure.json if the user says the file is wrong. It also compares the compute SKU, instance count and autoscaling with the Bicep or Terraform in the repo (`iac` in inventory.json). Fields it cannot check (database settings, anything the templates leave to parameters) you compare by hand against Helm values or app config when those exist.

## Using the answers

- Never recommend a component the file says exists. Recommend checking it is configured and used.
- Name current SKUs and limits in recommendations ("raise the plan from P1v3" beats "scale up").
- Figures that came from measured values are verified; everything else stays labelled unverified.
- Mention in the report notes which inputs came from the file, which from answers, and which are unknown.
