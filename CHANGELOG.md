# Changelog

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
