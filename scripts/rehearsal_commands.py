"""Run rehearsal commands from the checkout with RTK when available."""

import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run(*args, **kwargs):
    prefix = ["rtk", "proxy"] if shutil.which("rtk") else []
    return subprocess.run([*prefix, *args], cwd=ROOT, check=True, **kwargs)
