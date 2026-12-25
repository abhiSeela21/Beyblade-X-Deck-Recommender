"""Shared quotas and the optimizer across independent hosted apps."""

from concurrent.futures import ThreadPoolExecutor
from threading import Event

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.db import HostedTraffic
from app.hosted import create_hosted_app
from app.hosted_guest import build_recommendations
from app.hosted_traffic import LIMITS

pytestmark = pytest.mark.parametrize("factory", ["postgres"], indirect=True)
CSV = "/api/guest/csv-preview"
BUILD = "/api/guest/recommendations"


@pytest.fixture
def workers(guest_app, hosted_environment, monkeypatch):
    monkeypatch.setattr("app.hosted_traffic.database_seconds", lambda session: 1205)
    options = {"base_url": hosted_environment, "headers": {"origin": hosted_environment}}
    with (
        TestClient(guest_app, client=("192.0.2.10", 1000), **options) as first,
        TestClient(create_hosted_app(), client=("192.0.2.10", 2000), **options) as second,
    ):
        yield first, second


def test_shared_window_and_recovery(workers, factory, monkeypatch):
    first, second = workers
    monkeypatch.setitem(LIMITS, "csv", (2, 3))

    def preview(client, address):
        return client.post(
            CSV,
            headers={"x-forwarded-for": address, "x-forwarded-proto": "https"},
            json={"csv_text": "Item,Type,Qty\nFirst blade,Blade,1"},
        )

    assert preview(first, "198.51.100.1").status_code == 200
    assert preview(second, "198.51.100.2").status_code == 200
    rejected = preview(second, "198.51.100.3")
    assert rejected.status_code == 429
    assert rejected.headers["retry-after"] == "55"
    assert rejected.headers["cache-control"] == "no-store"
    assert first.get("/api/meta/blades").status_code == 200
    assert first.get("/api/guest/parts").status_code == 200
    with factory() as session:
        counter = session.scalars(select(HostedTraffic)).one()
        assert counter.requests == 2
        assert "192.0.2.10" not in counter.visitor
    monkeypatch.setattr("app.hosted_traffic.database_seconds", lambda session: 1260)
    assert preview(second, "198.51.100.3").status_code == 200
    with factory() as session:
        assert session.scalars(select(HostedTraffic)).one().requests == 1


def test_trusted_ingress_and_service_limit(workers, monkeypatch):
    first, second = workers
    monkeypatch.setitem(LIMITS, "recommendations", (1, 2))
    monkeypatch.setenv("DECK_SCOUT_TRUSTED_PROXIES", "192.0.2.10/32")
    with TestClient(
        create_hosted_app(),
        base_url=str(first.base_url),
        client=("192.0.2.10", 80),
        headers={"origin": str(first.base_url).rstrip("/"), "x-forwarded-proto": "https"},
    ) as proxy:

        def build(ip, path=BUILD):
            return proxy.post(path, headers={"x-forwarded-for": ip}, json={"inventory": []})

        assert build("invalid").status_code == 400
        assert proxy.post(BUILD, json={"inventory": []}).status_code == 400
        assert build("198.51.100.10").status_code == 200
        assert build("198.51.100.10, 192.0.2.8", BUILD + "/explain").status_code == 429
        assert build("198.51.100.11").status_code == 200
        assert build("198.51.100.12").status_code == 429
        assert second.get("/api/meta/combos?part_id=1").status_code == 200


def test_optimizer_single_flight_and_release(workers, monkeypatch):
    first, second = workers
    started, finish = Event(), Event()

    def held(*args, **kwargs):
        started.set()
        assert finish.wait(10)
        return build_recommendations(*args, **kwargs)

    monkeypatch.setattr("app.hosted_guest.build_recommendations", held)
    with ThreadPoolExecutor(max_workers=1) as pool:
        result = pool.submit(first.post, BUILD, json={"inventory": []})
        try:
            assert started.wait(10)
            rejected = second.post(BUILD + "/explain", json={"inventory": []})
            assert rejected.status_code == 429
            assert rejected.headers["retry-after"] == "3"
            assert second.get("/api/meta/blades").status_code == 200
        finally:
            finish.set()
        assert result.result().status_code == 200
    assert second.post(BUILD, json={"inventory": []}).status_code == 200
