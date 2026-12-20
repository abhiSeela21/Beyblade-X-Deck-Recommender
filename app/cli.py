"""Local-only import commands. No scheduler or model calls are enabled."""

import argparse
import json
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path

from app.db import ImportRun, make_session_factory, utcnow
from app.domain.evaluation import evaluate_holdout, evaluate_organizers
from app.domain.inventory import read_inventory
from app.imports.review import review_snapshot
from app.imports.snapshot import Snapshot, import_snapshot
from app.repository import import_inventory, load_evidence, parts_list, resolve_part
from app.wbo.capture import capture_page
from app.wbo.mapping import snapshot_from_capture

ROOT = Path(__file__).resolve().parent.parent


def evaluate_inventory(
    factory,
    path: Path,
    cutoff: date,
    through: date | None,
    *,
    random_trials: int = 500,
    seed: int = 0,
    organizers: dict[str, str] | None = None,
    compare_variants: bool = False,
    compare_alternatives: bool = False,
    compare_core: bool = False,
) -> dict:
    rows = read_inventory(path.read_text(encoding="utf-8-sig"))
    if compare_variants and organizers is None:
        raise ValueError("Variant comparison requires a reviewed organizer mapping.")
    quantities: dict[int, int] = {}
    unmatched = 0
    integrated = set()
    with factory() as session:
        for row in rows:
            if row.quantity == 0:
                continue
            part = resolve_part(session, row.kind, row.name)
            if part is None:
                unmatched += 1
                continue
            if part.id in quantities:
                raise ValueError(f"Multiple owned inventory rows match the same part: {part.name}.")
            quantities[part.id] = row.quantity
            if row.configuration == "integrated":
                integrated.add(part.id)
        parts = [
            replace(part, configuration="integrated") if part.id in integrated else part
            for part in parts_list(session)
            if part.id in quantities
        ]
        evidence = load_evidence(session)
    result = {
        **evaluate_holdout(
            parts,
            quantities,
            evidence,
            cutoff=cutoff,
            through=through,
            random_trials=random_trials,
            seed=seed,
            variant_organizers=organizers if compare_variants else None,
            compare_alternatives=compare_alternatives,
            compare_core=compare_core,
        ),
        "unmatched_owned_parts": unmatched,
    }
    if organizers is not None:
        if through is None:
            raise ValueError("Organizer evaluation requires an inclusive end date.")
        result["organizer_generalization"] = evaluate_organizers(
            parts,
            quantities,
            evidence,
            organizers,
            cutoff=cutoff,
            through=through,
            random_trials=random_trials,
            seed=seed,
            compare_variants=compare_variants,
        )
    return result


