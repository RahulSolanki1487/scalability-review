# Changelog

## 0.5.1
- Found by running the skill on a real .NET, Angular and Bicep repo (FoodDelivery). scan_signals.py: build and publish output (`.demo-build`, `publish`, minified bundles with very long lines, generated service workers and the Capacitor copy of the web build) is skipped; `APP-BLOCK` no longer matches a property named `Result`, only `.Result` on a task; `RES-RETRY` is not reported when `EnableRetryOnFailure` is set in the options a few lines below, or in a design-time factory.
- unreferenced.py: static extension classes, classes found by tooling through a base type (design-time factory, migration snapshot, Android activity) and `*.Tests` projects are no longer candidates; a class used only by a test project is marked `only_in_tests`.
- inventory.py: the built-in ASP.NET Core rate limiter counts as rate limiting.
- iac_facts.py: a value that comes from a parameter (for example `zoneRedundant: zoneRedundant`) is unknown, not reported as missing; resources are named in hints; `.bicepparam` values are recorded in `parameters`, so the reviewer sees which profile production deploys.
- Still manual: Angular `.filter` / `.find` calls inside loops are reported as `DATA-N1`; following Bicep variables and modules to the sizes of the deployed profile.

## 0.5.0
- New `scripts/iac_facts.py`: reads Bicep and Terraform (App Service plan, EC2, ECS, auto scaling, databases, storage, alarms) into facts and hints: `IAC-SINGLE`, `IAC-AUTOSCALE`, `IAC-HEALTH`, `IAC-DBTIER`, `IAC-DBHA`, `IAC-BACKUP`, `IAC-PUBLIC`, `IAC-MONITOR`. Parsers and hint rules are registries, so a new file type or rule is an addition. Values that come from parameters are unknown, never guessed. inventory.json now has an `iac` block.
- infra_compare.py compares the file's compute SKU, instance count and autoscaling with the templates and asks the user which is right.
- New `scripts/unreferenced.py`: classes named nowhere else in the repo (dead-code candidates; Spring and Angular annotated classes, entry points, framework-discovered files and load-test scripts are exempt). inventory.json has `unreferenced_types`.
- scan_signals.py: `APP-PATH` finds client-supplied names used in file paths in C#, JavaScript, Python and Java (security note, not scored).
- Dummies: the Bicep and Terraform GAP markers became `PLANTED:IAC-*` true positives, `RateService` is `PLANTED:CODE-UNUSED`, the upload is `PLANTED:APP-PATH`; the tests check inventory hints the same way as scanner hits.

## 0.4.2
- Found by running the skill on `node-problems`, `python-problems` and `azure-bicep-problems`. scan_signals.py: Python, C# and Java import lines are no longer treated as uses (an `import lru_cache` line was reported as in-memory state); new patterns for `axios` calls without a timeout (`RES-TIMEOUT`) and `requests` inside an async Python route (`APP-BLOCK`); hits in start-up or command-line code (`scripts/`, `seed*`, `boot*`, `migrate*`) carry `likely_noise` for `APP-BLOCK` and `OBS-LOGS`.
- inventory.py: Bicep and Terraform files are detected as stacks; `lifecycle_to_check` includes the Node `engines` range, Python version (`.python-version`, `requires-python`) and a pinned Django version.
- SKILL.md: how to treat `likely_noise` hits, and to apply code-derived per-instance limits (`capacity.py` does not read code).
- Dummies: the Node timeout is now a true positive and the Python request carries both markers; Bicep and Terraform expect their stack. Still manual: reading Bicep and Terraform resources (`infra_compare`), dead code and path traversal.

## 0.4.0
- Dummy projects in `tests/dummies/` for Node, Python, .NET, React, Angular, Vue, Azure Bicep, AWS Terraform and self-hosted (Compose and Kubernetes): a problems project and a well-built twin each (18 projects). Planted problems carry `PLANTED:` markers: true positives (the scanner must report them), false positives (known noise, for example `new SqlConnection` in .NET and `ToList()` on a small list) and gaps (no detector yet, 26 documented). `tests/dummies_check.py` asserts the scanner, inventory and every pattern against the markers and prints the known-gap backlog.
- inventory.py: Kubernetes signals ignore commented lines. The dummies exposed it: the word HorizontalPodAutoscaler in a YAML comment was reported as autoscaling present.

