from fastapi.testclient import TestClient

from app.accounts import COOKIE, password_hash
from app.db import LocalAccount, PartRecord
from app.main import create_app

ORIGIN = "https://testserver"
HEADERS = {"origin": ORIGIN, "x-deck-scout": "account"}
URL = "/api/account/"
PASSWORD = "synthetic test password"


def test_private_inventory_csrf_versions_and_throttle(factory):
    with factory.begin() as session:
        hashed = password_hash(PASSWORD)
        session.add_all(
            [
                LocalAccount(username="alice", password_hash=hashed),
                LocalAccount(username="bob", password_hash=hashed),
                PartRecord(
                    id=1, kind="blade", name="Fixture blade", normalized_name="fixtureblade"
                ),
            ]
        )
    app = create_app(factory)
    alice = TestClient(app, base_url=ORIGIN, client=("127.0.0.1", 4001))
    bob = TestClient(app, base_url=ORIGIN, client=("127.0.0.2", 4002))
    credentials = {"username": "alice", "password": PASSWORD}
    assert alice.get(URL + "inventory").status_code == 401
    assert alice.post(URL + "login", json=credentials).status_code == 403
    login = alice.post(URL + "login", headers=HEADERS, json=credentials)
    assert login.status_code == 200
    assert all(
        flag in login.headers["Set-Cookie"] for flag in ("Secure", "HttpOnly", "SameSite=strict")
    )
    assert login.headers["Cache-Control"] == "no-store"
    token = alice.cookies[COOKIE]
    auth = {**HEADERS, "x-csrf-token": login.json()["csrf_token"]}
    items = [
        {"part_id": 1, "kind": "blade", "name": "Fixture blade", "quantity": 3},
        {"kind": "bit", "name": "Unlisted fixture", "quantity": 2},
    ]
    body = {"version": 0, "rows": items}
    assert alice.put(URL + "inventory", headers=HEADERS, json=body).status_code == 403
    cross_site = {**auth, "origin": "https://other.test"}
    assert alice.put(URL + "inventory", headers=cross_site, json=body).status_code == 403
    saved = alice.put(URL + "inventory", headers=auth, json=body)
    assert saved.status_code == 200
    assert [row["version"] for row in saved.json()["rows"]] == [1, 1]
    assert alice.put(URL + "inventory", headers=auth, json=body).status_code == 409
    items[0]["quantity"] = 4
    saved = alice.put(URL + "inventory", headers=auth, json={"version": 1, "rows": items})
    assert [row["version"] for row in saved.json()["rows"]] == [2, 1]

    assert (
        bob.post(
            URL + "login",
            headers=HEADERS,
            json={
                **credentials,
                "username": "bob",
            },
        ).status_code
        == 200
    )
    assert bob.get(URL + "inventory").json() == {"username": "bob", "version": 0, "rows": []}
    assert bob.put(URL + "inventory", headers=auth, json=body).status_code == 403
    assert alice.post(URL + "logout", headers=HEADERS).status_code == 403
    assert alice.post(URL + "logout", headers=auth).status_code == 204
    assert alice.get(URL + "inventory", headers={"Cookie": f"{COOKIE}={token}"}).status_code == 401

    for _ in range(4):  # the successful attempt also counts
        assert (
            alice.post(
                URL + "login",
                headers=HEADERS,
                json={
                    **credentials,
                    "password": "wrong",
                },
            ).status_code
            == 401
        )
    limited = alice.post(URL + "login", headers=HEADERS, json=credentials)
    assert limited.status_code == 429
    assert limited.headers["Retry-After"] == "60"
