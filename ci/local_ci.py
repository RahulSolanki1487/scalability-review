#!/usr/bin/env python3
"""Local CI for this repository.

Runs the same checks the GitHub workflow (.github/workflows/ci.yml, manual-only for now) would run,
and gates opening a pull request and merging one on those checks passing.

Usage:
  python ci/local_ci.py check [--only NAME ...] [--skip NAME ...] [--base REF]
  python ci/local_ci.py pr [--title TEXT] [--body-extra TEXT]
  python ci/local_ci.py merge NUMBER [--yes]

check  runs every check and exits non-zero if any fails.
pr     refuses on main or with uncommitted changes, runs the checks, pushes the branch and opens the PR.
merge  needs the PR's head commit checked out (gh pr checkout NUMBER), re-runs the checks, asks, then merges.
Stdlib only. Needs git, and gh for pr and merge.
"""
import argparse
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP_DIRS = {".git", "node_modules", "__pycache__", "scalability-review"}
SKILL_CHANGE_PREFIXES = ("scripts/", "references/", "assets/", "SKILL.md")
CODE_DIRS = ("scripts", "tests", "ci")
MAIN_BRANCHES = ("main", "master", "HEAD")


@dataclass
class Result:
    name: str
    ok: bool
    detail: str


class Shell:
    """Runs commands. Replaced by a fake in tests."""

    def run(self, args, cwd=None):
        p = subprocess.run(args, cwd=cwd or ROOT, capture_output=True, text=True)
        return p.returncode, p.stdout, p.stderr


@dataclass
class Context:
    root: str
    shell: Shell
    base: str = "origin/main"

    def changed_files(self):
        """Files changed against the merge base with `base`, plus untracked files. None if base is unknown."""
        code, out, _ = self.shell.run(["git", "merge-base", self.base, "HEAD"], self.root)
        if code != 0:
            return None
        base_sha = out.strip()
        _, diff, _ = self.shell.run(["git", "diff", "--name-only", base_sha], self.root)
        _, new, _ = self.shell.run(["git", "ls-files", "--others", "--exclude-standard"], self.root)
        return sorted({f for f in (diff + "\n" + new).splitlines() if f})


def walk(root, suffix):
    for dp, dns, fns in os.walk(root):
        dns[:] = [d for d in dns if d not in SKIP_DIRS]
        for fn in fns:
            if fn.endswith(suffix):
                yield os.path.join(dp, fn)


def rel(root, path):
    return os.path.relpath(path, root).replace(os.sep, "/")


# ---- checks: each takes a Context and returns a Result -------------------------------------

def check_tests(ctx):
    code, out, err = ctx.shell.run([sys.executable, os.path.join("tests", "run_tests.py")], ctx.root)
    passed = sum(1 for ln in out.splitlines() if ln.startswith("PASS "))
    failed = [ln for ln in out.splitlines() if ln.startswith("FAIL ")]
    if code != 0 or failed:
        detail = "; ".join(failed[:5]) or (err.strip().splitlines() or ["tests exited non-zero"])[-1]
        return Result("tests", False, f"{passed} passed, failing: {detail}")
    return Result("tests", True, f"{passed} checks passed")


def check_compile(ctx):
    bad = []
    for d in CODE_DIRS:
        for path in walk(os.path.join(ctx.root, d), ".py"):
            try:
                with open(path, encoding="utf-8") as f:
                    compile(f.read(), path, "exec")
            except (SyntaxError, ValueError) as exc:
                bad.append(f"{rel(ctx.root, path)}: {exc}")
    return Result("compile", not bad, "; ".join(bad) if bad else "all Python files parse")


def check_json(ctx):
    bad, count = [], 0
    for path in walk(ctx.root, ".json"):
        count += 1
        try:
            with open(path, encoding="utf-8") as f:
                json.load(f)
        except (ValueError, OSError) as exc:
            bad.append(f"{rel(ctx.root, path)}: {exc}")
    return Result("json", not bad, "; ".join(bad) if bad else f"{count} JSON files are valid")


