import os
import uuid

import pytest
from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base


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
    yield sessionmaker(engine, expire_on_commit=False)
    engine.dispose()
    if schema:
        with admin.begin() as conn:
            conn.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        admin.dispose()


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