## 0.3.4
- Local CI (`ci/local_ci.py`): checks for tests, Python syntax, JSON validity, SKILL.md frontmatter, relative Markdown links, a changelog entry for skill changes, and repository hygiene. `pr` and `merge` subcommands gate opening and merging a pull request on those checks (refuse on main, with uncommitted changes, or on a commit that is not the PR head; merge asks first). Optional `.githooks/pre-push`.
- GitHub workflow `.github/workflows/ci.yml` added but manual-only (off); it calls the same script. `ci/README.md` explains how to turn it on and when to make it a required check.
- Tests use a fake shell for the pr and merge flows.

## 0.3.3
- Hosting catalog checked against provider documentation (2026-12-07): Azure Cache for Redis is retiring, so Azure Managed Redis is recommended; Front Door and CDN classic tiers are retiring, so Front Door Standard or Premium; AWS App Runner is closed to new customers, so Amazon ECS Express Mode was added as a low-operations option; X-Ray SDKs are in maintenance mode, so OpenTelemetry for AWS tracing; Azure Load Testing is now part of Azure App Testing (JMeter or Locust, not k6); ElastiCache offers Valkey.
- Catalog `excluded` list records retired, retiring or closed services and the date checked. plan_infra.py passes it into infra-plan.json and the report prints "Left out on purpose". The catalog notes which services were and were not individually re-verified.
- cloud-azure.md, cloud-aws.md and the sample reviews updated; tests guard against recommending the excluded services.

## 0.3.2
- MIT license added.

## 0.3.1
- examples/sample-greenfield/: an illustrative greenfield review (hypothetical new orders API, team of one, $300 per month, GDPR) with the hosting plan, its inputs and a README. The drift test now covers both samples and the plan.

## 0.3.0
- Greenfield mode for apps with no hosting: `compute.service: none` skips the "what runs today" questions and asks constraints instead (operations capacity, vendor preference, region, compliance). New `scripts/plan_infra.py` builds a staged plan (launch, growth, target) from the same capacity numbers, with at least 2 instances, and compares Azure, AWS and self-hosted for every component by default. Options above the team's operations capacity or not supporting the database engine are listed as "avoid" with the reason. No prices: cost drivers only.
- `references/hosting-options.json`: the service catalog as data (providers, components, options with ops burden and cost drivers, first-deploy checklist). `references/greenfield-hosting.md` documents the flow and judgment.
- render_report.py adds a "Hosting plan" section (Markdown and HTML) when `infra-plan.json` exists. capacity.py now exposes `build()` so the planner reuses it.
- Tests: catalog completeness and no prices, stages, ops filtering, engine filtering, vendor preference, greenfield questions, report sections.

## 0.2.0
- Infrastructure inputs: the skill collects what is deployed (compute, database, cache, queue, CDN, measured numbers) from an `infrastructure.json` file, from questions, or both (file first, ask only the gaps, one message). `absent` means not asked, `null` means unknown. New `scripts/infra_inputs.py` (load, validate, list unanswered questions with cloud-specific options), `scripts/infra_compare.py` (file vs repo mismatches; the reviewer asks the user which is correct every time), `references/infrastructure-inputs.md` and `examples/infrastructure.json`.
- capacity.py takes an optional infrastructure file: measured RPS per instance, p95 and database connection limit replace guesses (conflicts with params.json are noted, the file wins); `current` gives instances today and the gap to the target; existing cache, queue, replicas and autoscaling retire those advisory flags; current cost is compared with the budget. Report shows "Today" instances and gap.
- SKILL.md steps 1, 2 and 3 wired to the above. 20 new checks.

## 0.1.6
- examples/sample-review/: a real report from the Spring Boot and React review (params, capacity, findings, notes, Markdown and HTML), with its own README. A test re-renders it and fails if render_report.py output drifts from the committed sample.
- README links to the sample.

## 0.1.5
- references/cloud-azure.md: "Team of 1-2 or a small budget" defaults (App Service or Container Apps, managed PostgreSQL, HTTP caching before Redis, queue only when work is confirmed, no AKS/Cosmos/multi-region until measured, never quote a price from memory).
- scan_signals.py: reads Dockerfile* and docker-compose*.yml; flags deprecated base images (openjdk, adoptopenjdk, centos) and `:latest` tags as INFRA-IMAGE. Deliberately no hard-coded end-of-life version list, which goes stale.
- inventory.py: `lifecycle_to_check` lists the Java version, Spring Boot parent version and Dockerfile base images; SKILL.md step 2 tells the reviewer to verify them against vendor support dates or report "not checked".
- Fixtures: Dockerfile and compose files in java-api (flagged) and java-api-ok (clean); pom.xml versions added.

