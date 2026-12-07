# scalability-review

A Claude skill that reviews a code repository for scalability. You give it your traffic and growth targets; it reads the repo and returns a ranked list of fixes, each with file and line evidence, why it matters at your load, a recommendation and a way to verify it.

Status: early draft (see [CHANGELOG.md](CHANGELOG.md)). Validated on a Spring Boot and React repo, with fixtures for Node and Java.

## What it does

1. **Asks for the numbers first:** peak RPS or users, growth multiplier and horizon, data size and growth, cloud, team size, budget, traffic shape, headroom. It does not scan before it has them.
2. **Discovers the repo:** stacks, datastores, queues, caches, deploy files, busiest routes, and runtime and image versions to check for support status.
3. **Computes targets:** target RPS, instances, DB connections and rows at the horizon. Figures that depend on a guessed per-instance RPS are marked unverified. Capacity flags (queue, cache, read replica, autoscaling) are advisory: a candidate must be confirmed in the code before it becomes a finding.
4. **Scans for candidates:** anti-patterns such as unbounded queries, N+1 loops, blocking calls, in-memory state, unpooled connections, per-request logging, open-in-view, eager fetch, and deprecated or `:latest` images. Test code is skipped. Every hit is a candidate that the reviewer confirms by reading the code.
5. **Scores and reports:** each finding gets impact, effort, urgency and confidence, is sorted into fix now, plan next or watch, and rendered as Markdown and HTML with a load-test plan and coverage notes.

It prefers caching, indexes, pooling, queues and scaling out before microservices or sharding, and it filters advice by team size and budget. It never edits the repo under review: outputs go to a `scalability-review/` folder inside it.

## Example output

See [examples/sample-review/](examples/sample-review/): a full report ([Markdown](examples/sample-review/scalability-report.md) and HTML) from a real run on a small Spring Boot and React app, with the inputs, capacity numbers, scored findings and coverage notes. Start there to see what you get.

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
| `scripts/` | `inventory.py`, `capacity.py`, `scan_signals.py`, `render_report.py` (Python 3, standard library only) |
| `assets/` | Finding schema and HTML report template |
| `examples/` | Sample `params.json` and `findings.json` |
| `tests/` | `run_tests.py` and fixture repos |

## Run the scripts by hand

```
python scripts/inventory.py <repo> > inventory.json
python scripts/capacity.py params.json > capacity.json
python scripts/scan_signals.py <repo> > signals.json
python scripts/render_report.py <review-folder>   # needs findings.json
```

## Tests

```
python tests/run_tests.py
```

Planted-problem fixtures must be found, well-configured fixtures must produce no hits, and the capacity math, ranking and report rendering are checked.

## Limits

- The scanner is pattern-based. It cannot see absences (no queue, one instance) except through the inventory hints, and it cannot measure anything.
- Capacity numbers and thresholds are rules of thumb. Load-test before relying on them.
- Support dates for runtimes and frameworks are looked up at review time, not hard-coded.
