"""Hosted session HTTP checks against synthetic identities and isolated PostgreSQL."""

import json
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from pathlib import Path
from time import time

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.db import (
    HostedDeletion,
    HostedOwner,
    HostedProject,
    HostedSession,
    HostedSignInApproval,
    utcnow,
)
from app.hosted import create_hosted_app
from app.hosted_sessions import COOKIE, LOGIN_COOKIE, token_hash
from app.hosted_traffic import LIMITS
from scripts.hosted_session_admin import (
    issue_sign_in_approval,
    revoke_all,
    set_registration_paused,
    withdraw_sign_in_approval,
)

PROJECT = "deck-scout-fixture"
SESSION = "/api/account/session"
CSRF = "/api/account/csrf"
LOGOUT = "/api/account/logout"
HEADERS = {"origin": "https://deck-scout.example"}
pytestmark = pytest.mark.parametrize("factory", ["postgres"], indirect=True)


@pytest.fixture
def client(factory, hosted_environment, monkeypatch):
    with factory.begin() as session:
        session.add(HostedProject(project_id=PROJECT, registration_open=True))
    monkeypatch.setattr("app.hosted.create_hosted_engine", lambda url: factory.kw["bind"])
    with TestClient(create_hosted_app(), base_url=hosted_environment) as client:
        yield client


def claims(uid):
    now = int(time())
    return {
        "aud": PROJECT,
        "iss": f"https://securetoken.google.com/{PROJECT}",
        "uid": uid,
        "sub": uid,
        "auth_time": now - 10,
        "iat": now - 5,
        "exp": now + 3600,
        "firebase": {"sign_in_provider": "google.com"},
    }


def approval(client, uid):
    with Session(client.app.state.database_engine) as session, session.begin():
        return issue_sign_in_approval(session, project_id=PROJECT, uid=uid)


def exchange(client, token, uid=None):
    challenge = client.post(CSRF, headers=HEADERS, json={"code": approval(client, uid or token)})
    assert challenge.status_code == 200
    assert challenge.headers["cache-control"] == "no-store"
    return client.post(
        SESSION,
        headers={**HEADERS, "x-csrf-token": challenge.json()["csrf_token"]},
        json={"id_token": token},
    )


def test_admin_verifier_integration(client, factory, monkeypatch):
    # Exercise the full rejection matrix within one synthetic minute.
    monkeypatch.setitem(LIMITS, "exchange", (20, 20))
    monkeypatch.setitem(LIMITS, "approval", (20, 20))
    pytest.importorskip("firebase_admin")
    import jwt
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from firebase_admin import auth

    # Only the certificate and account lookup are synthetic. Admin verifies the signed JWT.
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    path = Path(os.environ["FIREBASE_ADMIN_CREDENTIALS_FILE"])
    account = json.loads(path.read_text())
    account["token_uri"] = "https://oauth2.example.test/token"
    account["private_key"] = key.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
    ).decode()
    path.write_text(json.dumps(account))
    public = key.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    monkeypatch.setattr("google.oauth2.id_token._fetch_certs", lambda *args: {"fixture": public})
    now = int(time())
    record = {"localId": "owner", "validSince": now - 100}
    monkeypatch.setattr(auth.Client, "get_user", lambda self, uid: auth.UserRecord(record))
    monkeypatch.setattr("requests.Session.request", lambda *args, **kwargs: pytest.fail("network"))

    def signed(**changes):
        payload = claims("owner")
        payload.update(changes)
        return jwt.encode(payload, key, algorithm="RS256", headers={"kid": "fixture"})

    forged = jwt.encode(
        claims("owner"),
        rsa.generate_private_key(public_exponent=65537, key_size=2048),
        algorithm="RS256",
        headers={"kid": "fixture"},
    )
    for token in (
        forged,
        signed(aud="wrong-project"),
        signed(iss="https://securetoken.google.com/wrong-project"),
        signed(exp=now - 1),
        signed(auth_time=now - 301),
        signed(auth_time=now + 60),
        signed(auth_time=None),
        signed(firebase={"sign_in_provider": "password"}),
        signed(firebase={"sign_in_provider": "google.com", "tenant": "other"}),
        "malformed",
    ):
        result = exchange(client, token, "owner")
        assert result.status_code == 401
        assert token not in result.text
        assert COOKIE not in client.cookies
    record["validSince"] = now + 60
    assert exchange(client, signed(), "owner").status_code == 401
    record.update(validSince=now - 100, disabled=True)
    assert exchange(client, signed(), "owner").status_code == 401
    with factory() as session:
        assert session.scalar(select(HostedOwner)) is None
        assert session.scalar(select(HostedSession)) is None
    record["disabled"] = False
    monkeypatch.setenv("FIREBASE_AUTH_EMULATOR_HOST", "127.0.0.1:9099")
    assert exchange(client, signed(), "owner").status_code == 503
    monkeypatch.delenv("FIREBASE_AUTH_EMULATOR_HOST")
    assert exchange(client, signed(), "owner").status_code == 200
    assert client.get(SESSION).status_code == 200


