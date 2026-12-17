"""Once-only execution with exclusive local receipts and reproducible saved metrics."""

import json
import os
import tempfile
from datetime import UTC, datetime
from pathlib import Path

from app.frozen_eval.contracts import Batch, validate_batch
from app.frozen_eval.freeze import (
    SNAPSHOT_SHA256,
    frozen_identity,
    frozen_runtime,
    run_worker,
    runner_hashes,
    sha256,
    verify_freeze,
)
from app.frozen_eval.report import summarize


def local_path(root: Path, path: Path) -> Path:
    path = path.resolve()
    local = (root / "data/local").resolve()
    if not path.is_relative_to(local) or path == local:
        raise ValueError("Evaluation inputs and outputs must stay inside data/local/.")
    return path


def write_new(path: Path, value: dict):
    data = (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as file:
        temporary = Path(file.name)
        try:
            file.write(data)
            file.flush()
            os.fsync(file.fileno())
            os.link(temporary, path)  # Atomic, exclusive publication; never replaces a file.
        finally:
            temporary.unlink(missing_ok=True)
    return sha256(data)


def update_receipt(path: Path, value: dict):
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as file:
        temporary = Path(file.name)
        try:
            json.dump(value, file, indent=2, sort_keys=True)
            file.write("\n")
            file.flush()
            os.fsync(file.fileno())
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)


def receipt_path(root):
    return root / "data/local/frozen-evaluation-receipts" / f"{SNAPSHOT_SHA256}.json"


def load_batch(root, path, frozen, *, now):
    path = local_path(root, path)
    raw = path.read_bytes()
    batch = Batch.model_validate_json(raw)
    validated = validate_batch(batch, frozen, now=now)
    return batch, validated, sha256(raw)


def evaluate(root: Path, batch_path: Path, output: Path) -> dict:
    root = root.resolve()
    verified = verify_freeze(root)
    batch, validated, batch_hash = load_batch(
        root, batch_path, verified["snapshot"], now=datetime.now(UTC)
    )
    output = local_path(root, output)
    if output.exists() or not output.parent.is_dir():
        raise ValueError("Choose a new output file in an existing data/local directory.")
    receipt = local_path(root, receipt_path(root))
    receipt.parent.mkdir(parents=True, exist_ok=True)
    hashes = runner_hashes()
    reservation = {
        "status": "reserved",
        "batch_sha256": batch_hash,
        "snapshot_sha256": SNAPSHOT_SHA256,
        "runner_sha256": hashes,
        "output": str(output.relative_to(root)),
        "started_at": datetime.now(UTC).isoformat(),
    }
    # A prior successful, failed or interrupted attempt blocks reruns. No --force exists.
    write_new(receipt, reservation)
    try:
        payload = {"snapshot": verified["snapshot"], "inventories": verified["inventories"]}
        with frozen_runtime(verified["blobs"]) as runtime:
            # Prediction worker receives no batch, holdout combinations or metrics.
            predictions = run_worker(runtime, {**payload, "task": "predictions"})
            hindsight = run_worker(
                runtime, {**payload, "task": "hindsight", "heldout": validated["eligible"]}
            )
        if sha256(batch_path.read_bytes()) != batch_hash or runner_hashes() != hashes:
            raise ValueError("Inputs or runner changed while evaluation was running.")
        if frozen_identity(verify_freeze(root)["provenance"]) != frozen_identity(
            verified["provenance"]
        ):
            raise ValueError("Frozen provenance changed while evaluation was running.")
        report = {
            "schema_version": 1,
            "batch_sha256": batch_hash,
            "batch_source": str(local_path(root, batch_path).relative_to(root)),
            "provenance": verified["provenance"],
            "runner_sha256": hashes,
            "batch": batch.model_dump(mode="json"),
            "predictions": predictions,
            "hindsight_results": hindsight,
            "validation": validated,
            "summary": summarize(predictions, hindsight, validated),
        }
        report_hash = write_new(output, report)
        reservation.update(status="completed", report_sha256=report_hash)
    except BaseException as exc:
        reservation["status"] = "failed_or_interrupted"
        reservation["failure_type"] = type(exc).__name__
        update_receipt(receipt, reservation)
        raise
    update_receipt(receipt, reservation)
    return {
        "status": "completed",
        "report": str(output),
        "report_sha256": report_hash,
        "search_failures": report["summary"]["search_failures"],
    }


def verify_report(root: Path, path: Path) -> dict:
    """Reproduce validation and metrics from authenticated saved predictions, never rerank."""
    root = root.resolve()
    verified = verify_freeze(root)
    path = local_path(root, path)
    raw = path.read_bytes()
    receipt = json.loads(local_path(root, receipt_path(root)).read_bytes())
    if (
        receipt["status"] != "completed"
        or receipt["report_sha256"] != sha256(raw)
        or receipt["output"] != str(path.relative_to(root))
    ):
        raise ValueError("Report does not match its completed evaluation receipt.")
    report = json.loads(raw)
    if (
        frozen_identity(report["provenance"]) != frozen_identity(verified["provenance"])
        or report["runner_sha256"] != runner_hashes()
    ):
        raise ValueError("Saved report provenance or evaluation-runner bytes changed.")
    batch, validation, batch_hash = load_batch(
        root, root / report["batch_source"], verified["snapshot"], now=datetime.now(UTC)
    )
    if (
        batch_hash != report["batch_sha256"]
        or receipt["batch_sha256"] != batch_hash
        or batch.model_dump(mode="json") != report["batch"]
    ):
        raise ValueError("Original collected batch changed after evaluation.")
    summary = summarize(report["predictions"], report["hindsight_results"], validation)
    if validation != report["validation"] or summary != report["summary"]:
        raise ValueError("Saved validation or metrics are not reproducible.")
    return {"status": "verified", "report_sha256": sha256(raw), "rankers_run": False}
