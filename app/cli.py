"""Local-only import commands. No scheduler or model calls are enabled."""

import argparse
import json
from pathlib import Path

from app.db import ImportRun, make_session_factory, utcnow
from app.domain.inventory import read_inventory
from app.imports.snapshot import Snapshot, import_snapshot
from app.repository import import_inventory
from app.wbo.capture import capture_page
from app.wbo.mapping import snapshot_from_capture

ROOT = Path(__file__).resolve().parent.parent


def main():
    parser = argparse.ArgumentParser(description="Deck Scout local data operations")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser(
        "seed-sample", help="Install generic sample catalog parts, not tournament evidence"
    )
    inventory = sub.add_parser("import-inventory", help="Read a private inventory CSV")
    inventory.add_argument("path", type=Path)
    snapshot = sub.add_parser(
        "import-snapshot", help="Import an operator-verified real evidence snapshot"
    )
    snapshot.add_argument("path", type=Path)
    schema = sub.add_parser("snapshot-schema", help="Write the normalized snapshot JSON schema")
    schema.add_argument("path", type=Path)
    capture = sub.add_parser("capture-wbo", help="Make a small, private live API capture")
    capture.add_argument("--page", type=int, default=1)
    capture.add_argument("--per-page", type=int, default=5)
    capture.add_argument("--combo-limit", type=int, default=1)
    capture.add_argument(
        "--search", help="Documented WBO tournament title filter (maximum 100 chars)"
    )
    replay = sub.add_parser("import-wbo-capture", help="Replay a local live API capture")
    replay.add_argument("path", type=Path)
    replay.add_argument("--reuse-basis", required=True)
    replay.add_argument(
        "--stages", type=Path, help="Optional source-verified battle configurations"
    )
    args = parser.parse_args()
    if args.command == "snapshot-schema":
        args.path.parent.mkdir(parents=True, exist_ok=True)
        args.path.write_text(json.dumps(Snapshot.model_json_schema(), indent=2) + "\n")
        print(f"Wrote schema: {args.path}")
        return
    if args.command == "capture-wbo":
        path = capture_page(
            ROOT / "data" / "local" / "wbo",
            page=args.page,
            per_page=args.per_page,
            combo_limit=args.combo_limit,
            search=args.search,
        )
        print(f"Captured public API records locally: {path}")
        print("No database changes. Captures are excluded from Git; reuse terms remain unverified.")
        return
    factory = make_session_factory()
    try:
        if args.command == "import-wbo-capture":
            stages = json.loads(args.stages.read_text()) if args.stages else None
            snapshot = snapshot_from_capture(args.path, reuse_basis=args.reuse_basis, stages=stages)
            result = import_snapshot(factory, snapshot.model_dump(mode="json"))
            print(json.dumps(result, indent=2))
            return
        if args.command == "import-snapshot":
            if args.path.stat().st_size > 20_000_000:
                raise ValueError("Snapshot exceeds the 20 MB local import limit.")
            result = import_snapshot(factory, json.loads(args.path.read_text(encoding="utf-8")))
            print(json.dumps(result, indent=2))
            return
        path = (
            ROOT / "data" / "sample_inventory.csv" if args.command == "seed-sample" else args.path
        )
        rows = read_inventory(path.read_text(encoding="utf-8-sig"))
        with factory.begin() as session:
            result = import_inventory(session, rows)
            session.add(
                ImportRun(
                    endpoint="inventory",
                    status="success",
                    completed_at=utcnow(),
                    parameters={
                        "kind": "sample" if args.command == "seed-sample" else "private_csv"
                    },
                    counts={"inventory_rows": len(result)},
                )
            )
        # Quantities can be loaded through the browser CSV picker; don't write private data to Git.
        print(f"Imported {len(result)} inventory rows. No tournament evidence was added.")
        if args.command == "import-inventory":
            print("Use Import CSV in the app to load the quantities into your browser.")
    except (ValueError, OSError) as exc:
        parser.exit(1, f"Import failed: {exc}\n")


if __name__ == "__main__":
    main()