def test_approval_required_before_firebase(client, factory):
    client.app.state.verify_id_token = lambda token: pytest.fail("Unexpected Firebase verification")
    assert client.post(CSRF, headers=HEADERS).status_code == 422
    assert client.post(CSRF, headers=HEADERS, json={"code": "x" * 43}).status_code == 403
    assert LOGIN_COOKIE not in client.cookies
    code = approval(client, "owner")
    with factory.begin() as session:
        session.execute(
            update(HostedSignInApproval).values(expires_at=utcnow() - timedelta(seconds=1))
        )
    assert client.post(CSRF, headers=HEADERS, json={"code": code}).status_code == 403
    client.cookies.set(LOGIN_COOKIE, "forged")
    headers = {**HEADERS, "x-csrf-token": "forged"}
    assert client.post(SESSION, headers=headers, json={"id_token": "owner"}).status_code == 403
    client.app.state.verify_id_token = claims
    assert exchange(client, "other", "owner").status_code == 403
    assert COOKIE not in client.cookies
    with factory() as session:
        assert session.scalar(select(HostedOwner)) is None
        assert session.scalar(select(HostedSession)) is None


def test_concurrent_approval_requests(client):
    code = approval(client, "owner")

    def redeem():
        return client.post(CSRF, headers=HEADERS, json={"code": code}).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        attempts = [pool.submit(redeem) for _ in range(2)]
    assert sorted(attempt.result() for attempt in attempts) == [200, 403]


def test_single_use_approval_and_withdrawal(client, factory):
    code = approval(client, "owner")
    challenge = client.post(CSRF, headers=HEADERS, json={"code": code})
    assert challenge.status_code == 200
    assert client.post(CSRF, headers=HEADERS, json={"code": code}).status_code == 403
    nonce = challenge.json()["csrf_token"]
    headers = {**HEADERS, "x-csrf-token": nonce}

    def withdraw(uid):
        with factory.begin() as session:
            withdraw_sign_in_approval(session, project_id=PROJECT, uid=uid)
        return claims(uid)

    client.app.state.verify_id_token = withdraw
    assert client.post(SESSION, headers=headers, json={"id_token": "owner"}).status_code == 403
    client.app.state.verify_id_token = lambda token: pytest.fail("Replayed challenge")
    assert client.post(SESSION, headers=headers, json={"id_token": "owner"}).status_code == 403
    with factory() as session:
        assert session.scalar(select(HostedOwner)) is None
    client.app.state.verify_id_token = claims
    devices = []
    for _ in range(2):
        client.cookies.clear()
        assert exchange(client, "owner").status_code == 200
        devices.append(client.cookies[COOKIE])
    outstanding = approval(client, "owner")
    withdraw("owner")
    assert client.post(CSRF, headers=HEADERS, json={"code": outstanding}).status_code == 403
    for token in devices:
        client.cookies.clear()
        client.cookies.set(COOKIE, token)
        assert client.get(SESSION).status_code == 401
    assert exchange(client, "owner").status_code == 403


