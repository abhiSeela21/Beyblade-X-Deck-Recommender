"""Fail closed on common credential patterns without printing matched values."""

import re
import shutil
import subprocess
import sys
from pathlib import PurePosixPath

PATTERNS = [
    re.compile(rb"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----"),
    re.compile(rb"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b"),
    re.compile(rb"\b(?:ghp_|github_pat_|xox[baprs]-|sk-proj-)[A-Za-z0-9_-]{20,}"),
    re.compile(
        rb"(?i)(?:aws_secret_access_key|api_secret|client_secret|private_key)"
        rb"\s*[=:]\s*[\"']?[A-Za-z0-9/+_=.-]{24,}"
    ),
]


def git(*args):
    prefix = ["rtk", "proxy", "git"] if shutil.which("rtk") else ["git"]
    return subprocess.check_output([*prefix, *args])


def main():
    staged = "--staged" in sys.argv
    if staged:
        paths = git("diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z")
    else:
        paths = git("ls-files", "-z")
    failures = []
    for encoded in paths.split(b"\0"):
        if not encoded:
            continue
        path = encoded.decode()
        name = PurePosixPath(path)
        forbidden = (
            (name.name.startswith(".env") and name.name != ".env.example")
            or name.suffix in {".pem", ".key", ".p12", ".pfx", ".sqlite", ".sqlite3"}
            or path.startswith(("data/local/", ".venv/", ".postgres/"))
        )
        content = git("show", f":{path}")
        if forbidden or any(pattern.search(content) for pattern in PATTERNS):
            failures.append(path)
    if failures:
        print("Potential sensitive content; inspect these files before committing:")
        print("\n".join(failures))
        return 1
    print("Staged secret check passed." if staged else "Tracked-file secret check passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
