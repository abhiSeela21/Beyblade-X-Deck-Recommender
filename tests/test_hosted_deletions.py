import base64
import json
from datetime import UTC, datetime
from uuid import uuid4

import httpx
import pytest

pytest.importorskip("cryptography")

from app.hosted_deletions import SCOPE, capture_deletion, open_marker


@pytest.mark.parametrize("failure", [None, "scope", "upload", "readback"])
def test_drive_deletion_marker(tmp_path, monkeypatch, failure):
    key = b"x" * 32
    config = tmp_path / "fixture.json"
    config.write_text(
        json.dumps(
            {
                "key": base64.b64encode(key).decode(),
                "folder": "fixture",
                "client_id": "fixture",
                "client_secret": "fixture",
                "refresh_token": "fixture",
            }
        )
    )
    monkeypatch.setenv("DECK_SCOUT_DELETION_CONFIG_FILE", str(config))
    owner = uuid4()
    timestamp = datetime.now(UTC)
    uploaded = []

    def transport(request):
        if request.url.host == "oauth2.googleapis.com":
            scope = "other" if failure == "scope" else SCOPE
            return httpx.Response(200, json={"scope": scope, "access_token": "fixture"})
        assert request.headers["authorization"] == "Bearer fixture"
        if request.method == "POST":
            if failure == "upload":
                return httpx.Response(503)
            assert str(owner).encode() not in request.content
            boundary = request.headers["content-type"].split("boundary=")[1].encode()
            payload = request.content.split(b"--" + boundary)[2].split(b"\r\n\r\n", 1)[1][:-2]
            uploaded.append(payload)
            return httpx.Response(200, json={"id": "fixture", "parents": ["fixture"]})
        assert request.url.params["alt"] == "media"
        return httpx.Response(200, content=b"bad" if failure else uploaded[0])

    original = httpx.Client
    monkeypatch.setattr(
        httpx,
        "Client",
        lambda **kwargs: original(transport=httpx.MockTransport(transport), **kwargs),
    )
    if failure:
        with pytest.raises((ValueError, httpx.HTTPStatusError)):
            capture_deletion(owner, timestamp)
        return
    capture_deletion(owner, timestamp)
    assert open_marker(key, uploaded[0]) == (owner, timestamp)
