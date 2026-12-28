from datetime import UTC, datetime, timedelta

import pytest

pytest.importorskip("cryptography")

from scripts.recovery_store import RETENTION, RecoveryError, RecoveryStore

START = datetime(2026, 1, 1, tzinfo=UTC)
OWNER = "synthetic-owner"


def test_authenticated_storage_and_expiry(tmp_path):
    store = RecoveryStore.create(tmp_path / "store", tmp_path / "trust")
    first = store.backup(START, b"private-data", {}, [OWNER], {})
    store.capture_deletion(OWNER, START)
    markers = {OWNER: START.isoformat()}
    second = store.backup(START + timedelta(days=1), b"private-data", {}, [OWNER], markers)
    for path in store.directory.iterdir():
        assert b"private-data" not in path.read_bytes()
        assert OWNER.encode() not in path.read_bytes()
    with pytest.raises(FileExistsError):
        store.backup(START, b"replacement", {}, [], markers)
    assert store.read(first, START)[0] == b"private-data"
    with pytest.raises(RecoveryError):
        store.read(first, START + RETENTION)
    assert not store.expire(START + RETENTION, markers)
    assert store.verify_deletions(markers)
    assert store.expire(START + RETENTION + timedelta(days=1), markers) == {OWNER}
    assert store.verify_deletions({})["copies"] == {}
    assert not (store.directory / second).exists()


def test_fail_closed_on_missing_history_and_corrupt_copy(tmp_path):
    store = RecoveryStore.create(tmp_path / "store", tmp_path / "trust")
    name = store.backup(START, b"fixture", {}, [OWNER], {})
    with pytest.raises(RecoveryError, match="Incomplete"):
        store.verify_deletions({OWNER: START.isoformat()})
    copy = store.directory / name
    copy.write_bytes(copy.read_bytes() + b"extra")
    with pytest.raises(RecoveryError, match="integrity"):
        store.read(name, START)
    copy.unlink()
    with pytest.raises(RecoveryError, match="missing"):
        store.expire(START + RETENTION, {})


def test_reopen_requires_current_checkpoint_and_fenced_deletions(tmp_path):
    store = RecoveryStore.create(tmp_path / "store", tmp_path / "trust")
    store.capture_deletion(OWNER, START)
    markers = {OWNER: START.isoformat()}
    with pytest.raises(RecoveryError, match="cutover"):
        store.frozen_record()
    store.set_cutover(markers, closed=True)
    reopened = RecoveryStore(store.directory, store.trust)
    assert reopened.frozen_record()["deletions"] == markers
    with pytest.raises(RecoveryError, match="frozen"):
        reopened.capture_deletion(OWNER, START)
    reopened.set_cutover(markers, closed=False)
    with pytest.raises(RecoveryError, match="cutover"):
        store.frozen_record()
    (store.trust / "checkpoint").unlink()
    with pytest.raises(FileNotFoundError):
        RecoveryStore(store.directory, store.trust)
