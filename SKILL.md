---
name: scalability-review
description: Review a code repository for scalability against given traffic and growth targets and return a ranked list of fixes. Use when the user asks to make an app scalable, prepare for more users or traffic, find bottlenecks, plan for growth, review architecture for scale, or estimate capacity for a repo. Covers Node/TypeScript, Python, .NET, Java backends and Angular, React, Vue frontends on Azure, AWS or self-hosted.
---

# Scalability review

Audit a repo against stated load and growth numbers. Scripts do detection and math; you do the judgment (confirming findings, ranking them for this load).

Work in a `scalability-review/` output folder inside the repo being reviewed (or the workspace if you cannot write there). Never modify the user's source files. Patches are suggestions only. The folder shows up as untracked in the repo's git status: tell the user, and suggest they add `scalability-review/` to `.gitignore` or `.git/info/exclude` (do not edit those yourself). The scripts already skip this folder when scanning.

## 1. Get the parameters (do not scan before this)

If any input is missing, ask for all missing ones in one message, offer defaults, then save `scalability-review/params.json` (see `examples/params.json`).

| Input | Default if unknown |
| --- | --- |
| peak_rps or peak_concurrent_users | ask; estimate RPS = users / think_time_s (default 10 s) and say it is an estimate |
| growth_multiplier, horizon_months | ask |
| data_rows_now, data_growth_per_month | ask; if unknown, say data checks are lower confidence |
| data_rows_table | ask which table or entity the hot routes read and that the row count refers to it. If the user cannot say, assume it is the main entity, write the assumption in the report notes and lower confidence on data findings |
| cloud | azure, aws or selfhosted (ask) |
| team_size, monthly_budget_usd | ask; they filter recommendations |
| headroom | ask; default 0.5 for spiky traffic, 0.3 for steady. It multiplies the target (RPS x growth x (1 + headroom)) |
| has_deferrable_work | unknown until you read the code; set true or false in params.json after step 2 or 4, then re-run capacity.py |
| traffic_shape | spiky (use the default without asking; state it in the report notes) |
| workload | read_heavy (same: use the default, state it in the report notes) |

Ask about everything else above; only these two may be defaulted silently. Record every default or assumption you used in `scalability-review/notes.md` so the report shows it.

### Infrastructure inputs

Better recommendations need to know what is deployed. Read `references/infrastructure-inputs.md`. If the user gives an infrastructure file (or `scalability-review/infrastructure.json` exists), use it; run `python scripts/infra_inputs.py scalability-review/infrastructure.json <cloud>` and ask only the questions in its `missing` list, in the same single message as the other step-1 questions. Save the answers to `scalability-review/infrastructure.json` (see `examples/infrastructure.json`). "Unknown" is a valid answer (save `null`). Never edit a file the user supplied: copy it first.

### Greenfield mode (the app has no hosting yet)

If the user has no hosting (they say so, or `compute.service` is `none` in `infrastructure.json`), read `references/greenfield-hosting.md`. Ask the greenfield questions that `infra_inputs.py` lists (operations capacity, provider preference, region, compliance) in the same single message, then compare Azure, AWS and self-hosted by default, whatever `cloud` says. `cloud` becomes a preference, not a filter. Skip the "what runs today" questions.

## 2. Discover the repo

Run `python scripts/inventory.py <repo> > scalability-review/inventory.json`. If you cannot run scripts, build the same inventory by hand: list the root, read manifests, search for the file names the script looks for.

`inventory.json` has `lifecycle_to_check` (runtime, framework and base image versions). Check each against the vendor's support dates, with a web search if you have one; never from memory. If you cannot check, list them in the report notes as "support status not checked". The scanner flags only structural problems (deprecated image names, `:latest` tags).

`inventory.json` also has `iac` (when the repo has Bicep or Terraform: facts and `hints` such as a single instance, no autoscale, a small database tier, public storage, no alarms; text heuristics, so read the template before reporting; `parameters` shows what each `.bicepparam` file selects, for example the size profile production deploys, and a value that comes from a parameter is unknown, so find the profile that is actually deployed before judging sizes) and `unreferenced_types` (classes named nowhere else in the repo: dead-code candidates; `only_in_tests` means a test project is the only user; check for DI by interface or reflection, then say so, and do not spend findings on code that nothing runs). Then read the entry points (routes, jobs, consumers) and the 3-4 busiest modules (most routes, most queries). Record what you read and what you skipped; the report must state coverage.

