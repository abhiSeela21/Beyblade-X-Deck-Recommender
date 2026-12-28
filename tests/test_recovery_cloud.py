import json
import os
from contextlib import nullcontext
from pathlib import Path

import httpx
import pytest

pytest.importorskip("cryptography")

from scripts import recovery_cloud


@pytest.mark.postgres
def test_cloud_roundtrip_on_disposable_cluster():
    if not os.getenv("PG17_BIN"):
        pytest.skip("Set PG17_BIN for the disposable cloud drill")
    objects = {}

    def handle(request):
        if request.method == "POST":
            boundary = request.headers["content-type"].split("boundary=")[1].encode()
            blob = request.content.split(b"--" + boundary)[2].split(b"\r\n\r\n", 1)[1][:-2]
            name = str(len(objects))
            objects[name] = blob
            return httpx.Response(200, json={"id": name, "parents": ["fixture"]})
        return httpx.Response(200, content=objects[request.url.path.split("/")[-1]])

    pg_bin = Path(os.environ["PG17_BIN"])
    with (
        httpx.Client(transport=httpx.MockTransport(handle)) as client,
        recovery_cloud.disposable_cluster(pg_bin) as socket,
    ):
        recovery_cloud.exercise(client, "fixture", pg_bin, socket)
    assert len(objects) == 2
    assert not any(b"returning" in blob for blob in objects.values())


def test_cloud_cleanup_and_signal(monkeypatch, tmp_path):
    calls = []
    folder = {
        "id": "fixture",
        "ownedByMe": True,
        "shared": False,
        "mimeType": recovery_cloud.FOLDER_TYPE,
    }

    def handle(request):
        calls.append((request.method, request.url.host))
        if request.url.host == "www.googleapis.com":
            if request.method == "POST":
                assert json.loads(request.content)["mimeType"] == recovery_cloud.FOLDER_TYPE
                return httpx.Response(200, json=folder)
            assert request.url.path.endswith("/fixture")
            return httpx.Response(204 if request.method == "DELETE" else 404)
        assert "authorization" not in request.headers
        return httpx.Response(200, text="OK")

    original = httpx.Client
    monkeypatch.setattr(
        httpx, "Client", lambda **kwargs: original(transport=httpx.MockTransport(handle), **kwargs)
    )
    monkeypatch.setenv("RECOVERY_DRIVE_TOKEN", "fixture")
    monkeypatch.setenv("RECOVERY_PING", "https://hc-ping.com/fixture")
    monkeypatch.setattr(recovery_cloud.sys, "argv", ["recovery", str(tmp_path)])
    monkeypatch.setattr(recovery_cloud, "disposable_cluster", lambda pg_bin: nullcontext(tmp_path))

    def exercise(client, name, pg_bin, socket):
        assert name == "fixture"
        assert pg_bin == Path(tmp_path)
        return 1.0

    monkeypatch.setattr(recovery_cloud, "exercise", exercise)
    recovery_cloud.main()
    assert calls == [
        ("POST", "www.googleapis.com"),
        ("DELETE", "www.googleapis.com"),
        ("GET", "www.googleapis.com"),
        ("POST", "oauth2.googleapis.com"),
        ("POST", "hc-ping.com"),
    ]
