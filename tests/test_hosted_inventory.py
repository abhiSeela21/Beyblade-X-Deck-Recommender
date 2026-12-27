"""Hosted inventory isolation and optimistic concurrency with synthetic owners."""

from time import time

from fastapi.testclient import TestClient

from app.db import Alias, HostedProject, PartRecord
from app.hosted_traffic import LIMITS


def test_hosted_inventory_versions_and_owner_isolation(
    guest_app, factory, hosted_environment, monkeypatch
):
    postgres = factory.kw["bind"].dialect.name == "postgresql"
    if postgres:
        monkeypatch.setattr("app.hosted_traffic.database_seconds", lambda session: 1205)
    else:
        # SQLite exercises the inventory contract without PostgreSQL advisory locks.
        monkeypatch.setattr("app.hosted_traffic.charge", lambda *args: None)
    with factory.begin() as session:
        session.add(HostedProject(project_id="deck-scout-fixture", registration_open=True))
    with factory() as session:
        part = session.query(PartRecord).first()
        part_id = part.id
    with TestClient(guest_app, base_url=hosted_environment) as client:

        def verify(uid):
            now = int(time())
            return {
                "aud": "deck-scout-fixture",
                "iss": "https://securetoken.google.com/deck-scout-fixture",
                "uid": uid,
                "sub": uid,
                "auth_time": now,
                "iat": now,
                "exp": now + 3600,
                "firebase": {"sign_in_provider": "google.com"},
            }

        client.app.state.verify_id_token = verify
        origin = {"origin": hosted_environment}

        def sign_in(uid):
            nonce = client.post("/api/account/csrf", headers=origin).json()["csrf_token"]
            response = client.post(
                "/api/account/session",
                headers={**origin, "x-csrf-token": nonce},
                json={"id_token": uid},
            )
            assert response.status_code == 200
            identity = response.json()
            return {
                **origin,
                "x-csrf-token": identity["csrf_token"],
                "x-account-id": identity["username"],
            }

        assert client.get("/api/account/inventory").status_code == 401
        export = "/api/account/inventory/export"
        preview = "/api/account/inventory/preview"
        assert client.get(export).status_code == 401
        backup = {"format": "deck-scout-account-inventory", "version": 1, "rows": []}
        assert client.post(preview, headers=origin, json=backup).status_code == 401
        a = sign_in("synthetic-a")
        for key in ("origin", "x-csrf-token"):
            assert (
                client.put(
                    "/api/account/inventory",
                    headers={**a, key: "wrong"},
                    json={"version": 0, "rows": []},
                ).status_code
                == 403
            )
        assert (
            client.get("/api/account/inventory", headers=a).headers["cache-control"] == "no-store"
        )
        first = client.patch(
            f"/api/account/inventory/{part_id}", headers=a, json={"row_version": 0, "quantity": 2}
        )
        assert first.status_code == 200
        assert first.json()["rows"][0]["quantity"] == 2
        saved = client.get(export, headers=a)
        assert saved.headers["cache-control"] == "no-store"
        row = saved.json()["rows"][0]
        assert set(row) == {"kind", "name", "quantity", "unresolved"}
        assert row["quantity"] == 2
        assert client.post(preview, headers=origin, json=backup).status_code == 403
        for invalid in ({"part_id": part_id}, {"quantity": True}, {"name": " "}, {"quantity": 100}):
            payload = {**backup, "rows": [{**row, **invalid}]}
            assert client.post(preview, headers=a, json=payload).status_code == 422
        with factory.begin() as session:
            parts = session.query(PartRecord).filter_by(kind=row["kind"]).all()
            for part in parts[:2]:
                session.add(Alias(kind=part.kind, normalized_name="shared", part_id=part.id))
        rows = [
            row,
            {**row, "name": "Shared"},
            {**row, "name": "Missing"},
            {**row, "unresolved": True},
        ]
        result = client.post(preview, headers=a, json={**backup, "rows": rows}).json()
        assert result["version"] == 1
        assert [r["part_id"] for r in result["rows"]] == [part_id, None, None, None]
        duplicate = client.post(preview, headers=a, json={**backup, "rows": [row, row]})
        assert all(r["part_id"] is None for r in duplicate.json()["rows"])
        assert client.get("/api/account/inventory", headers=a).json() == first.json()
        conflict = client.patch(
            f"/api/account/inventory/{part_id}", headers=a, json={"row_version": 0, "quantity": 3}
        )
        assert conflict.status_code == 409
        assert conflict.json()["current_quantity"] == 2
        assert (
            client.put(
                "/api/account/inventory", headers=a, json={"version": 0, "rows": []}
            ).status_code
            == 409
        )
        b = sign_in("synthetic-b")
        assert client.get(export, headers=a).status_code == 409
        assert client.get(export, headers=b).json()["rows"] == []
        assert client.get("/api/account/inventory", headers=a).status_code == 409
        assert client.get("/api/account/inventory", headers=b).json()["rows"] == []
        a = sign_in("synthetic-a")
        assert client.get("/api/account/inventory", headers=a).json()["rows"][0]["quantity"] == 2
        assert (
            client.put(
                "/api/account/inventory", headers=a, json={"version": 1, "rows": []}
            ).status_code
            == 200
        )
        assert client.get(export, headers=a).json()["rows"] == []
        if postgres:
            monkeypatch.setitem(LIMITS, "backup", (1, 1))
            for response in (
                client.get(export, headers=a),
                client.post(preview, headers=a, json=backup),
            ):
                assert response.status_code == 429
                assert response.headers["cache-control"] == "no-store"
            assert client.get("/api/account/inventory", headers=a).status_code == 200
        assert (
            client.patch(
                f"/api/account/inventory/{part_id}",
                headers=a,
                json={"row_version": 1, "quantity": 3},
            ).status_code
            == 409
        )

        # The individual writes fit, but expanding the inventory must never
        # leave an export that exceeds the transfer limit.
        monkeypatch.setattr("app.hosted_inventory.INVENTORY_LIMIT", 150)
        inventory = "/api/account/inventory"
        unresolved = {"kind": "bit", "name": "日" * 10, "quantity": 1}
        accepted = client.put(inventory, headers=a, json={"version": 2, "rows": [unresolved]})
        assert accepted.status_code == 200
        rejected = client.patch(
            f"{inventory}/{part_id}", headers=a, json={"row_version": 2, "quantity": 1}
        )
        assert rejected.status_code == 422
        assert client.get(inventory, headers=a).json() == accepted.json()
