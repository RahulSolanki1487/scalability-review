# Sample greenfield review

What the skill produces for a **new app with no hosting yet**. The app is hypothetical (an orders API with a small web frontend), so file paths and line numbers are illustrative. Compare with [../sample-review/](../sample-review/), a real run on an existing repo.

| Input | Value |
| --- | --- |
| Expected load | 20 RPS at launch (about 200 concurrent users), spiky |
| Growth | 20x over 12 months |
| Data | none yet, +100,000 rows per month |
| Team, budget | team of 1, $300 per month |
| Constraints | Western Europe, GDPR, low operations capacity, no provider preference |

Start with **[scalability-report.md](scalability-report.md)** (or the [HTML version](scalability-report.html)) and read the **Hosting plan** section: three stages (launch, growth, target), Azure, AWS and self-hosted compared side by side for every component, the options to avoid at this team's operations capacity, and a first-deploy checklist. The findings above it are what must change in the code before the first deploy.

| File | What it is |
| --- | --- |
| `params.json`, `infrastructure.json` | Inputs; `compute.service: none` switches on greenfield mode |
| `capacity.json` | Targets and advisory flags |
| `infra-plan.json` | The hosting plan (written by `scripts/plan_infra.py`) |
| `findings.json`, `notes.md` | Scored findings and the assumptions |
| `scalability-report.md` / `.html` | The rendered report |

The plan gives cost drivers, not prices, and the service catalog was not checked against the providers' sites for this sample. Regenerate the report with `python scripts/render_report.py examples/sample-greenfield/`.
