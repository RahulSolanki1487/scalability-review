# Changelog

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
- More scanner patterns (EF lazy loading, Django missing select_related, Spring EAGER fetch).
- Patch generation helpers for quick wins.
