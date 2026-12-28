"""Exercise a candidate write and a pinned previous app against the same database."""

import io
import sys
import tarfile
from contextlib import contextmanager
from pathlib import Path
from time import time
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from app import hosted
from scripts.recovery_store import RecoveryStore
from scripts.rehearsal_commands import run
from scripts.rehearse_hosted_postgres import RUNTIME, database_url, require

ORIGIN = "https://deck-scout.example"
PROJECT = "fixture-project"
PREVIOUS = "43ee24c1abbeca32be30fa1d9f3f01cfdd788094"
INVENTORY = "/api/account/inventory"


def claims(uid):
    now = int(time())
    return {
        "aud": PROJECT,
        "iss": f"https://securetoken.google.com/{PROJECT}",
        "uid": uid,
        "sub": uid,
        "auth_time": now,
        "iat": now,
        "exp": now + 3600,
        "firebase": {"sign_in_provider": "google.com"},
    }


@contextmanager
def client(socket, database):
    url = database_url(socket, database, RUNTIME)
    settings = hosted.HostedSettings(ORIGIN, str(url), PROJECT, Path("unused"), "help@example.test")
    with (
        patch.object(hosted.HostedSettings, "from_environment", return_value=settings),
        patch.object(hosted, "create_hosted_engine", return_value=create_engine(url)),
    ):
        with TestClient(hosted.create_hosted_app(), base_url=ORIGIN) as browser:
            yield browser


def login(browser, uid):
    browser.app.state.verify_id_token = claims
    headers = {"origin": ORIGIN}
    challenge = browser.post("/api/account/csrf", headers=headers)
    headers["x-csrf-token"] = challenge.json()["csrf_token"]
    response = browser.post("/api/account/session", headers=headers, json={"id_token": uid})
    require(response.status_code == 200, "Sign-in failed")
    data = response.json()
    headers["x-account-id"] = data["username"]
    headers["x-csrf-token"] = data["csrf_token"]
    return headers


def save(browser, headers, version, quantity):
    row = {"part_id": 1, "kind": "blade", "name": "Fixture Blade", "quantity": quantity}
    response = browser.put(INVENTORY, headers=headers, json={"version": version, "rows": [row]})
    require(response.status_code == 200, "Inventory write failed")
    data = response.json()
    require(data["version"] == version + 1, "Version mismatch")
    return data["rows"]


def check_previous(socket, database):
    with client(socket, database) as browser:
        headers = login(browser, "other")
        response = browser.get(INVENTORY, headers=headers)
        require(response.status_code == 200, "Previous release read failed")
        inventory = response.json()
        require(
            inventory["version"] == 2 and inventory["rows"][0]["quantity"] == 7,
            "Acknowledged edit lost",
        )
        save(browser, headers, 2, 8)
        # Exercise the previous app's deletion path with a separate disposable owner.
        store = RecoveryStore(Path(socket) / "owner-storage", Path(socket) / "escrow")
        browser.app.state.capture_deletion = store.capture_deletion
        disposable = login(browser, "rollback-check")
        response = browser.delete("/api/account", headers=disposable)
        require(response.status_code == 204, "Previous release deletion failed")
        require(
            disposable["x-account-id"] in store.record()["deletions"],
            "Previous release did not deliver the deletion marker",
        )


def rollback(socket, database):
    """Use a clean interpreter and a pinned app supporting independent deletion records."""
    archive = run("git", "archive", PREVIOUS, "app", capture_output=True).stdout
    previous = Path(socket) / "previous"
    with tarfile.open(fileobj=io.BytesIO(archive)) as contents:
        contents.extractall(previous, filter="data")
    code = (
        "import sys; sys.path.insert(0, sys.argv[1]); sys.path.append(sys.argv[2]); "
        "from scripts.recovery_release import check_previous; check_previous(*sys.argv[3:])"
    )
    run(
        sys.executable,
        "-I",
        "-c",
        code,
        previous,
        Path(__file__).resolve().parents[1],
        socket,
        database,
        capture_output=True,
    )
