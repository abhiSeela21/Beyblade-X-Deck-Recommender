"""One-time synthetic cloud test. Only the newly created private folder is touched."""

import os
import re
import sys
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from time import monotonic
from uuid import uuid4

import httpx

from app.hosted_deletions import DRIVE, open_marker, seal_marker, upload_verified
from scripts.recovery_postgres import Recovery, backup, markers, restore, stop_writes
from scripts.recovery_store import RecoveryStore
from scripts.rehearse_hosted_postgres import ADMIN, connect, disposable_cluster, require
from scripts.rehearse_recovery import SOURCE, delete_owner, register, seed, verify_scratch

FOLDER_TYPE = "application/vnd.google-apps.folder"


@contextmanager
def test_folder(client):
    response = client.post(
        DRIVE,
        params={"fields": "id,ownedByMe,shared,mimeType"},
        json={"name": f"Deck Scout recovery test {uuid4().hex}", "mimeType": FOLDER_TYPE},
    )
    response.raise_for_status()
    folder = response.json()
    require(
        folder["ownedByMe"] and not folder["shared"] and folder["mimeType"] == FOLDER_TYPE,
        "Expected a private owned folder",
    )
    url = f"{DRIVE}/{folder['id']}"
    try:
        yield folder["id"]
    finally:
        client.delete(url).raise_for_status()
        require(client.get(url).status_code == 404, "Cleanup not confirmed")


def exercise(client, folder, pg_bin, socket):
    seed(socket)
    store = RecoveryStore.create(Path(socket) / "owner-storage", Path(socket) / "escrow")
    recovery = Recovery(store, pg_bin, socket, SOURCE)
    old, _ = register(socket, "returning", 9)
    unrelated, rows = register(socket, "other", 3)
    now = datetime.now(UTC)
    name = backup(recovery, now)
    copy = store.directory / name
    remote = upload_verified(client, folder, "backup", copy.read_bytes())
    copy.unlink()
    key = os.urandom(32)
    delivered = []

    def deliver(owner, timestamp):
        marker = seal_marker(key, owner, timestamp)
        delivered.append(upload_verified(client, folder, "deletion", marker))

    delete_owner(socket, old, deliver)
    replacement, _ = register(socket, "returning", 1)
    require(replacement != old, "Owner UUID reused")
    start = monotonic()
    with connect(socket, SOURCE, ADMIN) as admin:
        stop_writes(admin)
        require(len(delivered) == 1, "Missing deletion")
        marker = client.get(f"{DRIVE}/{delivered[0]}", params={"alt": "media"})
        marker.raise_for_status()
        store.capture_deletion(*open_marker(key, marker.content))
        store.set_cutover(markers(admin), closed=True)
        downloaded = client.get(f"{DRIVE}/{remote}", params={"alt": "media"})
        downloaded.raise_for_status()
        copy.write_bytes(downloaded.content)
        restore(recovery, "scratch", name, datetime.now(UTC))
        verify_scratch(socket, unrelated, rows)
    elapsed = monotonic() - start
    require(elapsed < 14400, "Restore target exceeded")
    return elapsed


def main():
    token = os.environ.pop("RECOVERY_DRIVE_TOKEN")
    ping = os.environ.pop("RECOVERY_PING")
    require(re.fullmatch(r"https://hc-ping\.com/[a-z0-9-]+", ping), "Invalid check")
    with httpx.Client(timeout=15, trust_env=False) as client:
        try:
            with httpx.Client(
                timeout=15, trust_env=False, headers={"Authorization": "Bearer " + token}
            ) as drive:
                with test_folder(drive) as folder, disposable_cluster(Path(sys.argv[1])) as socket:
                    elapsed = exercise(drive, folder, Path(sys.argv[1]), socket)
        finally:
            client.post(
                "https://oauth2.googleapis.com/revoke", data={"token": token}
            ).raise_for_status()
        result = client.post(ping)
        result.raise_for_status()
        require(result.text.strip() == "OK", "Monitoring check failed")
    print(f"Verified restore in {elapsed:.3f}s. Test folder removed, token revoked, ping accepted.")


if __name__ == "__main__":
    main()
