# Greenfield hosting plan

Read when: the app has no hosting yet.

## Flow

1. Run `python scripts/infra_inputs.py scalability-review/infrastructure.json <cloud>` with `compute.service` set to `none` (create the file with only that if needed). Ask the questions it lists, in one message with the step-1 questions: operations capacity, provider preference, region, compliance. See `examples/infrastructure-greenfield.json`.
2. Run `capacity.py`, then `python scripts/plan_infra.py scalability-review/params.json scalability-review/infrastructure.json > scalability-review/infra-plan.json`.
3. Read the code as usual (steps 2 and 4). The findings tell you what must change before the first deploy (local state, no pooling, unbounded queries); the plan tells you where to run it.
4. Check each recommended service is currently offered before presenting it. Present the plan with the findings; `render_report.py` adds both to one report.

## What the plan contains

- **Stages:** launch (today's peak plus headroom), growth (3x, only when growth is above 3x) and target. Each has target RPS, instances (never below 2), DB connections, which components to include, consider or leave for later, and the measurement that says when to move up.
- **Options by provider:** for each component, a primary pick per provider, alternatives, and options to avoid with the reason (needs more operations capacity than the team has, or does not support the database engine). All three providers are always shown; the preferred one is marked, not favoured.
- **Cost drivers, not prices:** each option lists what the bill depends on. Never quote a price from memory.
- **First-deploy checklist** and notes on assumptions.

## Operations capacity

`low` means managed services only; `medium` can run containers and a few VMs; `high` can run clusters and databases. If the user does not say, it is derived from team size (1-2 low, 3-6 medium, more high) and the plan says so. When no option fits (for example no low-operations monitoring on self-hosted), the plan names the closest option and you should recommend a managed service from another provider for that component.

## Judgment you still apply

- A cache, queue or read replica is `consider` until the code shows the need (see scoring.md flags). Do not add them to the launch setup.
- Prefer one provider's managed database even for a self-hosted app when the team is small: running a database is the largest hidden cost.
- Fit the plan to the budget by comparing cost drivers, not by guessing totals.
- The catalog (`references/hosting-options.json`) is data. When a service is renamed or retired, edit it there; no code change is needed.
