"""Manual operator command for previewing, applying, and verifying approved WBO updates."""

import argparse
import json
import os
from pathlib import Path

from app.imports.publish import (
    ApprovalManifest,
    PublishRequest,
    apply_publish,
    preview_publish,
    verify_publish,
)
from scripts.verify_neon_connectivity import open_neon_operator


def _reserve_receipt_path(path: Path | None, input_paths: list[Path]):
    if path is None:
        return None
    resolved = path.resolve()
    if resolved in {item.resolve() for item in input_paths}:
        raise SystemExit("--receipt must not match any input file path.")
    path.parent.mkdir(parents=True, exist_ok=True)
    # Reserve exclusively before connecting or writing to the database.
    return path.open("x", encoding="utf-8")


def _finish_receipt(handle, payload: dict) -> None:
    encoded = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    if handle is not None:
        handle.write(encoded)
        handle.flush()
        handle.close()
    print(encoded, end="")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path, help="Approved WBO snapshot JSON file")
    parser.add_argument("--approval", type=Path, required=True, help="Approval manifest JSON file")
    parser.add_argument(
        "--collector-receipt",
        type=Path,
        required=True,
        help="Pinned Friday WBO collector receipt enforcing lane, revision, and hold checks",
    )
    parser.add_argument(
        "--review-dir",
        type=Path,
        required=True,
        help="Private collector review directory containing historical/<event>/<revision>.json",
    )
    parser.add_argument(
        "--stages",
        type=Path,
        required=True,
        help="Pinned verified stage registry JSON file matching event ID, title, URL, and stages",
    )
    parser.add_argument(
        "--receipt",
        type=Path,
        help="Optional new output path reserved exclusively before running",
    )
    parser.add_argument(
        "--confirm-sha256",
        help="Required with --apply: exact SHA-256 of the approved snapshot file",
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--preview", action="store_true", help="Simulate update and roll back")
    mode.add_argument("--apply", action="store_true", help="Apply approved update atomically")
    mode.add_argument("--verify", action="store_true", help="Verify published rows read-only")
    args = parser.parse_args()

    if args.apply and not args.confirm_sha256:
        parser.error("--apply requires --confirm-sha256 <snapshot sha256>")

    snapshot_bytes = args.snapshot.read_bytes()
    approval = ApprovalManifest.model_validate_json(args.approval.read_bytes())
    collector_receipt_bytes = args.collector_receipt.read_bytes()
    stage_registry_bytes = args.stages.read_bytes()
    candidates = {
        key: args.review_dir / "historical" / key / f"{revision}.json"
        for key, revision in approval.approved_revisions.items()
    }
    request = PublishRequest(
        snapshot_bytes=snapshot_bytes,
        approval=approval,
        collector_receipt_bytes=collector_receipt_bytes,
        stage_registry_bytes=stage_registry_bytes,
        expected_source="wbo",
        reviewed_candidates={
            key: json.loads(path.read_bytes()) for key, path in candidates.items()
        },
    )

    handle = _reserve_receipt_path(
        args.receipt,
        [args.snapshot, args.approval, args.collector_receipt, args.stages, *candidates.values()],
    )
    factory = None
    succeeded = False
    try:
        factory = open_neon_operator("NEON_DIRECT_DATABASE_URL")
        if args.preview:
            result = preview_publish(factory, request)
        elif args.apply:
            result = apply_publish(factory, request, confirm_sha256=args.confirm_sha256)
        else:
            result = verify_publish(factory, request)
        # A committed publish must keep its reserved receipt even if output fails.
        succeeded = True
        _finish_receipt(handle, result)
    finally:
        if factory is not None:
            factory.kw["bind"].dispose()
        if handle is not None:
            handle.close()
            if not succeeded and args.receipt is not None:
                os.unlink(args.receipt)


if __name__ == "__main__":
    main()
