import json
import logging
from datetime import timedelta
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.hosted_http import HostedHTTP, RedactDiagnostics
from scripts.recovery_monitor import Alert, monitor


def test_maintenance_blocks_access_before_body_or_route(monkeypatch, caplog):
    app = FastAPI()
    origin = "https://deck-scout.example"
    app.add_middleware(HostedHTTP, origin=origin, project="fixture")
    calls = []

    @app.api_route("/health", methods=["GET", "POST"])
    def route():
        calls.append(True)

    client = TestClient(app, base_url=origin)
    caplog.set_level(logging.INFO, logger="deck_scout.operations")
    monkeypatch.setenv("DECK_SCOUT_MAINTENANCE", "1")
    for method in ("GET", "POST", "DELETE", "PATCH", "PUT"):
        response = client.request(method, "/health?private", headers={"cookie": "private"})
        assert response.status_code == 503
        assert response.headers["cache-control"] == "no-store"
    assert not calls
    monkeypatch.setenv("DECK_SCOUT_MAINTENANCE", "0")
    assert client.get("/health").status_code == 200
    assert calls == [True]
    assert "private" not in caplog.text
    assert "http_status=503" in caplog.text


def test_server_diagnostics_strip_exception_and_arguments():
    config = json.loads(Path("app/hosted_logging.json").read_text())
    assert config["handlers"]["safe"]["filters"] == ["redact"]
    record = logging.LogRecord(
        "uvicorn.error", logging.ERROR, "private", 1, "private=%s", ("private",), None
    )
    record.exc_text = record.stack_info = "private"
    assert RedactDiagnostics().filter(record)
    assert logging.Formatter("%(message)s").format(record) == "server_event"


def test_alert_delivery():
    delivered = []
    monitor(delivered.append, status=200, usage=[(79, 100)], backup_age=timedelta(hours=23))
    assert not delivered
    monitor(delivered.append, status=503, usage=[(80, 100)], backup_age=timedelta(days=1))
    assert delivered == [Alert.HEALTH, Alert.USAGE, Alert.BACKUP]
    monitor(delivered.append, status=200, usage=[], backup_age=None)
    assert delivered[-1] == Alert.BACKUP
