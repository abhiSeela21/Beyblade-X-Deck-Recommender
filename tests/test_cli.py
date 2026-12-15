import json
from copy import deepcopy
from datetime import date

from app import cli


def test_schema_export_creates_parent_directories_without_database_access(tmp_path, monkeypatch):
    output = tmp_path / "nested" / "snapshot.schema.json"
    monkeypatch.setattr("sys.argv", ["scout", "snapshot-schema", str(output)])

    def no_database():
        raise AssertionError("Schema export should work offline, before database setup.")

    monkeypatch.setattr(cli, "make_session_factory", no_database)
    cli.main()
    assert "reuse_basis" in json.loads(output.read_text())["properties"]


def test_multiple_holdout_cutoffs_forward_reproducible_settings(monkeypatch, capsys):
    monkeypatch.setattr(
        "sys.argv",
        [
            "scout",
            "evaluate-holdout",
            "inventory.csv",
            "--cutoff",
            "2026-12-12",
            "--cutoff",
            "2026-12-07",
            "--through",
            "2026-12-13",
            "--random-trials",
            "100",
            "--seed",
            "42",
        ],
    )
    monkeypatch.setattr(cli, "make_session_factory", lambda: None)
    calls = []

    def evaluate(factory, path, cutoff, through, **options):
        calls.append((cutoff, through, options))
        return {"cutoff": cutoff.isoformat()}

    monkeypatch.setattr(cli, "evaluate_inventory", evaluate)
    cli.main()
    assert json.loads(capsys.readouterr().out) == {
        "splits": [
            {"cutoff": "2026-12-07"},
            {"cutoff": "2026-12-12"},
        ]
    }
    assert calls == [
        (date(2026, 12, 7), date(2026, 12, 13), {"random_trials": 100, "seed": 42}),
        (date(2026, 12, 12), date(2026, 12, 13), {"random_trials": 100, "seed": 42}),
    ]


def test_holdout_inventory_evaluation_preserves_database(factory, snapshot, tmp_path):
    from sqlalchemy import func, select

    from app.db import Base
    from app.imports.snapshot import import_snapshot

    for part in snapshot["parts"]:
        part["raw"] = {"Name": part["name"], "Lifecycle": "available"}
    later = deepcopy(snapshot["events"][0])
    later.update(local_id="later-event", wbo_event_id=101, occurred_at="2026-12-12T12:00:00Z")
    snapshot["events"].append(later)
    import_snapshot(factory, snapshot, allow_synthetic=True)
    inventory = tmp_path / "inventory.csv"
    inventory.write_text(
        "Item,Type,Qty\n"
        + "\n".join(f"{part['name']},{part['kind']},1" for part in snapshot["parts"])
    )

    def counts():
        with factory() as session:
            return {
                table.name: session.scalar(select(func.count()).select_from(table))
                for table in Base.metadata.sorted_tables
            }

    before = counts()
    result = cli.evaluate_inventory(factory, inventory, date(2026, 12, 12), None, random_trials=20)
    assert result["ranking"]["holdout_reported_combos"] == 1
    assert result["part_popularity_baseline"]["holdout_reported_combos"] == 1
    assert result["random_baseline"]["trials"] == 20
    assert result["unmatched_owned_parts"] == 0
    assert counts() == before


def test_disjoint_windows_end_before_next_cutoff(monkeypatch, capsys):
    monkeypatch.setattr(
        "sys.argv",
        [
            "scout",
            "evaluate-holdout",
            "inventory.csv",
            "--cutoff",
            "2026-12-05",
            "--cutoff",
            "2026-12-12",
            "--through",
            "2026-12-13",
            "--disjoint-windows",
        ],
    )
    monkeypatch.setattr(cli, "make_session_factory", lambda: None)
    windows = []

    def evaluate(factory, path, cutoff, through, **options):
        windows.append((cutoff, through))
        return {}

    monkeypatch.setattr(cli, "evaluate_inventory", evaluate)
    cli.main()
    assert windows == [
        (date(2026, 12, 5), date(2026, 12, 11)),
        (date(2026, 12, 12), date(2026, 12, 13)),
    ]
