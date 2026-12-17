"""Authenticate original Git bytes and private profiles without modifying either."""

import hashlib
import importlib.metadata
import json
import os
import subprocess
import sys
import tempfile
import tomllib
from contextlib import contextmanager
from pathlib import Path

REVISION = "4ad327b"
SNAPSHOT = "data/frozen/recommendations-2026-12-17.json"
SNAPSHOT_SHA256 = "5c5e6a429dac7dd15742ae570ac41e6b8404fa40e6ee34e34438795b421c9812"
INVENTORIES = "data/local/frozen-inventory-profiles.json"
MODULES = ("models", "rules", "ranking", "core_scoring")
SEARCH = {
    "candidate_cap": 5000,
    "max_nodes": 200000,
    "deck_size": 3,
    "limit": 1,
    "ties": "stable normalized part names",
    "top_k_pruning": False,
}


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def git_blob(root: Path, path: str) -> bytes:
    try:
        return subprocess.check_output(
            ["rtk", "proxy", "git", "-C", str(root), "show", f"{REVISION}:{path}"],
            stderr=subprocess.DEVNULL,
        )
    except (OSError, subprocess.CalledProcessError) as exc:
        raise ValueError(
            "Original frozen Git history is unavailable; restore revision 4ad327b."
        ) from exc


def verify_freeze(root: Path) -> dict:
    raw = (root / SNAPSHOT).read_bytes()
    if sha256(raw) != SNAPSHOT_SHA256:
        raise ValueError("Frozen snapshot checksum mismatch; do not regenerate the snapshot.")
    frozen = json.loads(raw)
    lock = git_blob(root, "uv.lock")
    if (root / "uv.lock").read_bytes() != lock:
        raise ValueError("Dependency lock differs from the frozen revision.")
    locked = {p["name"]: p.get("version") for p in tomllib.loads(lock.decode())["package"]}
    installed = {name: importlib.metadata.version(name) for name in ("pydantic", "pydantic-core")}
    if any(installed[name] != locked[name] for name in installed):
        raise ValueError("Install the frozen locked Pydantic dependencies before evaluation.")
    if frozen["search"] != SEARCH or frozen["rankers"]["fixed_blend"]["k"] != 3:
        raise ValueError("Unexpected frozen search or scoring settings.")
    blobs, working_tree = {}, {}
    for name, expected in frozen["code_and_registry_sha256"].items():
        blob = git_blob(root, name)
        if sha256(blob) != expected:
            raise ValueError(f"Original frozen Git blob failed verification: {name}")
        blobs[name] = blob
        working_tree[name] = (root / name).exists() and sha256(
            (root / name).read_bytes()
        ) == expected
    for name, expected in frozen["local_private_artifact_sha256"].items():
        if sha256((root / name).read_bytes()) != expected:
            raise ValueError(f"Frozen private artifact checksum mismatch: {name}")
    inventories = json.loads((root / INVENTORIES).read_bytes())
    catalog_ids = {row[0] for row in frozen["catalog"]}
    if set(inventories) != set(frozen["profiles"]):
        raise ValueError("Frozen inventory profile names do not match the snapshot.")
    for quantities in inventories.values():
        if any(
            not pid.isdecimal()
            or int(pid) not in catalog_ids
            or type(n) is not int
            or not 0 <= n <= 99
            for pid, n in quantities.items()
        ):
            raise ValueError("Frozen quantities reference invalid parts or amounts.")
    return {
        "snapshot": frozen,
        "inventories": inventories,
        "blobs": blobs,
        "provenance": {
            "revision": REVISION,
            "snapshot_sha256": SNAPSHOT_SHA256,
            "verified_code_and_registry_sha256": frozen["code_and_registry_sha256"],
            "verified_private_sha256": frozen["local_private_artifact_sha256"],
            "working_tree_matches": working_tree,
            "environment": {
                "python": sys.version,
                "packages": installed,
                "uv_lock_sha256": sha256(lock),
            },
        },
    }


def runner_hashes():
    hashes = {
        path.name: sha256(path.read_bytes()) for path in sorted(Path(__file__).parent.glob("*.py"))
    }
    wrapper = Path(__file__).resolve().parents[2] / "scripts/evaluate_frozen.py"
    hashes["scripts/evaluate_frozen.py"] = sha256(wrapper.read_bytes())
    return hashes


def frozen_identity(provenance):
    """Current-tree formatting and Python build strings are informational, not executed inputs."""
    return {
        key: value
        for key, value in provenance.items()
        if key not in {"working_tree_matches", "environment"}
    } | {
        "environment": {
            key: value for key, value in provenance["environment"].items() if key != "python"
        }
    }


@contextmanager
def frozen_runtime(blobs):
    with tempfile.TemporaryDirectory(prefix="deck-frozen-eval-") as folder:
        root = Path(folder)
        domain = root / "app/domain"
        domain.mkdir(parents=True)
        (root / "app/__init__.py").write_text("")
        (domain / "__init__.py").write_text("")
        for name in MODULES:
            (domain / f"{name}.py").write_bytes(blobs[f"app/domain/{name}.py"])
        yield root


def run_worker(runtime: Path, payload: dict) -> dict:
    worker = Path(__file__).with_name("worker.py")
    try:
        result = subprocess.run(
            [sys.executable, "-I", str(worker), str(runtime)],
            input=json.dumps(payload),
            text=True,
            capture_output=True,
            cwd=runtime,
            env={
                k: v
                for k, v in os.environ.items()
                if k not in {"DATABASE_URL", "TEST_DATABASE_URL", "PYTHONPATH", "PYTHONHOME"}
            },
            timeout=180,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(
            "Frozen worker exceeded 180 seconds; no automatic retry is permitted."
        ) from exc
    if result.returncode:
        raise RuntimeError("Isolated frozen worker failed; no automatic retry is permitted.")
    return json.loads(result.stdout)