If you have infrastructure inputs, run `python scripts/infra_compare.py scalability-review/inventory.json scalability-review/infrastructure.json`. For every mismatch it lists, ask the user which is correct (every time; do not choose for them) and write the answer in `notes.md`. Check by hand what it says it cannot compare.

Load only the references that match: `references/stack-*.md` for detected stacks, `references/cloud-*.md` for the cloud.

## 3. Compute targets

Run `python scripts/capacity.py scalability-review/params.json [scalability-review/infrastructure.json] > scalability-review/capacity.json` (include the infrastructure file when you have one: measured values replace guesses and `current` shows the gap to the target). In greenfield mode also run `python scripts/plan_infra.py scalability-review/params.json [scalability-review/infrastructure.json] > scalability-review/infra-plan.json`: a staged hosting plan (launch, growth, target) with the options on Azure, AWS and self-hosted side by side, the ones to avoid at the team's operations capacity, and a first-deploy checklist. `render_report.py` adds it to the report. Use these numbers when judging every finding. `flags` are advisory: a `candidate` needs confirmation in the code or against team size and budget before it becomes a finding. Any figure that depends on the guessed per-instance RPS is "unverified, measure with a load test". If the code itself caps throughput (for example `time.sleep(0.2)` or a blocking call inside an async route limits a worker to about 5 requests a second), say so in the finding and state the lower per-instance figure as an assumption; `capacity.py` does not read code.

## 4. Check the code

Run `python scripts/scan_signals.py <repo> > scalability-review/signals.json` for candidate hits. It also reads `application*.yml/.properties` and `logback*.xml`, and `inventory.json` has a `spring` block plus absence hints for missing pool, open-in-view and management settings. Test code is skipped (the output has `skipped_test_files`; mention it in the coverage notes). A hit is only a candidate. A hit with `likely_noise` is in start-up or command-line code (`scripts/`, `seed*`, `boot*`, `migrate*`): confirm it is off the request path, then dismiss it and say so in the notes. Read the code, keep it only if the code confirms it and the targets make it matter (an N+1 on an admin page used 20 times a day is noise; the same pattern on a route that must serve 400 RPS is critical).

Work through, in order: `references/principles.md`, `app-layer.md`, `data-layer.md`, `infra.md`, `resilience.md`, `observability.md`. Check what the scanner cannot see too (missing autoscaling, no queue, single instance).

## 5. Score

Write each finding to `scalability-review/findings.json` as a list following `assets/finding-schema.json`. The id prefix must match the layer (APP=app, DATA=data, INFRA=infra, RES=resilience, OBS=observability, FE=frontend), numbered per prefix; `render_report.py` rejects a mismatch. Score using `references/scoring.md`. Every finding needs file and line evidence, why it matters at the stated load, a recommendation and a way to verify.

## 6. Report

Run `python scripts/render_report.py scalability-review/` to produce `scalability-report.md` and `scalability-report.html`. Put suggested diffs for quick wins in `scalability-review/patches/<finding-id>.diff` (never apply them). Give the user the top five findings in your reply and point to the files.

## Rules

- No evidence, no finding. Cite file and line range.
- Separate what you saw in code from what needs measuring. Never invent traffic, latency, cost or capacity figures.
- Prefer caching, indexes, pooling, queues and scaling out the existing app before microservices, sharding or a distributed database.
- Respect team size and budget. Name a cheaper option when one exists.
- Schema changes on large tables get a written plan with a rollback step, not a diff.
- Greenfield plans give no prices. Name cost drivers and tell the user to check current provider pricing against the budget. Confirm each recommended service is currently offered (a web search if you have one) before you present it; if you cannot, say "availability not checked".
- End with a load-test plan that verifies the top fixes (target RPS, p95 goal, endpoints).
- If the repo is well built, say so and report few findings. Do not pad.
