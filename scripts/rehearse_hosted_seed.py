"""Synthetic seed and replay for the private PostgreSQL 17 rehearsal cluster."""

import json

from sqlalchemy import select

from app.db import Base, make_session_factory
from app.imports.snapshot import Snapshot
from scripts.hosted_seed import review_or_apply, verify_seed
from scripts.rehearse_hosted_postgres import (
    OPERATOR,
    ROOT,
    RUNTIME,
    SHARED,
    alembic,
    connect,
    create_database,
    database_env,
    require,
    snapshot,
    verify_runtime_acl,
)


def fixtures():
    parts = []
    for kind, count in (
        ("blade", 6),
        ("ratchet", 3),
        ("bit", 3),
        ("lockChip", 1),
        ("assistBlade", 1),
        ("overBlade", 1),
    ):
        for number in range(1, count + 1):
            name = f"Fixture {kind} {number}"
            raw = {"Name": name, "Lifecycle": "available"}
            configuration = "conventional"
            if kind == "blade":
                raw.update(
                    System={5: "CX", 6: "CXE"}.get(number, "BX"), RatchetIntegrated=number == 4
                )
                if number == 4:
                    configuration = "integrated"
                elif number > 4:
                    configuration = "modular"
            elif kind == "bit":
                raw["Combined"] = False
            elif kind == "ratchet":
                raw["Simple"] = False
            else:
                configuration = "modular"
                if kind == "lockChip":
                    raw["LockChipClass"] = "standard"
            parts.append(
                {
                    "kind": kind,
                    "external_id": number,
                    "name": name,
                    "aliases": [f"Alias {kind} {number}"],
                    "raw": raw,
                    "configuration": configuration,
                }
            )

    def report(source, local_id, layouts, stage=1):
        host = "worldbeyblade.org" if source == "wbo" else "bblovea.netlify.app"
        return {
            "local_id": local_id,
            "wbo_event_id": int(local_id) if source == "wbo" else None,
            "title": f"Synthetic {source} {local_id}",
            "occurred_at": "2026-12-01T23:30:00Z",
            "timezone": "Asia/Tokyo",
            "source_url": f"https://{host}/fixture/{local_id}",
            "configuration_source_url": f"https://{host}/fixture/stage/{local_id}",
            "finals_battle_type": stage,
            "combo_status": "available",
            "observations": [
                {"source_row_id": str(i), "placement": i, "finals": True, "parts": layout}
                for i, layout in enumerate(layouts, 1)
            ],
        }

    conventional = [{role: n for role in ("blade", "ratchet", "bit")} for n in (1, 2, 3)]
    integrated = {"blade": 4, "bit": 3}
    cx = {"blade": 5, "lockChip": 1, "assistBlade": 1, "ratchet": 2, "bit": 2}
    cxe = {**cx, "blade": 6, "overBlade": 1}
    metadata = {
        "synthetic": True,
        "captured_at": "2026-12-02T12:00:00Z",
        "verification_note": "Synthetic isolated seed fixture.",
        "reuse_basis": "Fabricated for the local rehearsal.",
    }
    wbo = Snapshot(
        **metadata,
        source="wbo",
        parts=parts,
        events=[
            report("wbo", "1", [*conventional, integrated, cx, cxe]),
            report("wbo", "2", conventional[:1], stage=2),
        ],
    )
    # Source ID 1 intentionally maps to a different blade in the second namespace.
    ai = Snapshot(
        **metadata,
        source="ai-athlete-cup",
        parts=[
            {**parts[3], "external_id": 1, "raw": {}},
            {**parts[1], "external_id": 2, "raw": {}},
            *[p for p in parts if p["kind"] in ("ratchet", "bit")],
        ],
        events=[report("ai-athlete-cup", "1", [{"blade": 1, "bit": 3}, conventional[1]])],
    )
    return [wbo, ai]


def all_rows(factory):
    with factory() as session:
        return [
            session.execute(select(t).order_by(*t.primary_key)).all()
            for t in Base.metadata.sorted_tables
        ]


def rehearse_seed(socket):
    database = "seed"
    create_database(socket, database)
    alembic(socket, database, "upgrade", "head")
    alembic(socket, database, "check")
    factory = make_session_factory(database_env(socket, database)["DATABASE_URL"])
    sources = fixtures()
    # Verify against the original captures after both sources lose private fields.
    for source in sources:
        source.events[0].raw = {
            "PlayerID": "private",
            "_deck_scout_stage_verification": {"verified_on": "2026-12-02"},
        }
    try:
        with connect(socket, database, OPERATOR) as operator:
            operator.execute((ROOT / "scripts/hosted_runtime_grants.sql").read_text())
            for attempt in ("initial", "replay"):
                for source in sources:
                    before = all_rows(factory)
                    review = review_or_apply(factory, source, apply=False, allow_synthetic=True)
                    require(before == all_rows(factory), "Review retained rows")
                    require(
                        all(not e["removed_source_row_ids"] for e in review["events"]),
                        "Review would remove a source row",
                    )
                    counts = review_or_apply(factory, source, apply=True, allow_synthetic=True)
                    counts.pop("run_id")
                    require(counts == review["would_create"], "Applied counts differ from review")
                    if attempt == "replay":
                        require(not any(counts.values()), "Replay created additional records")
                    print(f"{attempt} {source.source}: {counts}")
                with factory() as session:
                    result = verify_seed(session, sources)
                rows = snapshot(operator, SHARED)
                require(len(rows["published_refreshes"]) == len(sources), "Refresh rows differ")
                if attempt == "initial":
                    initial, initial_rows = result, rows
                else:
                    require(
                        result == initial and rows == initial_rows, "Replay changed shared data"
                    )
            with connect(socket, database, RUNTIME) as runtime:
                require(snapshot(runtime, SHARED) == rows, "Runtime reads differ from operator")
                owners = operator.execute("""
                    SELECT relname, relkind, pg_get_userbyid(relowner) FROM pg_class
                    WHERE relnamespace = 'public'::regnamespace AND relkind IN ('r', 'S')
                """).fetchall()
                verify_runtime_acl(runtime, owners)
            for profile, decks in result.pop("lineups").items():
                top = decks[0]
                print(
                    f"{profile}: {len(decks)} decks, best score "
                    f"{top['reported_combos']} reported builds / {top['event_support']} events"
                )
            print(json.dumps(result, indent=2))
            print("Replay preserved every shared row, Explorer total and recommendation.")
    finally:
        factory.kw["bind"].dispose()
