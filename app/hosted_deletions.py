"""Write a separate, authenticated deletion marker before acknowledging an account removal."""

import base64
import json
import os
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

import httpx

DRIVE = "https://www.googleapis.com/drive/v3/files"
UPLOAD = "https://www.googleapis.com/upload/drive/v3/files"
SCOPE = "https://www.googleapis.com/auth/drive.file"
MARKER = b"deck-scout/deletion/v1"


def seal_marker(key: bytes, owner: UUID, timestamp: datetime) -> bytes:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    if len(key) != 32 or timestamp.tzinfo is None:
        raise ValueError("Invalid deletion configuration")
    nonce = os.urandom(12)
    data = json.dumps([str(owner), timestamp.astimezone(UTC).isoformat()]).encode()
    return nonce + AESGCM(key).encrypt(nonce, data, MARKER)


def open_marker(key: bytes, ciphertext: bytes):
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    owner, timestamp = json.loads(AESGCM(key).decrypt(ciphertext[:12], ciphertext[12:], MARKER))
    return UUID(owner), datetime.fromisoformat(timestamp)


def upload_verified(client, folder, name, payload):
    """Use a new opaque file per event and confirm both location and exact bytes."""
    boundary = uuid4().hex
    metadata = json.dumps({"name": name, "parents": [folder]}).encode()
    body = (
        f"--{boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n".encode()
        + metadata
        + f"\r\n--{boundary}\r\nContent-Type: application/octet-stream\r\n\r\n".encode()
        + payload
        + f"\r\n--{boundary}--\r\n".encode()
    )
    response = client.post(
        UPLOAD,
        params={"uploadType": "multipart", "fields": "id,parents"},
        headers={"Content-Type": f"multipart/related; boundary={boundary}"},
        content=body,
    )
    response.raise_for_status()
    result = response.json()
    if result["parents"] != [folder]:
        raise ValueError("Unexpected storage location")
    file_id = result["id"]
    readback = client.get(f"{DRIVE}/{file_id}", params={"alt": "media"})
    readback.raise_for_status()
    if readback.content != payload:
        raise ValueError("Deletion storage verification failed")
    return file_id


def capture_deletion(owner, timestamp):
    """The hosted service uses a dedicated, file-scoped OAuth client and a private key file."""
    config = json.loads(Path(os.environ["DECK_SCOUT_DELETION_CONFIG_FILE"]).read_text())
    key = base64.b64decode(config["key"], validate=True)
    encrypted = seal_marker(key, owner, timestamp)
    with httpx.Client(timeout=5, trust_env=False) as client:
        token = client.post(
            "https://oauth2.googleapis.com/token",
            data={
                "grant_type": "refresh_token",
                "client_id": config["client_id"],
                "client_secret": config["client_secret"],
                "refresh_token": config["refresh_token"],
            },
        )
        token.raise_for_status()
        grant = token.json()
        if grant.get("scope") != SCOPE:
            raise ValueError("Drive access must be file scoped")
        client.headers["Authorization"] = "Bearer " + grant["access_token"]
        upload_verified(client, config["folder"], f"deletion-{uuid4().hex}", encrypted)
