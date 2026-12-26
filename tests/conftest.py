import json
import os
import uuid
from copy import deepcopy
from importlib import import_module

import pytest
from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base
from app.hosted import create_hosted_app
from app.imports.snapshot import import_snapshot

ORIGIN = "https://deck-scout.example"
DATABASE = (
    "postgresql+psycopg://deck_scout_runtime:fixture@ep-fixture-pooler.region.aws.neon.tech/scout"
    "?sslmode=verify-full&sslrootcert=system"
)


@pytest.fixture
def hosted_environment(monkeypatch, tmp_path):
    credentials = tmp_path / "firebase.json"
    credentials.write_text(
        json.dumps(
            {
                "type": "service_account",
                "project_id": "deck-scout-fixture",
                "client_email": "fixture@example.test",
                "private_key": "dummy credentials for configuration tests",
            }
        )
    )
    for name, value in {
        "DECK_SCOUT_PUBLIC_ORIGIN": ORIGIN,
        "DECK_SCOUT_SUPPORT_EMAIL": "support@example.test",
        "DATABASE_URL": DATABASE,
        "FIREBASE_PROJECT_ID": "deck-scout-fixture",
        "FIREBASE_ADMIN_CREDENTIALS_FILE": str(credentials),
    }.items():
        monkeypatch.setenv(name, value)
    monkeypatch.delenv("FIREBASE_AUTH_EMULATOR_HOST", raising=False)
    monkeypatch.delenv("FIREBASE_WEB_API_KEY", raising=False)
    monkeypatch.delenv("FIREBASE_WEB_APP_ID", raising=False)
    return ORIGIN


def pytest_addoption(parser):
    parser.addoption("--run-browser", action="store_true", help="Run local Playwright checks.")


def pytest_collection_modifyitems(config, items):
    if not config.getoption("--run-browser"):
        skip = pytest.mark.skip(reason="Use --run-browser with installed Playwright browsers.")
        for item in items:
            if "browser" in item.keywords:
                item.add_marker(skip)


@pytest.fixture(params=["sqlite", "postgres"])
def factory(request):
    schema = None
    if request.param == "postgres":
        url = os.environ.get("TEST_DATABASE_URL")
        if not url:
            pytest.skip("Set TEST_DATABASE_URL to run PostgreSQL integration checks.")
        schema = "scout_test_" + uuid.uuid4().hex
        admin = create_engine(url)
        with admin.begin() as conn:
            conn.execute(text(f'CREATE SCHEMA "{schema}"'))
        engine = create_engine(url, connect_args={"options": f"-csearch_path={schema}"})
    else:
        engine = create_engine(
            "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
        )

        @event.listens_for(engine, "connect")
        def sqlite_foreign_keys(connection, _):
            connection.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(engine)
    if schema:
        migration = import_module("migrations.versions.2fa70c682ed1_hosted_deletion")
        with engine.begin() as conn:
            conn.exec_driver_sql(migration.deletion_function(schema))
    yield sessionmaker(engine, expire_on_commit=False)
    engine.dispose()
    if schema:
        with admin.begin() as conn:
            conn.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        admin.dispose()


@pytest.fixture
def guest_app(request, factory, snapshot, hosted_environment, monkeypatch):
    """Serve only synthetic catalog and reports from the isolated test schema."""
    if getattr(request, "param", None) == "capacity":
        snapshot["parts"] = [
            {"kind": kind, "external_id": n, "name": f"Test {kind} {n}"}
            for kind in ("blade", "ratchet", "bit")
            for n in range(1, 65)
        ]
    for part in snapshot["parts"]:
        part["raw"] = {"Name": part["name"], "Lifecycle": "available"}
    snapshot["parts"][0]["aliases"] = ["First blade"]
    report = snapshot["events"][0]
    report["configuration_source_url"] = "https://worldbeyblade.org/Thread-synthetic-stage"
    report["raw"] = {
        "private_capture": "fixture-private",
        "_deck_scout_stage_verification": {
            "first_stage_label": "3on3",
            "method": "fixture-private",
        },
    }
    template = report["observations"][0]
    report["observations"] = [
        {**template, "source_row_id": str(n), "parts": {k: n for k in ("blade", "ratchet", "bit")}}
        for n in range(1, 4)
    ]
    import_snapshot(factory, snapshot, allow_synthetic=True)
    monkeypatch.setattr("app.hosted.create_hosted_engine", lambda url: factory.kw["bind"])
    return create_hosted_app()


