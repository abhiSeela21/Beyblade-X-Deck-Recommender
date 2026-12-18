"""Check a branch's mergeability, ownership, tests, and local handoff."""

import argparse
import re
import subprocess
import sys
import tempfile
from pathlib import Path

FROZEN = "4ad327b"


def git(*args, cwd=None):
    return subprocess.run(["git", *args], cwd=cwd, text=True, capture_output=True, check=False)


def require_git(*args, cwd=None):
    result = git(*args, cwd=cwd)
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or f"git {' '.join(args)} failed")
    return result.stdout.strip()


def allowed(path, lane):
    if path.startswith(("app/frozen_eval/", ".github/", "data/")):
        return lane == "anti" and path == "data/local/ANTI-HANDOFF.md"
    frontend = path.startswith(("app/static/", "app/templates/"))
    if lane == "anti":
        return frontend
    return (path.startswith("app/") and not frontend) or path.startswith("tests/")


def check_handoff(root, branch, tip, files, lane):
    name = f"data/local/{'ANTI' if lane == 'anti' else 'CODEX'}-HANDOFF.md"
    tracked = git("show", f"{branch}:{name}", cwd=root)
    branch_ref = require_git("rev-parse", "--symbolic-full-name", branch, cwd=root)
    worktrees = require_git("worktree", "list", "--porcelain", "-z", cwd=root)
    locations = []
    for entry in worktrees.split("\0\0"):
        fields = entry.split("\0")
        if f"branch {branch_ref}" in fields:
            locations.extend(Path(field[9:]) for field in fields if field.startswith("worktree "))
    locations.append(root)
    local = next((location / name for location in locations if (location / name).is_file()), None)
    if tracked.returncode == 0:
        content = tracked.stdout
    elif local is not None:
        content = local.read_text(encoding="utf-8")
    else:
        return [f"Missing {name}"]

    failures = []
    commit = re.search(
        r"(?im)^\s*(?:\*\*)?(?:latest\s+)?commit(?:\*\*)?\s*:\s*`?([0-9a-f]{7,40})\b", content
    )
    if not commit or not tip.startswith(commit.group(1).lower()):
        failures.append(f"{name}: missing or mismatched commit hash (expected {tip})")

    # Accept Markdown bullets under a Changed paths/files heading or label.
    section = re.search(
        r"(?im)^\s*(?:[-*]\s+)?(?:\*\*)?changed (?:paths|files)(?:\*\*)?"
        r"\s*:\s*\*?\*?\s*\n((?:[ \t]+[-*].*\n?|[-*].*\n?)+)",
        content + "\n",
    )
    if not section:
        failures.append(f"{name}: missing changed paths list")
        return failures
    listed = set()
    for line in section.group(1).splitlines():
        item = re.match(r"\s*[-*]\s+`?([^`\s]+)`?", line)
        if item:
            listed.add(item.group(1))
    if not listed:
        failures.append(f"{name}: empty changed paths list")
    if listed != set(files):
        failures.append(
            f"{name}: file list differs from diff "
            f"(missing: {sorted(set(files) - listed)}, extra: {sorted(listed - set(files))})"
        )
    return failures


def run_checks(root, tip, failures, notices):
    with tempfile.TemporaryDirectory(prefix="handoff-") as temporary:
        worktree = Path(temporary) / "worktree"
        added = git("worktree", "add", "--detach", str(worktree), tip, cwd=root)
        if added.returncode:
            failures.append(f"Cannot create worktree: {added.stderr.strip()}")
            return
        try:
            commands = [[sys.executable, "-m", "pytest", "-q"], ["ruff", "format", "--check", "."]]
            for command in commands:
                try:
                    result = subprocess.run(command, cwd=worktree, text=True, capture_output=True)
                    if result.returncode:
                        failures.append(
                            f"{' '.join(command)} failed:\n{result.stdout}{result.stderr}".rstrip()
                        )
                except OSError as exc:
                    failures.append(f"{' '.join(command)} failed: {exc}")
            tracked = require_git("ls-files", "-z", cwd=worktree).split("\0")
            packages = [worktree / p for p in tracked if Path(p).name == "package.json"]
            if packages:
                for package in packages:
                    for script in ("build", "test"):
                        command = ["npm", "run", script, "--if-present"]
                        try:
                            result = subprocess.run(
                                command, cwd=package.parent, text=True, capture_output=True
                            )
                            if result.returncode:
                                failures.append(
                                    f"{package.relative_to(worktree)} {script} failed:\n"
                                    f"{result.stdout}{result.stderr}".rstrip()
                                )
                        except OSError as exc:
                            failures.append(
                                f"{package.relative_to(worktree)} {script} failed: {exc}"
                            )
            else:
                notices.append("Frontend build/tests skipped: no package.json")
        finally:
            removed = git("worktree", "remove", "--force", str(worktree), cwd=root)
            if removed.returncode:
                failures.append(f"Cannot remove worktree: {removed.stderr.strip()}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("branch")
    parser.add_argument("--lane", choices=("codex", "anti"), default="anti")
    args = parser.parse_args()
    failures = []
    notices = []
    try:
        root = Path(require_git("rev-parse", "--show-toplevel"))
        tip = require_git("rev-parse", "--verify", f"{args.branch}^{{commit}}", cwd=root)
        merge = git("merge-tree", "--write-tree", "main", tip, cwd=root)
        if merge.returncode:
            names = git(
                "merge-tree", "--write-tree", "--name-only", "--no-messages", "main", tip, cwd=root
            )
            conflicts = names.stdout.splitlines()[1:]
            failures.append(f"Merge failed; conflicting files: {conflicts or merge.stderr.strip()}")
        files = require_git(
            "diff", "--name-only", "--no-renames", f"main...{tip}", cwd=root
        ).splitlines()
        for path in files:
            if not allowed(path, args.lane):
                failures.append(f"Outside {args.lane} lane: {path}")
        if git("merge-base", "--is-ancestor", FROZEN, tip, cwd=root).returncode:
            failures.append(f"Frozen revision {FROZEN} is not reachable")
        if any(path.startswith("app/frozen_eval/") for path in files):
            failures.append("Frozen evaluator changed")
        failures.extend(check_handoff(root, args.branch, tip, files, args.lane))
        run_checks(root, tip, failures, notices)
    except (RuntimeError, OSError, UnicodeError) as exc:
        failures.append(str(exc))
    print("NO-GO" if failures else "GO")
    for failure in failures:
        print(f"- {failure}")
    for notice in notices:
        print(notice)
    return bool(failures)


if __name__ == "__main__":
    sys.exit(main())
