import os
import subprocess
import sys
from pathlib import Path

import pytest

CHECKER = Path(__file__).resolve().parents[1] / "tools/check_handoff.py"


def git(repo, *args):
    return subprocess.run(
        ["git", *args], cwd=repo, text=True, capture_output=True, check=True
    ).stdout.strip()


def write(repo, path, content):
    target = repo / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")


@pytest.fixture
def repo(tmp_path):
    git(tmp_path, "init", "-b", "main")
    git(tmp_path, "config", "user.name", "Test")
    git(tmp_path, "config", "user.email", "test@example.invalid")
    write(tmp_path, ".gitignore", "data/local/\n")
    write(tmp_path, "app/static/page.js", "original\n")
    write(tmp_path, "app/frozen_eval/keep.py", "VALUE = 1\n")
    write(tmp_path, "tests/test_ok.py", "def test_ok():\n    assert True\n")
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-m", "Base")
    git(tmp_path, "tag", "4ad327b")
    git(tmp_path, "switch", "-c", "anti")
    return tmp_path


def commit_handoff(repo, changes, *, wrong_hash=False):
    for path, content in changes.items():
        write(repo, path, content)
    git(repo, "add", ".")
    git(repo, "commit", "-m", "Change")
    tip = git(repo, "rev-parse", "HEAD")
    write(
        repo,
        "data/local/ANTI-HANDOFF.md",
        f"Latest commit: `{'0000000' if wrong_hash else tip}`\n"
        "Changed paths:\n" + "".join(f"- `{path}`\n" for path in changes),
    )


def check(repo):
    env = os.environ.copy()
    env["PATH"] = str(Path(sys.executable).parent) + os.pathsep + env["PATH"]
    return subprocess.run(
        [sys.executable, str(CHECKER), "anti"],
        cwd=repo,
        env=env,
        text=True,
        capture_output=True,
    )


@pytest.mark.parametrize(
    ("case", "expected"),
    [
        ("clean", "GO"),
        ("conflict", "conflicting files"),
        ("outside", "Outside anti lane"),
        ("forbidden", "Frozen evaluator changed"),
        ("test", "pytest -q failed"),
        ("hash", "mismatched commit hash"),
        ("missing", "Missing data/local/ANTI-HANDOFF.md"),
    ],
)
def test_checker(repo, case, expected):
    changes = {"app/static/page.js": "changed\n"}
    if case == "outside":
        changes["app/other.py"] = "VALUE = 1\n"
    if case == "forbidden":
        changes["app/frozen_eval/keep.py"] = "VALUE = 2\n"
    if case == "test":
        changes["tests/test_ok.py"] = "def test_ok():\n    assert False\n"
    commit_handoff(repo, changes, wrong_hash=case == "hash")
    if case == "conflict":
        git(repo, "switch", "main")
        write(repo, "app/static/page.js", "main change\n")
        git(repo, "add", ".")
        git(repo, "commit", "-m", "Conflict")
    if case == "missing":
        (repo / "data/local/ANTI-HANDOFF.md").unlink()
    result = check(repo)
    assert result.stdout.splitlines()[0] == ("GO" if case == "clean" else "NO-GO"), result
    assert expected in result.stdout
    assert result.returncode == (0 if case == "clean" else 1)
    assert len(git(repo, "worktree", "list").splitlines()) == 1
