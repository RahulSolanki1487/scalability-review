# Sample review output

What the skill produces. This is a real run on a small Spring Boot + React demo app (a CRUD service with one table), using **hypothetical** traffic numbers:

| Input | Value |
| --- | --- |
| Peak load | 100 RPS (about 1,000 concurrent users) |
| Growth | 10x over 12 months |
| Data | 1M rows, +500k per month |
| Cloud, team, budget | Azure PaaS, team of 1, $1,000 per month |
| Headroom | not given, so the 50% default for spiky traffic was used |

Start with **[scalability-report.md](scalability-report.md)** (or open [scalability-report.html](scalability-report.html) in a browser, which adds a request-path diagram with bottleneck severity).

| File | What it is |
| --- | --- |
| `params.json` | The inputs gathered in step 1 |
| `capacity.json` | Target RPS, instances, DB connections, rows at horizon, and advisory flags |
| `findings.json` | The scored findings (the input to the report) |
| `notes.md` | Coverage notes: what was read, what was skipped, defaults and assumptions |
| `scalability-report.md` / `.html` | The rendered report |

`inventory.json` and `signals.json` are also written during a real run but are left out here because they contain local paths and long hit lists. Capacity figures are rules of thumb and the per-instance RPS was never measured, so they are marked unverified in the report.

To regenerate the report from `findings.json`: `python scripts/render_report.py examples/sample-review/`.
