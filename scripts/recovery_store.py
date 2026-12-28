"""Owner-storage fixture. Keys and the trusted checkpoint stay outside the store."""

import hashlib
import json
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import NamedTemporaryFile

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

RETENTION = timedelta(days=7)


class RecoveryError(RuntimeError):
    pass


class RecoveryStore:
    """Single writer. An absent, altered or rolled-back record blocks recovery."""

    def __init__(self, directory: Path, trust: Path):
        self.directory = directory
        self.trust = trust
        self._cipher = AESGCM((trust / "key").read_bytes())
        self.record()

    @classmethod
    def create(cls, directory: Path, trust: Path):
        directory.mkdir(mode=0o700)
        trust.mkdir(mode=0o700)
        key = AESGCM.generate_key(bit_length=256)
        cls._write(trust / "key", key)
        store = cls.__new__(cls)
        store.directory = directory
        store.trust = trust
        store._cipher = AESGCM(key)
        store._save({"copies": {}, "deletions": {}, "cutover": False})
        return store

    def _seal(self, name, data):
        nonce = os.urandom(12)
        return nonce + self._cipher.encrypt(nonce, data, name.encode())

    def _open(self, name, data):
        return self._cipher.decrypt(data[:12], data[12:], name.encode())

    @staticmethod
    def _write(path, data):
        with NamedTemporaryFile(dir=path.parent, delete=False) as pending:
            pending.write(data)
            pending.flush()
            os.fsync(pending.fileno())
        Path(pending.name).replace(path)

    def _save(self, record):
        sealed = self._seal("deletions", json.dumps(record).encode())
        self._write(self.directory / "deletions", sealed)
        self._write(self.trust / "checkpoint", hashlib.sha256(sealed).digest())

    def record(self):
        sealed = (self.directory / "deletions").read_bytes()
        if hashlib.sha256(sealed).digest() != (self.trust / "checkpoint").read_bytes():
            raise RecoveryError("Deletion checkpoint mismatch")
        return json.loads(self._open("deletions", sealed))

    def capture_deletion(self, owner, timestamp):
        record = self.record()
        if record["cutover"]:
            raise RecoveryError("Deletion record frozen")
        record["deletions"][str(owner)] = timestamp.astimezone(UTC).isoformat()
        self._save(record)

    def verify_deletions(self, expected):
        record = self.record()
        if record["deletions"] != expected:
            raise RecoveryError("Incomplete deletion history")
        return record

    def set_cutover(self, expected, *, closed):
        record = self.verify_deletions(expected)
        record["cutover"] = closed
        self._save(record)

    def frozen_record(self):
        record = self.record()
        if not record["cutover"]:
            raise RecoveryError("No verified cutover")
        return record

    def counts(self):
        record = self.record()
        return len(record["copies"]), len(record["deletions"])

    def backup(self, now, dump, fingerprint, owners, deletions):
        if now.utcoffset() != timedelta():
            raise RecoveryError("UTC backup time required")
        record = self.verify_deletions(deletions)
        if record["cutover"]:
            raise RecoveryError("Backup during cutover")
        name = now.strftime("%Y%m%dT%H%M%S%fZ")
        sealed = self._seal(name, dump)
        with (self.directory / name).open("xb") as output:
            output.write(sealed)
            output.flush()
            os.fsync(output.fileno())
        if self._open(name, (self.directory / name).read_bytes()) != dump:
            raise RecoveryError("Backup readback failed")
        record["copies"][name] = {
            "taken": now.isoformat(),
            "fingerprint": fingerprint,
            "owners": sorted(owners),
            "digest": hashlib.sha256(sealed).hexdigest(),
        }
        self._save(record)
        return name

    def read(self, name, now):
        copy = self.record()["copies"].get(name)
        if copy is None:
            raise RecoveryError("Unknown backup")
        if not timedelta() <= now - datetime.fromisoformat(copy["taken"]) < RETENTION:
            raise RecoveryError("Backup outside retention")
        sealed = (self.directory / name).read_bytes()
        if hashlib.sha256(sealed).hexdigest() != copy["digest"]:
            raise RecoveryError("Backup integrity failure")
        return self._open(name, sealed), copy["fingerprint"]

    def expire(self, now, expected):
        record = self.verify_deletions(expected)
        if record["cutover"]:
            raise RecoveryError("Expiry during cutover")
        copies = record["copies"]
        if set(path.name for path in self.directory.iterdir()) != {"deletions", *copies}:
            raise RecoveryError("Untracked or missing recovery copy")
        for name, copy in list(copies.items()):
            if now - datetime.fromisoformat(copy["taken"]) >= RETENTION:
                (self.directory / name).unlink()
                del copies[name]
        recoverable = {owner for copy in copies.values() for owner in copy["owners"]}
        expired = set(record["deletions"]) - recoverable
        for owner in expired:
            del record["deletions"][owner]
        self._save(record)
        return expired
