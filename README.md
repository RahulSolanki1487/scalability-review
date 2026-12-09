# scalability-review

A Claude skill that reviews a code repository for scalability. You give it your traffic and growth targets; it reads the repo and returns a ranked list of fixes, each with file and line evidence, why it matters at your load, a recommendation and a way to verify it.

Status: version 0.5.1 (see [CHANGELOG.md](CHANGELOG.md)). Validated on real runs against a Spring Boot and React app and a .NET, Angular and Bicep app, and on [dummy projects](tests/dummies/README.md) with planted problems for Node, Python, .NET, React, Angular, Vue, Azure Bicep, AWS Terraform and self-hosted setups. The scanner has tested patterns for Node, Python, .NET and Java; frontend checks cover React, Angular and Vue.

## What it does

1. **Asks for the numbers first:** peak RPS or users, growth multiplier and horizon, data size and growth, cloud, team size, budget, traffic shape, headroom. It also asks about the infrastructure that is deployed today (compute, database, cache, queue, CDN, measured numbers), or reads it from an `infrastructure.json` file and asks only for what is missing. It does not scan before it has them.
2. **Discovers the repo:** stacks, datastores, queues, caches, deploy files, busiest routes, and runtime, framework and image versions to check for support status (.NET target framework, Node, Python, Django, Java, Spring Boot, base images). It also reads Bicep and Terraform for facts and hints (single instance, no autoscale, small database tier, no zone redundancy, public storage, no alarms) and lists classes that nothing else mentions as dead-code candidates.
3. **Computes targets:** target RPS, instances, DB connections and rows at the horizon. Figures that depend on a guessed per-instance RPS are marked unverified; measured values from `infrastructure.json` replace the guesses and show the gap between today's instances and the target. If the file disagrees with the repo (for example it claims a cache the code does not use), the skill asks you which is correct. Capacity flags (queue, cache, read replica, autoscaling) are advisory: a candidate must be confirmed in the code before it becomes a finding.
4. **Scans for candidates:** anti-patterns such as unbounded queries, N+1 loops, blocking calls, in-memory state, unpooled connections, missing timeouts and retries, per-request logging, open-in-view, eager fetch, EF Core lazy loading, client-supplied names in file paths, and deprecated or `:latest` images. Test code, build output and minified bundles are skipped, and hits in start-up or command-line code are marked `likely_noise`. Every hit is a candidate that the reviewer confirms by reading the code.
5. **Scores and reports:** each finding gets impact, effort, urgency and confidence, is sorted into fix now, plan next or watch, and rendered as Markdown and HTML with a load-test plan and coverage notes.

It prefers caching, indexes, pooling, queues and scaling out before microservices or sharding, and it filters advice by team size and budget. It never edits the repo under review: outputs go to a `scalability-review/` folder inside it.

## Example output

See [examples/sample-review/](examples/sample-review/): a full report ([Markdown](examples/sample-review/scalability-report.md) and HTML) from a real run on a small Spring Boot and React app, with the inputs, capacity numbers, scored findings and coverage notes. Start there to see what you get. For a new app with no hosting, see [examples/sample-greenfield/](examples/sample-greenfield/), which includes the staged hosting plan comparing Azure, AWS and self-hosted.

## Infrastructure inputs

Recommendations improve when the skill knows what is actually deployed. Give it a file, answer its questions, or both (it asks only for what the file leaves out):

```json
{
  "compute":  {"service": "app_service", "sku": "P1v3", "instances": 2, "autoscale": {"enabled": true, "min": 2, "max": 6}},
  "database": {"engine": "postgres", "max_connections": 400, "read_replicas": 0, "pooler": "none"},
  "cache": {"present": false}, "queue": {"present": true, "service": "service_bus"}, "cdn": {"present": false},
  "measured": {"rps_per_instance": 150, "p95_latency_s": 0.25, "monthly_cost_usd": 450}
}
```

- A missing key means "not asked yet"; `null` means "unknown" and is not asked again.
- Measured values replace guesses, so capacity figures stop being marked unverified, and the report shows today's instances against the target.
- Components that already exist are not recommended again.
- If the file and the repo disagree, the skill asks you which is correct. It does not decide for you.