def test_origin_and_pre_login_csrf_before_verification(client, monkeypatch):
    def unexpected(token):
        pytest.fail("Invalid request reached Admin")

    monkeypatch.setattr(client.app.state, "verify_id_token", unexpected)
    for headers in ({}, {"origin": "https://other.example"}, {"origin": "null"}):
        assert client.post(CSRF, headers=headers).status_code == 403
    assert client.post(SESSION, headers=HEADERS, json={"id_token": "test"}).status_code == 403
    challenge = client.post(CSRF, headers=HEADERS, json={"code": approval(client, "test")})
    nonce = challenge.json()["csrf_token"]
    assert LOGIN_COOKIE in client.cookies
    assert "HttpOnly" in challenge.headers["set-cookie"]
    for headers in (
        HEADERS,
        {**HEADERS, "x-csrf-token": "wrong"},
        {"x-csrf-token": nonce},
        {"origin": "http://deck-scout.example", "x-csrf-token": nonce},
    ):
        assert client.post(SESSION, headers=headers, json={"id_token": "test"}).status_code == 403
    good = {**HEADERS, "x-csrf-token": nonce}
    duplicate = client.post(
        SESSION, headers=[*good.items(), ("origin", HEADERS["origin"])], json={"id_token": "test"}
    )
    assert duplicate.status_code == 403
    assert (
        client.post(SESSION, headers=good, json={"id_token": "test", "uid": "x"}).status_code == 422
    )
    assert client.post(SESSION, headers=good, json={"id_token": "x" * 17_000}).status_code == 413
    client.cookies.clear()
    assert client.post(SESSION, headers=good, json={"id_token": "test"}).status_code == 403


def test_cookie_rotation_logout_and_expiry(client, factory, monkeypatch):
    monkeypatch.setattr(client.app.state, "verify_id_token", claims)
    first = exchange(client, "owner")
    assert first.status_code == 200
    cookie = next(
        value for value in first.headers.get_list("set-cookie") if value.startswith(COOKIE)
    )
    for flag in ("Secure", "HttpOnly", "Path=/", "SameSite=strict", "Max-Age=604800"):
        assert flag.lower() in cookie.lower()
    assert "domain=" not in cookie.lower()
    assert LOGIN_COOKIE not in client.cookies
    token = client.cookies[COOKIE]
    assert token not in first.text
    assert first.headers["cache-control"] == "no-store"
    with factory() as session:
        device = session.scalars(select(HostedSession)).one()
        assert device.token_hash == token_hash(token)
    assert client.get(SESSION).json() == first.json()
    csrf = first.json()["csrf_token"]
    for headers in (HEADERS, {"x-csrf-token": csrf}, {**HEADERS, "x-csrf-token": "wrong"}):
        assert client.post(LOGOUT, headers=headers).status_code == 403
    assert client.get(SESSION).status_code == 200
    second = exchange(client, "other")
    assert client.cookies[COOKIE] != token
    assert second.json() != first.json()
    assert client.post(LOGOUT, headers={**HEADERS, "x-csrf-token": csrf}).status_code == 403
    with factory() as session:
        assert session.get(HostedSession, token_hash(token)) is None
    current = client.cookies[COOKIE]
    logout = client.post(LOGOUT, headers={**HEADERS, "x-csrf-token": second.json()["csrf_token"]})
    assert logout.status_code == 204
    assert COOKIE not in client.cookies
    client.cookies.set(COOKIE, current)
    assert client.get(SESSION).status_code == 401
    client.cookies.clear()
    assert exchange(client, "owner").status_code == 200
    with factory.begin() as session:
        session.execute(update(HostedSession).values(expires_at=utcnow() - timedelta(seconds=1)))
    assert client.get(SESSION).status_code == 401


def test_exchange_limit_before_firebase(client, monkeypatch):
    monkeypatch.setitem(LIMITS, "exchange", (1, 2))
    monkeypatch.setattr("app.hosted_traffic.database_seconds", lambda session: 1205)
    client.app.state.verify_id_token = claims
    assert exchange(client, "existing").status_code == 200
    client.app.state.verify_id_token = lambda uid: pytest.fail("Firebase called after limit")
    response = exchange(client, "new")
    assert response.status_code == 429
    assert response.headers["retry-after"] == "55"
    assert response.headers["cache-control"] == "no-store"
    assert client.get(SESSION).status_code == 200


def test_pause_only_new_registrations(client, factory):
    client.app.state.verify_id_token = claims
    assert exchange(client, "existing").status_code == 200
    with factory.begin() as session:
        with pytest.raises(ValueError):
            set_registration_paused(session, project_id="missing-project", paused=True)
        set_registration_paused(session, project_id=PROJECT, paused=True)
    assert client.get(SESSION).status_code == 200
    assert exchange(client, "new").status_code == 403
    assert exchange(client, "existing").status_code == 200
    with factory.begin() as session:
        assert session.scalars(select(HostedOwner.uid)).all() == ["existing"]
        set_registration_paused(session, project_id=PROJECT, paused=False)
    assert exchange(client, "new").status_code == 200


