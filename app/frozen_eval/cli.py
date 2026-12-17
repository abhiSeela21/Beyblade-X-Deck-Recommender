"""CLI contract: verify-freeze, schema, validate, run and verify-report."""

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

from app.frozen_eval.contracts import Batch
from app.frozen_eval.freeze import verify_freeze
from app.frozen_eval.pipeline import evaluate, load_batch, verify_report


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Read-only frozen-input evaluation; reports stay local."
    )
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("schema", help="Print the strict collection JSON schema; no rankers run.")
    commands.add_parser(
        "verify-freeze", help="Verify frozen Git bytes, private checksums and environment."
    )
    validate = commands.add_parser(
        "validate", help="Validate collection readiness without running rankers."
    )
    validate.add_argument("--batch", type=Path, required=True)
    run = commands.add_parser(
        "run", help="Consume the one independent evaluation attempt for this freeze."
    )
    run.add_argument("--batch", type=Path, required=True)
    run.add_argument("--output", type=Path, required=True)
    saved = commands.add_parser(
        "verify-report", help="Reproduce saved validation/metrics without reranking."
    )
    saved.add_argument("--report", type=Path, required=True)
    args = parser.parse_args(argv)
    root = Path(__file__).resolve().parents[2]
    try:
        if args.command == "schema":
            result = Batch.model_json_schema()
        elif args.command == "verify-freeze":
            verified = verify_freeze(root)
            result = {"status": "verified", "rankers_run": False, **verified["provenance"]}
        elif args.command == "validate":
            verified = verify_freeze(root)
            batch, validation, digest = load_batch(
                root, args.batch, verified["snapshot"], now=datetime.now(UTC)
            )
            result = {
                "status": "ready",
                "rankers_run": False,
                "batch_id": batch.batch_id,
                "batch_sha256": digest,
                "events": len(batch.events),
                **validation,
            }
        elif args.command == "run":
            result = evaluate(root, args.batch, args.output)
        else:
            result = verify_report(root, args.report)
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0
    except (ValueError, OSError, RuntimeError, KeyError) as exc:
        # Pydantic errors can contain private source records; print only their locations/messages.
        if hasattr(exc, "errors"):
            details = [
                {"location": list(row["loc"]), "message": row["msg"]}
                for row in exc.errors(include_input=False)
            ]
        else:
            details = str(exc)
        print(json.dumps({"status": "error", "details": details}), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