def check_skill(ctx):
    try:
        with open(os.path.join(ctx.root, "SKILL.md"), encoding="utf-8") as f:
            text = f.read()
    except OSError:
        return Result("skill", False, "SKILL.md is missing")
    m = re.match(r"---\r?\n(.*?)\r?\n---", text, re.S)
    if not m:
        return Result("skill", False, "SKILL.md has no frontmatter")
    fields = dict(re.findall(r"^(\w+):\s*(.*)$", m.group(1), re.M))
    problems = []
    if fields.get("name") != "scalability-review":
        problems.append("name must be scalability-review")
    desc = fields.get("description", "")
    if not desc:
        problems.append("description is missing")
    elif len(desc) > 1024:
        problems.append(f"description is {len(desc)} characters (limit 1024)")
    return Result("skill", not problems, "; ".join(problems) if problems else f"frontmatter ok (description {len(desc)} characters)")


LINK_RE = re.compile(r"\]\(([^)\s#]+)(?:#[^)]*)?\)")


def check_links(ctx):
    bad = []
    for path in walk(ctx.root, ".md"):
        with open(path, encoding="utf-8") as f:
            text = f.read()
        for target in LINK_RE.findall(text):
            if re.match(r"^[a-z]+:", target):
                continue
            if not os.path.exists(os.path.normpath(os.path.join(os.path.dirname(path), target))):
                bad.append(f"{rel(ctx.root, path)} -> {target}")
    return Result("links", not bad, "broken: " + "; ".join(bad) if bad else "relative Markdown links resolve")


def changelog_rule(changed):
    """Pure rule: a change to the skill itself needs a CHANGELOG.md entry in the same change."""
    skill_changes = [f for f in changed if f.startswith(SKILL_CHANGE_PREFIXES)]
    if skill_changes and "CHANGELOG.md" not in changed:
        return False, f"{len(skill_changes)} skill file(s) changed (e.g. {skill_changes[0]}) but CHANGELOG.md was not"
    return True, "changelog covers the change" if skill_changes else "no skill files changed"


def check_changelog(ctx):
    changed = ctx.changed_files()
    if changed is None:
        return Result("changelog", True, f"skipped: base {ctx.base} not found")
    ok, detail = changelog_rule(changed)
    return Result("changelog", ok, detail)


def check_hygiene(ctx):
    code, out, _ = ctx.shell.run(["git", "ls-files"], ctx.root)
    if code != 0:
        return Result("hygiene", True, "skipped: not a git repository")
    files = out.splitlines()
    problems = [f"tracked build artefact {f}" for f in files if "__pycache__/" in f or f.endswith(".pyc")]
    for f in files:
        if f.endswith((".py", ".md", ".json", ".yml", ".html")):
            try:
                with open(os.path.join(ctx.root, f), encoding="utf-8", errors="ignore") as fh:
                    if any(ln.startswith(("<<<<<<< ", ">>>>>>> ")) for ln in fh):
                        problems.append(f"merge conflict marker in {f}")
            except OSError:
                pass
    return Result("hygiene", not problems, "; ".join(problems) if problems else "no build artefacts or conflict markers tracked")


CHECKS = [("tests", check_tests), ("compile", check_compile), ("json", check_json), ("skill", check_skill),
          ("links", check_links), ("changelog", check_changelog), ("hygiene", check_hygiene)]


def run_checks(ctx, checks, only=(), skip=()):
    results = []
    for name, fn in checks:
        if (only and name not in only) or name in skip:
            continue
        try:
            results.append(fn(ctx))
        except Exception as exc:  # a crashing check is a failing check, never a silent pass
            results.append(Result(name, False, f"check crashed: {exc}"))
    return results


def summary(results):
    lines = [f"{'PASS' if r.ok else 'FAIL'}  {r.name:<10} {r.detail}" for r in results]
    ok = all(r.ok for r in results)
    lines.append(f"\nLocal CI: {'all' if ok else 'NOT all'} {len(results)} checks passed" if ok else
                 f"\nLocal CI: {sum(not r.ok for r in results)} of {len(results)} checks FAILED")
    return "\n".join(lines), ok


# ---- gated flows ----------------------------------------------------------------------------

