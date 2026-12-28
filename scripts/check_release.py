"""Run release checks from the checkout on disposable services and synthetic data."""

import argparse
import json
import os
import shlex
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import urlencode
from uuid import uuid4

from scripts.rehearsal_commands import ROOT
from scripts.rehearsal_commands import run as run_command

PROJECT = "demo-deck-scout"
ORIGIN = "https://deck-scout.example"
EMULATOR = "127.0.0.1:9099"


def run(*args, **kwargs):
    if len(args) < 30:
        print("+", shlex.join(map(str, args)), flush=True)
    return run_command(*args, **kwargs)


def check_suite(python):
    tracked = run("git", "ls-files", "-z", capture_output=True, text=True).stdout.split("\0")
    sources = [path for path in tracked if path.endswith((".py", ".pyi"))]
    run(python, "-m", "ruff", "check", *sources)
    run(python, "-m", "ruff", "format", "--check", *sources)
    for script in (path for path in tracked if path.endswith(".js")):
        run("node", "--check", script)
    run(python, "scripts/check_secrets.py")
    browsers = ROOT / "data/local/playwright-browsers"
    if browsers.exists():
        os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", str(browsers))
    run(python, "-m", "playwright", "install", "chromium")
    pg_bin = os.getenv("PG17_BIN")
    if not pg_bin:
        pg_bin = run("pg_config", "--bindir", capture_output=True, text=True).stdout.strip()
    os.environ["PG17_BIN"] = pg_bin
    run(
        python,
        "-m",
        "scripts.rehearse_hosted_postgres",
        "--pg-bin",
        pg_bin,
        "--seed",
        "--publish",
        "--regression",
    )


def check_firebase(python, directory):
    config = directory / "firebase.json"
    config.write_text(
        json.dumps(
            {"emulators": {"auth": {"host": "127.0.0.1", "port": 9099}, "ui": {"enabled": False}}}
        )
    )
    command = shlex.join([str(python), "-m", "scripts.check_release", "auth-probe"])
    run(
        "npm",
        "exec",
        "--yes",
        "--package=firebase-tools@16.0.1",
        "--",
        "firebase",
        "emulators:exec",
        "--only",
        "auth",
        "--project",
        PROJECT,
        "--config",
        config,
        command,
        env={**os.environ, "CI": "true", "FIREBASE_CLI_DISABLE_USAGE": "true"},
    )


def auth_probe():
    import firebase_admin
    import httpx
    from fastapi import HTTPException
    from firebase_admin import auth

    from app.hosted_firebase import firebase_verifier, verified_identity

    if os.environ.get("FIREBASE_AUTH_EMULATOR_HOST") != EMULATOR:
        raise RuntimeError("Expected a loopback Auth emulator.")
    response = httpx.post(
        f"http://{EMULATOR}/identitytoolkit.googleapis.com/v1/accounts:signInWithIdp",
        params={"key": "demo-key"},
        json={
            "requestUri": ORIGIN,
            "postBody": urlencode(
                {
                    "providerId": "google.com",
                    "id_token": json.dumps({"sub": "synthetic", "email": "fixture@example.test"}),
                }
            ),
            "returnSecureToken": True,
        },
        trust_env=False,
    )
    result = response.raise_for_status().json()
    token = result["idToken"]
    admin = firebase_admin.initialize_app(options={"projectId": PROJECT})
    try:
        claims = auth.verify_id_token(token, app=admin, check_revoked=True)
        if verified_identity(claims, PROJECT) != (PROJECT, result["localId"]):
            raise RuntimeError("Unexpected emulator identity.")
    finally:
        firebase_admin.delete_app(admin)
    # A missing certificate also returns 503. Fail if the verifier even tries to load one.
    settings = SimpleNamespace(firebase_project=PROJECT, firebase_credentials="fixture.json")
    with (
        patch(
            "firebase_admin.credentials.Certificate",
            side_effect=AssertionError(
                "Hosted verifier reached credential loading in emulator mode."
            ),
        ),
        firebase_verifier(settings) as verify,
    ):
        try:
            verify(token)
        except HTTPException as exc:
            if exc.status_code != 503:
                raise
        else:
            raise RuntimeError("Hosted verifier accepted emulator credentials.")
    print("Synthetic Google identity verified. Hosted verifier rejected emulator mode (503).")


