# Dummy projects

Small, readable projects for testing the skill on every technology it covers. Each technology has a **problems** project with planted issues and an **ok** twin that must produce no scanner hits and no inventory hints.

| Technology | Problems project | Well-built twin |
| --- | --- | --- |
| Node (Express) | `node-problems` | `node-ok` |
| Python (FastAPI, Django) | `python-problems` | `python-ok` |
| .NET (ASP.NET Core, EF Core) | `dotnet-problems` | `dotnet-ok` |
| React | `react-problems` | `react-ok` |
| Angular | `angular-problems` | `angular-ok` |
| Vue | `vue-problems` | `vue-ok` |
| Azure (Bicep) | `azure-bicep-problems` | `azure-bicep-ok` |
| AWS (Terraform) | `aws-terraform-problems` | `aws-terraform-ok` |
| Self-hosted (Compose, Kubernetes) | `selfhosted-problems` | `selfhosted-ok` |

Java and Spring Boot have their own fixtures in `tests/fixtures/java-api` and `java-api-ok`.

## PLANTED markers

Every deliberate problem sits under a comment that contains a marker (any comment syntax). The marker applies to the code below it.

| Marker | Meaning | What the tests assert |
| --- | --- | --- |
| `PLANTED:<ID>` | A real problem the scanner must report. `<ID>` is a `scan_signals.py` id such as `DATA-N1`. | The scanner reports that id in that file, and nothing else it reports is unmarked. |
| `PLANTED:FALSEPOS:<ID>` | Code that is fine but that the scanner flags. Documents known noise the reviewer must dismiss. | The scanner reports it (so a change that silences it is noticed). |
| `PLANTED:IAC-<NAME>` or `PLANTED:CODE-UNUSED` | A problem that `inventory.py` reports (a Bicep or Terraform hint, or a class nothing uses) rather than the scanner. | `inventory.json` reports that id for that file, and nothing unmarked. |
| `PLANTED:GAP` | A real problem no detector can see today. The reviewer must find it by reading the code. | Counted only; listed by the backlog command. |

## What the tests check (`tests/dummies_check.py`, run by `tests/run_tests.py`)

- Each problems project: scanner hits equal the markers (no misses, no unmarked hits), the inventory finds its stack, absence hints, deploy files and Kubernetes signals as listed in its `expected.json`, and it plants at least three scenarios.
- Each ok twin: no markers, zero scanner hits, and (for backends) no inventory hints.
- Together, the true positives exercise every scanner pattern the dummies cover.

## Known-gap backlog

```
python tests/dummies_check.py
```

prints planted counts per project and every `PLANTED:GAP`: the problems the skill relies on a reviewer to find by hand (for example Django lazy-loading N+1, eager Angular routes). When a detector is built for one, change its marker to `PLANTED:<ID>` and the test then requires the scanner to find it.

## Adding a scenario

Plant it once, in the smallest code that shows it, with a marker comment above. Run `python tests/run_tests.py`: it tells you whether the scanner agrees with your marker. Keep ok twins free of anything the scanner flags.