@pytest.fixture
def simple_snapshot(snapshot):
    """Synthetic Simple-only assembly; stored classifications intentionally stay unknown."""
    for p in snapshot["parts"]:
        p["raw"] = {"Name": p["name"], "Lifecycle": "available"}
        if p["kind"] == "blade":
            p["raw"].update(System="BX", RatchetIntegrated=False, SimpleRatchetsOnly=False)
        elif p["kind"] == "ratchet":
            p["raw"]["Simple"] = False
        else:
            p["raw"]["Combined"] = False
    snapshot["parts"] += [
        {
            "kind": "blade",
            "external_id": 4,
            "name": "ClockMirage",
            "aliases": ["Mirage Clock"],
            "configuration": "unknown",
            "raw": {
                "Name": "ClockMirage",
                "Lifecycle": "available",
                "System": "UX",
                "RatchetIntegrated": False,
                "SimpleRatchetsOnly": True,
            },
        },
        {
            "kind": "ratchet",
            "external_id": 4,
            "name": "9-65",
            "configuration": "unknown",
            "raw": {"Name": "9-65", "Lifecycle": "available", "Simple": True},
        },
        {
            "kind": "bit",
            "external_id": 4,
            "name": "Operate",
            "configuration": "combined",
            "raw": {"Name": "Operate", "Lifecycle": "available", "Combined": True},
        },
    ]
    template = snapshot["events"][0]["observations"][0]
    snapshot["events"][0]["observations"] = [
        {**template, "source_row_id": str(i), "parts": layout}
        for i, layout in enumerate(
            [
                {"blade": 4, "ratchet": 4, "bit": 1},
                {"blade": 2, "ratchet": 2, "bit": 2},
                {"blade": 3, "ratchet": 3, "bit": 3},
            ],
            1,
        )
    ]
    return snapshot


@pytest.fixture
def assembly_snapshot(snapshot):
    """Synthetic mixed constructions with metadata matching WBO field semantics."""

    def entry(kind, pid, name, config="conventional", **raw):
        return {
            "kind": kind,
            "external_id": pid,
            "name": name,
            "configuration": config,
            "raw": {"Name": name, "Lifecycle": "available", **raw},
        }

    snapshot["parts"] = [
        entry("blade", 1, "Test blade 1", System="BX", RatchetIntegrated=False),
        entry("blade", 2, "BulletGriffon", "integrated", System="UXE", RatchetIntegrated=True),
        entry("blade", 3, "Brave", "modular", System="CX", RatchetIntegrated=False),
        entry("blade", 4, "Blitz", "modular", System="CXE", RatchetIntegrated=False),
        *[entry("ratchet", i, f"Test ratchet {i}", Simple=False) for i in range(1, 4)],
        *[entry("bit", i, f"Test bit {i}", Combined=False) for i in range(1, 4)],
        entry("bit", 4, "Operate", "combined", Combined=True),
        entry("lockChip", 1, "Dran", "modular", LockChipClass="standard"),
        entry("lockChip", 2, "Emperor", "modular", LockChipClass="metal"),
        entry("assistBlade", 1, "Slash", "modular"),
        entry("assistBlade", 2, "Wheel", "modular"),
        entry("overBlade", 1, "Break", "modular"),
    ]
    layouts = [
        {"blade": 1, "ratchet": 1, "bit": 1},
        {"blade": 2, "bit": 2},
        {"blade": 3, "lockChip": 1, "assistBlade": 1, "ratchet": 2, "bit": 3},
        {"blade": 4, "lockChip": 1, "overBlade": 1, "assistBlade": 2, "ratchet": 3, "bit": 1},
    ]
    first = snapshot["events"][0]
    template = first["observations"][0]
    first["observations"] = [
        {**template, "source_row_id": str(i), "parts": layout}
        for i, layout in enumerate(layouts, 1)
    ]
    second = deepcopy(first)
    second.update(local_id="assembly-second", wbo_event_id=101)
    second["observations"] = [deepcopy(first["observations"][-1])]
    snapshot["events"].append(second)
    return snapshot


@pytest.fixture
def broad_snapshot(snapshot):
    """Synthetic broad inventory with four mutually compatible reported builds."""
    snapshot["parts"] = [
        {
            "kind": kind,
            "external_id": number,
            "name": f"Test {kind} {number}",
            "raw": {"Name": f"Test {kind} {number}", "Lifecycle": "available"},
        }
        for kind in ("blade", "ratchet", "bit")
        for number in range(1, 19)
    ]
    template = snapshot["events"][0]["observations"][0]
    snapshot["events"][0]["observations"] = [
        {
            **template,
            "source_row_id": str(number),
            "parts": {kind: number for kind in ("blade", "ratchet", "bit")},
        }
        for number in range(1, 5)
    ]
    return snapshot


@pytest.fixture
def snapshot():
    # Deliberately fabricated test-only data, never installed into the application.
    return {
        "schema_version": 1,
        "source": "wbo",
        "captured_at": "2026-12-13T12:00:00Z",
        "verification_note": "Synthetic isolated fixture, not real tournament evidence.",
        "reuse_basis": "Synthetic test data authored locally, no external records.",
        "synthetic": True,
        "parts": [
            {"kind": kind, "external_id": number, "name": f"Test {kind} {number}"}
            for kind in ("blade", "ratchet", "bit")
            for number in range(1, 4)
        ],
        "events": [
            {
                "local_id": "fixture-event-1",
                "wbo_event_id": 100,
                "title": "Synthetic event — not real evidence",
                "occurred_at": "2026-12-01T12:00:00Z",
                "source_url": "https://worldbeyblade.org/Thread-synthetic-fixture",
                "format_code": 10,
                "first_battle_type": 1,
                "finals_battle_type": 1,
                "configuration_source_url": "https://worldbeyblade.org/Thread-synthetic-fixture",
                "combo_status": "available",
                "observations": [
                    {
                        "source_row_id": "1",
                        "placement": 1,
                        "first": True,
                        "finals": True,
                        "parts": {"blade": 1, "ratchet": 1, "bit": 1},
                    }
                ],
            }
        ],
    }