## 0.1.4
- SKILL.md: step 1 asks which table the row count refers to (`data_rows_table`), says only traffic_shape and workload may be defaulted silently, and requires every default or assumption to be written to notes.md; the output folder section tells the reviewer to warn the user about the untracked `scalability-review/` folder and suggest `.gitignore` or `.git/info/exclude`; step 5 states the id-prefix to layer mapping.
- render_report.py: rejects a finding whose id prefix (APP, DATA, INFRA, RES, OBS, FE) does not match its layer. finding-schema.json documents the mapping.
- Tests: mismatch rejection and three SKILL.md wording checks.

## 0.1.3
- capacity.py: flags are now advisory objects `{status, reason}` with status `not_needed`, `candidate` or `recommended`, instead of booleans. `needs_queue` is a candidate until `has_deferrable_work` is set (it used to default to true and fired on RPS alone); `needs_read_replica` and `needs_cache` stay candidates and the reason says to try paging, indexes and caching first (and notes a small team). Found when a CRUD demo with no background work was told it needed a queue and a read replica.
- capacity.py: default headroom for spiky traffic is 50% (was 100%, which silently doubled the target); steady stays 30%. A default is announced in `notes`, recorded as `inputs.headroom_source`, and marked "(default, confirm with the user)" in the report.
- render_report.py: Targets section lists flags that are not `not_needed`.
- SKILL.md step 1 asks for headroom and has_deferrable_work; step 3 says flags are advisory. scoring.md documents the statuses and headroom defaults.
- Tests: headroom default and override, queue candidate/recommended/not_needed, replica reason, small-workload flags, report output (10 new checks).

## 0.1.2
- scan_signals.py: Java/Spring source patterns (log message concatenation, `log.error(e.getMessage())`, bare `@Transactional`, `FetchType.EAGER`, `@Scheduled`) and config-file patterns (`ddl-auto: update/create`, `open-in-view: true`, root log level DEBUG/TRACE, `show-sql`) in application*.yml/.properties and logback*.xml. Commented lines (`#`, `<!--`) are ignored. Found by reading a Spring Boot repo where the scanner saw only the unbounded `findAll()`.
- inventory.py: `spring` block and absence hints for no Hikari settings, `open-in-view` unset (defaults to true) and actuator without `management.*`.
- references/stack-dotnet-java.md: the same four checks as guidance.
- Fixtures: tests/fixtures/java-api (planted problems, test config skipped) and tests/fixtures/java-api-ok (well-configured Spring code, expects zero hits and no hints).

## 0.1.1
- render_report.py: findings now rank by bucket first (fix now, plan next, watch), then impact/effort, urgency, confidence. Before, a low-confidence quick tweak could outrank an impact-5, urgency-now finding and appear in the top five. Fixture: tests/fixtures/ranking.
- scan_signals.py: skips test code (dirs test, tests, __tests__, spec, specs, e2e, __mocks__; files like *Test.java, *IT.java, test_*.py, *.test.ts, *.spec.ts) and reports `skipped_test_files` so the coverage notes can say so. Found by reviewing a Spring Boot repo where 4 of 5 hits were test code. Fixtures: tests/fixtures/java-api, tests/fixtures/node-api/src/__tests__.

## 0.1.0 (first draft)
- SKILL.md workflow: intake, discovery, capacity, checks, scoring, report.
- References: principles, app/data/infra/resilience/observability checks, 4 stack files, 3 cloud files, scoring rubric v0.1.
- Scripts: inventory.py, scan_signals.py, capacity.py, render_report.py (stdlib only).
- Assets: finding-schema.json, report-template.html.
- Tests: tests/run_tests.py with a Node fixture repo.

## Next
- Fixtures for Python, .NET/Java and frontend stacks, plus a well-built repo with no planted problems.
- More scanner patterns (EF lazy loading, Django missing select_related).
- Patch generation helpers for quick wins.
