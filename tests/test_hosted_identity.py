"""Exercise the identity API with synthetic claims and no production authentication route."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import event, select, update

from app.db import HostedOwner, HostedProject, LocalAccount
from app.hosted_identity import resolve_hosted_owner
from scripts.hosted_session_admin import open_registration, set_registration_paused

PROJECT = "fixture-project"
OTHER = "another-project"
pytestmark = pytest.mark.parametrize("factory", ["postgres"], indirect=True)


def request_owner(factory, uid, *, project=PROJECT, configured=PROJECT):
    # Only the test supplies verified claims. The request never supplies an owner ID.
    app = FastAPI()

    @app.post("/test-owner")
    def owner():
        with factory.begin() as session:
            return resolve_hosted_owner(
                session, configured_project=configured, project_id=project, uid=uid
            )

    return TestClient(app).post("/test-owner")


def test_private_acceptance_and_lan_isolation(factory):
    assert request_owner(factory, "owner").status_code == 403
    with factory.begin() as session:
        session.add(HostedProject(project_id=PROJECT))
        session.add(LocalAccount(username="owner", password_hash="fixture", inventory_version=4))
    assert request_owner(factory, "owner").status_code == 403
    with factory.begin() as session:
        assert session.scalar(select(HostedOwner)) is None
        approved = HostedOwner(project_id=PROJECT, uid="owner", accepted=True)
        session.add(approved)
    assert request_owner(factory, "owner").json() == str(approved.id)
    for uid in ("Owner", "owner ", "other", "", "x" * 129, "bad\x00uid"):
        assert request_owner(factory, uid).status_code == 403
    with factory() as session:
        assert session.scalars(select(HostedOwner.id)).all() == [approved.id]
        assert session.scalar(select(LocalAccount)).inventory_version == 4


def test_open_registration_and_operator_suspension(factory):
    with factory.begin() as session:
        open_registration(session, project_id=PROJECT)
        open_registration(session, project_id=OTHER)
    assert request_owner(factory, "owner", project=OTHER).status_code == 403
    first = request_owner(factory, "owner")
    assert first.status_code == 200
    assert request_owner(factory, "owner").json() == first.json()
    second = request_owner(factory, "Owner")
    other = request_owner(factory, "owner", project=OTHER, configured=OTHER)
    assert second.status_code == other.status_code == 200
    assert len({first.json(), second.json(), other.json()}) == 3

    with factory.begin() as session:
        session.execute(
            update(HostedOwner)
            .where(HostedOwner.project_id == PROJECT, HostedOwner.uid == "owner")
            .values(accepted=True, suspended=True)
        )
    assert request_owner(factory, "owner").status_code == 403
    assert request_owner(factory, "Owner").json() == second.json()
    assert request_owner(factory, "owner", project=OTHER, configured=OTHER).json() == other.json()
    with factory.begin() as session:
        session.execute(update(HostedProject).values(registration_open=False))
        session.execute(update(HostedOwner).values(suspended=False))
    assert request_owner(factory, "owner").json() == first.json()
    assert request_owner(factory, "Owner").status_code == 403
    assert request_owner(factory, "new").status_code == 403


def test_launch_repeat_respects_pause_and_existing_inventory(factory):
    with factory.begin() as session:
        open_registration(session, project_id=PROJECT)
    first = request_owner(factory, "owner").json()
    with factory.begin() as session:
        session.execute(update(HostedOwner).values(inventory_version=3))
        open_registration(session, project_id=PROJECT)
        set_registration_paused(session, project_id=PROJECT, paused=True)
    with pytest.raises(ValueError, match="paused"), factory.begin() as session:
        open_registration(session, project_id=PROJECT)
    assert request_owner(factory, "owner").json() == first
    assert request_owner(factory, "new").status_code == 403
    with factory() as session:
        assert session.scalars(select(HostedOwner)).one().inventory_version == 3


def test_concurrent_registration_returns_one_owner(factory):
    with factory.begin() as session:
        session.add(HostedProject(project_id=PROJECT, registration_open=True))

    # Force both transactions past the initial lookup before either inserts.
    barrier = Barrier(2, timeout=10)
    engine = factory.kw["bind"]

    def synchronize(conn, cursor, statement, parameters, context, executemany):
        if statement.startswith("INSERT INTO hosted_owners"):
            barrier.wait()

    event.listen(engine, "before_cursor_execute", synchronize)
    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            responses = list(pool.map(lambda uid: request_owner(factory, uid), ["same", "same"]))
    finally:
        event.remove(engine, "before_cursor_execute", synchronize)
    with factory() as session:
        owner = session.scalars(select(HostedOwner)).one()
        for response in responses:
            assert response.status_code == 200
            assert response.json() == str(owner.id)
