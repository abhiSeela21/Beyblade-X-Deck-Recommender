"""Hosted inventory isolation and optimistic concurrency with synthetic owners."""

from time import time

from fastapi.testclient import TestClient

from app.db import HostedProject, PartRecord


def test_hosted_inventory_versions_and_owner_isolation(guest_app, factory, hosted_environment):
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
        assert (
            client.patch(
                f"/api/account/inventory/{part_id}",
                headers=a,
                json={"row_version": 1, "quantity": 3},
            ).status_code
            == 409
        )