def test_account_export_and_deletion(client, factory):
    client.app.state.verify_id_token = claims
    export = "/api/account/export"
    assert client.get(export).status_code == 401
    assert client.delete("/api/account", headers=HEADERS).status_code == 401
    devices = []
    for uid in ("other", "owner", "owner"):
        client.cookies.clear()
        login = exchange(client, uid).json()
        headers = {
            **HEADERS,
            "x-account-id": login["username"],
            "x-csrf-token": login["csrf_token"],
        }
        devices.append((client.cookies[COOKIE], headers))
    other, first, second = devices
    assert client.get(export, headers=other[1]).status_code == 409
    inventory = {
        "version": 0,
        "rows": [{"kind": "bit", "name": "Unknown", "part_id": None, "quantity": 4}],
    }
    saved = client.put("/api/account/inventory", headers=headers, json=inventory).json()
    response = client.get(export, headers=headers)
    assert response.headers["cache-control"] == "no-store"
    data = response.json()
    assert data["account_id"] == headers["x-account-id"]
    assert data["firebase_uid"] == "owner"
    assert data["inventory"] == {"version": 1, "rows": saved["rows"]}
    assert len(data["session_expirations"]) == 2
    for token, device_headers in devices:
        assert token not in response.text
        assert device_headers["x-csrf-token"] not in response.text
    for key, status in (("x-account-id", 409), ("origin", 403), ("x-csrf-token", 403)):
        assert client.delete("/api/account", headers={**headers, key: "bad"}).status_code == status
    response = client.delete("/api/account", headers=headers)
    assert response.status_code == 204
    assert COOKIE not in client.cookies
    for token, device_headers in (first, second):
        client.cookies.clear()
        client.cookies.set(COOKIE, token)
        assert client.get(SESSION).status_code == 401
        assert client.get(export, headers=device_headers).status_code == 401
        assert client.delete("/api/account", headers=device_headers).status_code == 401
    client.cookies.clear()
    client.cookies.set(COOKIE, other[0])
    assert client.get(export, headers=other[1]).json()["firebase_uid"] == "other"
    with factory() as session:
        assert session.scalars(select(HostedOwner.uid)).all() == ["other"]
        assert len(session.scalars(select(HostedSession)).all()) == 1
        assert [str(id_) for id_ in session.scalars(select(HostedDeletion.owner_id))] == [
            data["account_id"]
        ]
    client.cookies.clear()
    assert exchange(client, "owner").json()["username"] != data["account_id"]
    assert client.get(SESSION).status_code == 200


def test_suspension_membership_and_operator_revoke_all(client, factory, monkeypatch):
    monkeypatch.setattr(client.app.state, "verify_id_token", claims)
    devices = []
    for uid in ("owner", "owner", "other"):
        client.cookies.clear()
        assert exchange(client, uid).status_code == 200
        devices.append(client.cookies[COOKIE])
    assert len(set(devices)) == 3
    with factory.begin() as session:
        session.execute(
            update(HostedOwner).where(HostedOwner.uid == "other").values(suspended=True)
        )
    assert client.get(SESSION).status_code == 401
    assert exchange(client, "other").status_code == 403
    with factory.begin() as session:
        session.execute(update(HostedOwner).values(suspended=False))
        session.execute(update(HostedProject).values(registration_open=False))
    assert client.get(SESSION).status_code == 401
    assert exchange(client, "new").status_code == 403
    with factory.begin() as session:
        session.execute(update(HostedProject).values(registration_open=True))
        with pytest.raises(ValueError, match="not found"):
            revoke_all(session, project_id="other-project", uid="owner")
        assert revoke_all(session, project_id=PROJECT, uid="owner") == 2
        assert revoke_all(session, project_id=PROJECT, uid="owner") == 0
    assert client.get(SESSION).status_code == 200
    for token in devices[:2]:
        client.cookies.clear()
        client.cookies.set(COOKIE, token)
        assert client.get(SESSION).status_code == 401
