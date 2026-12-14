"""Local-only import commands. No scheduler or model calls are enabled."""

import argparse
import json
from pathlib import Path

from app.db import ImportRun, make_session_factory, utcnow
from app.domain.inventory import read_inventory
from app.imports.snapshot import Snapshot, import_snapshot
from app.repository import import_inventory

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
    args = parser.parse_args()
    if args.command == "snapshot-schema":
        args.path.write_text(json.dumps(Snapshot.model_json_schema(), indent=2) + "\n")
        print(f"Wrote schema: {args.path}")
        return
    factory = make_session_factory()
    try:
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