Full field list: [references/infrastructure-inputs.md](references/infrastructure-inputs.md). Example: [examples/infrastructure.json](examples/infrastructure.json).

## New app with no hosting yet

If nothing is deployed, the skill switches to a greenfield mode. It asks how much operations work the team can take on, any provider preference, the region and compliance needs, then produces a **staged hosting plan** (launch, growth, target) that compares **Azure, AWS and self-hosted** side by side for every component: app hosting, database, cache, queue, CDN, monitoring. Options too heavy for the team (for example Kubernetes for a team of one) are listed as "avoid" with the reason. It gives cost drivers, never prices, plus a first-deploy checklist. The service catalog is data in [references/hosting-options.json](references/hosting-options.json), so it can be updated without code changes. Details: [references/greenfield-hosting.md](references/greenfield-hosting.md).

## Install

Copy this repository into your Claude skills folder, for example:

```
~/.claude/skills/scalability-review/
```

Then ask Claude something like "review this repo for scalability" or "can this app handle 10x traffic?". The skill's workflow is in [SKILL.md](SKILL.md).

## Layout

| Path | Purpose |
| --- | --- |
| `SKILL.md` | The workflow Claude follows |
| `references/` | Checklists (principles, app, data, infra, resilience, observability), stack notes (Node, Python, .NET/Java, frontend), cloud notes (Azure, AWS, self-hosted) and the scoring rubric |
| `scripts/` | `inventory.py`, `capacity.py`, `scan_signals.py`, `render_report.py`, `infra_inputs.py`, `infra_compare.py`, `plan_infra.py`, `iac_facts.py`, `unreferenced.py` (Python 3, standard library only) |
| `assets/` | Finding schema and HTML report template |
| `examples/` | Sample `params.json`, `infrastructure.json` and `findings.json`, plus a full [sample review](examples/sample-review/) |
| `tests/` | `run_tests.py`, small fixture repos, and [dummy projects](tests/dummies/README.md) for every technology (a problems project and a well-built twin each) |

## Run the scripts by hand

```
python scripts/inventory.py <repo> > inventory.json
python scripts/infra_inputs.py infrastructure.json azure   # lists unanswered infrastructure questions
python scripts/capacity.py params.json [infrastructure.json] > capacity.json
python scripts/infra_compare.py inventory.json infrastructure.json   # file vs repo mismatches
python scripts/plan_infra.py params.json [infrastructure.json] > infra-plan.json   # hosting plan for a new app
python scripts/scan_signals.py <repo> > signals.json
python scripts/iac_facts.py <repo> > iac.json   # Bicep and Terraform facts and hints (inventory.py includes them too)
python scripts/unreferenced.py <repo> > unreferenced.json   # dead-code candidates (inventory.py includes them too)
python scripts/render_report.py <review-folder>   # needs findings.json
```

## Tests

```
python tests/run_tests.py
```

Planted-problem fixtures must be found, well-configured fixtures must produce no hits, and the capacity math, infrastructure inputs, ranking and report rendering are checked. The committed sample review must match what the renderer produces.

## Limits

- The scanner is pattern-based. It cannot see absences (no queue, one instance) except through the inventory hints, and it cannot measure anything.
- Bicep and Terraform are read as text: modules, loops and parameters are not followed, so a value that comes from a parameter is "unknown" and the reviewer finds which profile is deployed. Dead-code detection goes by class name and can miss reflection or injection by interface.
- Some noise remains by design: for example in-memory `.filter` or `.find` calls inside loops in frontend code are reported as N+1 candidates. The reviewer dismisses them.
- Capacity numbers and thresholds are rules of thumb. Load-test before relying on them.
- Support dates for runtimes and frameworks are looked up at review time, not hard-coded.

## Development

Work happens on a branch and goes through a pull request. GitHub CI is off for now; the same checks run locally with `python ci/local_ci.py check`, and `ci/local_ci.py pr` and `merge` gate opening and merging a PR on them. See [ci/README.md](ci/README.md).

## License

[MIT](LICENSE)