def check_docker(directory):
    image = f"deck-scout-release:{uuid4().hex}"
    credentials = directory / "fixture.json"
    credentials.write_text(
        json.dumps(
            {
                "type": "service_account",
                "project_id": PROJECT,
                "client_email": "fixture@example.test",
                "private_key": "synthetic",
            }
        )
    )
    run("docker", "build", "--target", "hosted", "-t", image, ".")
    try:
        container = run(
            "docker",
            "run",
            "--rm",
            "-d",
            "--network",
            "none",
            "-v",
            f"{credentials}:/tmp/fixture.json:ro",
            "-e",
            "FIREBASE_ADMIN_CREDENTIALS_FILE=/tmp/fixture.json",
            "-e",
            f"FIREBASE_PROJECT_ID={PROJECT}",
            "-e",
            f"DECK_SCOUT_PUBLIC_ORIGIN={ORIGIN}",
            "-e",
            "DECK_SCOUT_SUPPORT_EMAIL=support@example.test",
            "-e",
            "DATABASE_URL=postgresql+psycopg://deck_scout_runtime:fixture@"
            "ep-fixture-pooler.region.aws.neon.tech/scout?sslmode=verify-full&sslrootcert=system",
            image,
            capture_output=True,
            text=True,
        ).stdout.strip()
        try:
            run(
                "docker",
                "exec",
                "-i",
                container,
                ".venv/bin/python",
                "-",
                input=DOCKER_PROBE,
                text=True,
            )
        finally:
            run("docker", "stop", container)
    finally:
        run("docker", "image", "rm", image)


DOCKER_PROBE = """
import os
import time
import httpx
import firebase_admin

if os.getuid() != 10001:
    raise RuntimeError("Unexpected hosted user.")
with httpx.Client(base_url="http://127.0.0.1:10000", headers={"Host": "deck-scout.example"},
                  trust_env=False) as client:
    for attempt in range(60):
        try:
            health = client.get("/health")
            break
        except httpx.ConnectError:
            time.sleep(0.5)
    else:
        raise RuntimeError("Hosted startup timed out.")
    if health.raise_for_status().json() != {"status": "ok"}:
        raise RuntimeError("Unexpected health response.")
    for path in ("/", "/static/app.js", "/static/style.css"):
        if not client.get(path).raise_for_status().content:
            raise RuntimeError(f"Empty response for {path}")
print("Hosted image passed non-root startup, health, homepage and static asset checks.")
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "stage",
        nargs="?",
        default="all",
        choices=["all", "suite", "firebase", "docker", "auth-probe"],
    )
    stage = parser.parse_args().stage
    if stage == "auth-probe":
        auth_probe()
        return
    for key in list(os.environ):
        if key.startswith(
            ("FIREBASE_", "DECK_SCOUT_", "GOOGLE_APPLICATION_CREDENTIALS", "PYTEST_")
        ):
            del os.environ[key]
    for key in ("DATABASE_URL", "TEST_DATABASE_URL", "PYTHONPATH", "PYTHONOPTIMIZE", "VIRTUAL_ENV"):
        os.environ.pop(key, None)
    with TemporaryDirectory(prefix="scout-check-", dir="/tmp") as temp:
        directory = Path(temp)
        if stage != "docker":
            os.environ["UV_PROJECT_ENVIRONMENT"] = str(directory / "venv")
            python = directory / "venv/bin/python"
            run("uv", "lock", "--check")
            run("uv", "sync", "--frozen", "--python", "3.13")
            run(
                "uv",
                "pip",
                "install",
                "--python",
                python,
                "--require-hashes",
                "-r",
                "hosted-requirements.txt",
            )
            run("uv", "pip", "check", "--python", python)
            if stage in ("all", "suite"):
                check_suite(python)
            if stage in ("all", "firebase"):
                check_firebase(python, directory)
        if stage in ("all", "docker"):
            check_docker(directory)


if __name__ == "__main__":
    main()