def main():
    parser = argparse.ArgumentParser(description="Deck Scout local data operations")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser(
        "seed-sample", help="Install generic sample catalog parts, not tournament evidence"
    )
    inventory = sub.add_parser("import-inventory", help="Read a private inventory CSV")
    inventory.add_argument("path", type=Path)
    holdout = sub.add_parser("evaluate-holdout", help="Compare top lineups against later reports")
    holdout.add_argument("path", type=Path, help="Inventory CSV used by both rankings")
    holdout.add_argument(
        "--cutoff",
        type=date.fromisoformat,
        required=True,
        action="append",
        help="First holdout UTC date. Repeat to evaluate multiple chronological splits.",
    )
    holdout.add_argument(
        "--through", type=date.fromisoformat, help="Last holdout UTC date, inclusive"
    )
    holdout.add_argument("--random-trials", type=int, default=500)
    holdout.add_argument("--seed", type=int, default=0)
    holdout.add_argument("--compare-variants", action="store_true")
    holdout.add_argument("--compare-alternatives", action="store_true")
    holdout.add_argument("--compare-core", action="store_true")
    holdout.add_argument(
        "--disjoint-windows", action="store_true", help="End each holdout before the next cutoff."
    )
    holdout.add_argument(
        "--organizers",
        type=Path,
        help="Reviewed JSON mapping of WBO event IDs to announcement accounts.",
    )
    snapshot = sub.add_parser(
        "import-snapshot", help="Import an operator-verified real evidence snapshot"
    )
    snapshot.add_argument("path", type=Path)
    review = sub.add_parser("review-snapshot", help="Preview import results without keeping rows")
    review.add_argument("path", type=Path)
    schema = sub.add_parser("snapshot-schema", help="Write the normalized snapshot JSON schema")
    schema.add_argument("path", type=Path)
    capture = sub.add_parser("capture-wbo", help="Make a small, private live API capture")
    capture.add_argument("--page", type=int, default=1)
    capture.add_argument("--per-page", type=int, default=5)
    capture.add_argument("--combo-limit", type=int, default=1)
    capture.add_argument(
        "--search", help="Documented WBO tournament title filter (maximum 100 chars)"
    )
    for name, help_text in (
        ("prepare-wbo-snapshot", "Normalize a local WBO capture to a new reviewable snapshot"),
        ("import-wbo-capture", "Replay a local live API capture"),
    ):
        wbo = sub.add_parser(name, help=help_text)
        wbo.add_argument("path", type=Path)
        wbo.add_argument("--reuse-basis", required=True)
        wbo.add_argument(
            "--stages", type=Path, help="Optional source-verified battle configurations"
        )
        if name == "prepare-wbo-snapshot":
            wbo.add_argument("output", type=Path)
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
    try:
        if args.command in {"prepare-wbo-snapshot", "import-wbo-capture"}:
            stages = json.loads(args.stages.read_text()) if args.stages else None
            normalized = snapshot_from_capture(
                args.path, reuse_basis=args.reuse_basis, stages=stages
            )
            if args.command == "prepare-wbo-snapshot":
                with args.output.open("x", encoding="utf-8") as output:
                    output.write(normalized.model_dump_json(indent=2) + "\n")
                print(f"Wrote snapshot: {args.output}")
                return
        factory = make_session_factory()
        if args.command == "evaluate-holdout":
            cutoffs = sorted(set(args.cutoff))
            if (args.disjoint_windows or args.organizers) and args.through is None:
                raise ValueError("Disjoint or organizer evaluation requires --through.")
            if args.through is not None and args.through < cutoffs[-1]:
                raise ValueError("The end date must be on or after every cutoff.")
            options = {}
            if args.compare_core:
                options["compare_core"] = True
            if args.compare_alternatives:
                options["compare_alternatives"] = True
            if args.compare_variants:
                if not args.organizers:
                    raise ValueError("--compare-variants requires --organizers.")
                options["compare_variants"] = True
            if args.organizers:
                organizers = json.loads(args.organizers.read_text())
                if not isinstance(organizers, dict) or not all(
                    isinstance(key, str)
                    and key.isdecimal()
                    and int(key) > 0
                    and isinstance(value, str)
                    and value.strip()
                    for key, value in organizers.items()
                ):
                    raise ValueError(
                        "Organizer mapping needs positive event IDs and nonempty account strings."
                    )
                options["organizers"] = organizers
            results = [
                evaluate_inventory(
                    factory,
                    args.path,
                    cutoff,
                    cutoffs[index + 1] - timedelta(days=1)
                    if args.disjoint_windows and index + 1 < len(cutoffs)
                    else args.through,
                    random_trials=args.random_trials,
                    seed=args.seed,
                    **options,
                )
                for index, cutoff in enumerate(cutoffs)
            ]
            print(json.dumps(results[0] if len(results) == 1 else {"splits": results}, indent=2))
            return
        if args.command == "import-wbo-capture":
            result = import_snapshot(factory, normalized.model_dump(mode="json"))
            print(json.dumps(result, indent=2))
            return
        if args.command in {"review-snapshot", "import-snapshot"}:
            if args.path.stat().st_size > 20_000_000:
                raise ValueError("Snapshot exceeds the 20 MB local import limit.")
            data = json.loads(args.path.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                raise ValueError("A tournament snapshot must be a JSON object.")
            result = (
                review_snapshot(factory, Snapshot.model_validate(data))
                if args.command == "review-snapshot"
                else import_snapshot(factory, data)
            )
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
        if args.command == "evaluate-holdout":
            parser.exit(1, f"Evaluation failed: {exc}\n")
        if args.command == "review-snapshot":
            parser.exit(1, f"Review failed: {exc}\n")
        parser.exit(1, f"Import failed: {exc}\n")


if __name__ == "__main__":
    main()