def current_branch(shell, root):
    return shell.run(["git", "rev-parse", "--abbrev-ref", "HEAD"], root)[1].strip()


def pr_flow(ctx, checks, title=None, body_extra="", out=print):
    shell, root = ctx.shell, ctx.root
    branch = current_branch(shell, root)
    if branch in MAIN_BRANCHES:
        out(f"Refusing: you are on '{branch}'. Create a feature or fix branch first.")
        return 1
    if shell.run(["git", "status", "--porcelain"], root)[1].strip():
        out("Refusing: there are uncommitted changes. Commit them first so the checks run on what will be pushed.")
        return 1
    text, ok = summary(run_checks(ctx, checks))
    out(text)
    if not ok:
        out("Not pushing: fix the failures first.")
        return 1
    code, _, err = shell.run(["git", "push", "-u", "origin", branch], root)
    if code != 0:
        out(f"git push failed: {err.strip()}")
        return 1
    if shell.run(["gh", "pr", "view", branch, "--json", "url"], root)[0] == 0:
        out("A pull request already exists for this branch; the push updated it.")
        return 0
    title = title or shell.run(["git", "log", "-1", "--pretty=%s"], root)[1].strip()
    body = "Local CI passed before this PR was opened:\n\n```\n" + text + "\n```\n" + (("\n" + body_extra) if body_extra else "")
    code, url, err = shell.run(["gh", "pr", "create", "--title", title, "--body", body], root)
    out(url.strip() if code == 0 else f"gh pr create failed: {err.strip()}")
    return 0 if code == 0 else 1


def merge_flow(ctx, checks, number, assume_yes=False, confirm=input, out=print):
    shell, root = ctx.shell, ctx.root
    code, raw, err = shell.run(["gh", "pr", "view", str(number), "--json", "state,headRefOid,title"], root)
    if code != 0:
        out(f"Cannot read PR #{number}: {err.strip()}")
        return 1
    pr = json.loads(raw)
    if pr["state"] != "OPEN":
        out(f"Refusing: PR #{number} is {pr['state']}.")
        return 1
    head = shell.run(["git", "rev-parse", "HEAD"], root)[1].strip()
    if head != pr["headRefOid"]:
        out(f"Refusing: the checked-out commit is not the PR's head. Run: gh pr checkout {number}, then try again.")
        return 1
    if shell.run(["git", "status", "--porcelain"], root)[1].strip():
        out("Refusing: there are uncommitted changes, so the checks would not match the PR.")
        return 1
    text, ok = summary(run_checks(ctx, checks))
    out(text)
    if not ok:
        out("Not merging: fix the failures first.")
        return 1
    if not assume_yes and confirm(f"Merge PR #{number} ({pr['title']}) with a merge commit? [y/N] ").strip().lower() != "y":
        out("Not merged.")
        return 1
    code, _, err = shell.run(["gh", "pr", "merge", str(number), "--merge"], root)
    if code != 0:
        out(f"gh pr merge failed: {err.strip()}")
        return 1
    shell.run(["git", "checkout", "main"], root)
    shell.run(["git", "pull", "origin", "main"], root)
    out(f"Merged PR #{number}; local main updated.")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("--only", nargs="*", default=[])
    c.add_argument("--skip", nargs="*", default=[])
    p = sub.add_parser("pr")
    p.add_argument("--title")
    p.add_argument("--body-extra", default="")
    m = sub.add_parser("merge")
    m.add_argument("number", type=int)
    m.add_argument("--yes", action="store_true")
    for s in (c, p, m):
        s.add_argument("--base", default="origin/main")
    a = ap.parse_args(argv)
    ctx = Context(ROOT, Shell(), a.base)
    if a.cmd == "check":
        text, ok = summary(run_checks(ctx, CHECKS, a.only, a.skip))
        print(text)
        return 0 if ok else 1
    if a.cmd == "pr":
        return pr_flow(ctx, CHECKS, a.title, a.body_extra)
    return merge_flow(ctx, CHECKS, a.number, a.yes)


if __name__ == "__main__":
    sys.exit(main())
