# CI

GitHub CI is **off**. The workflow in [.github/workflows/ci.yml](../.github/workflows/ci.yml) only runs when started by hand (Actions > CI > Run workflow), so nothing runs on GitHub while the project is in development. All checks run locally instead, from one script that the workflow would also call.

## Local checks

```
python ci/local_ci.py check                 # everything
python ci/local_ci.py check --skip tests    # the quick ones
python ci/local_ci.py check --only json skill
```

| Check | Fails when |
| --- | --- |
| tests | `tests/run_tests.py` has a failure |
| compile | a Python file in `scripts/`, `tests/` or `ci/` has a syntax error |
| json | any `.json` file does not parse |
| skill | `SKILL.md` frontmatter is missing, the name is not `scalability-review`, or the description is over 1,024 characters |
| links | a relative link in any Markdown file points at a missing file |
| changelog | files in `scripts/`, `references/`, `assets/` or `SKILL.md` changed against `origin/main` without a `CHANGELOG.md` entry |
| hygiene | build artefacts (`__pycache__`, `.pyc`) are tracked, or conflict markers are committed |

A check that crashes counts as a failure.

## Opening a PR and merging

```
python ci/local_ci.py pr [--title "..."]     # from your feature branch, after committing
python ci/local_ci.py merge 12               # after: gh pr checkout 12
```

`pr` refuses on `main` or with uncommitted changes, runs every check, and only then pushes the branch and opens the PR, with the check results in its description. `merge` refuses unless the PR is open and your checked-out commit is the PR's head, re-runs every check, asks `[y/N]`, then merges with a merge commit and updates local `main`. Pass `--yes` to skip the question. Both need `git` and `gh`. Branch protection on `main` still requires a PR.

## Optional pre-push hook

`git config core.hooksPath .githooks` runs the quick checks before every push (one-time, per clone).

## Turning GitHub CI on

Edit the `on:` block in `ci.yml` as its comment says (pull requests and pushes to `main`). It runs the same `local_ci.py check` on Ubuntu and Windows with Python 3.10 and 3.12. To make it gate merges, require the `checks` job in the branch protection rule for `main`. Do not require it while the workflow is manual-only: it would never report and every PR would be blocked.
