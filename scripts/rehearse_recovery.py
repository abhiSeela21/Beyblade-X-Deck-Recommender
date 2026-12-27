"""Run the synthetic recovery drill in a fresh socket-only PostgreSQL 17 cluster."""

import argparse
import os
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
from unittest.mock import patch

import psycopg
from psycopg import sql

from app.hosted_sessions import COOKIE, token_hash
from scripts.recovery_monitor import Alert, monitor
from scripts.recovery_postgres import (
    backup,
    expire,
    markers,
    restore,
    resume_writes,
    stop_writes,
)
from scripts.recovery_release import PROJECT, client, login, rollback, save
from scripts.recovery_store import RecoveryError, RecoveryStore
from scripts.rehearsal_commands import ROOT, run
from scripts.rehearse_hosted_postgres import (
    ADMIN,
    CATALOG_FIXTURE,
    OPERATOR,
    RUNTIME,
    alembic,
    connect,
    create_database,
    require,
)

SOURCE = "recovery_source"
DAY = timedelta(days=1)


def register(socket, uid, quantity):
    with client(socket, SOURCE) as browser:
        headers = login(browser, uid)
        rows = save(browser, headers, 0, quantity)
        return headers["x-account-id"], rows


def seed(socket):
    create_database(socket, SOURCE)
    alembic(socket, SOURCE, "upgrade", "head")
    with connect(socket, SOURCE, OPERATOR) as conn:
        conn.execute(CATALOG_FIXTURE)
        conn.execute(
            "INSERT INTO hosted_projects (project_id, registration_open) VALUES (%s,true)",
            (PROJECT,),
        )
        conn.execute((ROOT / "scripts/hosted_runtime_grants.sql").read_text())


def delete_owner(socket, store, owner):
    with client(socket, SOURCE) as browser:
        headers = login(browser, "returning")
        require(headers["x-account-id"] == owner, "Wrong account")
        device = token_hash(browser.cookies[COOKIE])
    with connect(socket, SOURCE, RUNTIME) as runtime, runtime.transaction():
        removed = runtime.execute(
            "SELECT delete_hosted_account(%s,%s,%s)", (owner, device, PROJECT)
        ).fetchone()[0]
        require(removed, "Deletion failed")
        # Simulate synchronous external delivery before acknowledging the transaction.
        timestamp = runtime.execute("SELECT now()").fetchone()[0]
        store.capture_deletion(owner, timestamp)


def expect_failure(action, error):
    try:
        action()
    except error:
        return
    raise RuntimeError("Expected recovery failure")


def verify_scratch(socket, unrelated, rows):
    with connect(socket, "scratch", ADMIN) as target:
        require(
            target.execute("SELECT id::text,inventory_rows FROM hosted_owners").fetchall()
            == [(unrelated, rows)],
            "Unexpected restored inventory",
        )
        require(
            target.execute("SELECT count(*) FROM hosted_sessions").fetchone() == (0,),
            "Restored login survived",
        )


def exercise_cutover(socket, pg_bin, store, name, now, unrelated, rows, replacement, stale):
    with client(socket, SOURCE) as browser, connect(socket, SOURCE, ADMIN) as admin:
        require(browser.get("/health").status_code == 200, "Initial health failure")
        with patch.dict(os.environ, DECK_SCOUT_MAINTENANCE="1"):
            with connect(socket, SOURCE, RUNTIME) as writer:
                stop_writes(admin)
                expect_failure(lambda: writer.execute("SELECT 1"), psycopg.OperationalError)
            expect_failure(lambda: connect(socket, SOURCE, RUNTIME), psycopg.OperationalError)
            status = browser.get("/health").status_code
            require(status == 503, "Maintenance failed")
            alerts = []
            monitor(alerts.append, status=status, usage=[(8, 10)], backup_age=DAY)
            require(alerts == list(Alert), "Alerts failed")

            def recover():
                restore(store, pg_bin, socket, SOURCE, "scratch", name, now)

            journal = store.directory / "deletions"
            sealed = journal.read_bytes()
            journal.write_bytes(stale)
            expect_failure(recover, RecoveryError)
            expect_failure(lambda: resume_writes(admin, store), RecoveryError)
            journal.unlink()
            expect_failure(recover, FileNotFoundError)
            expect_failure(lambda: resume_writes(admin, store), FileNotFoundError)
            journal.write_bytes(sealed)
            copy = store.directory / name
            original = copy.read_bytes()
            copy.write_bytes(original[:-1])
            expect_failure(recover, RecoveryError)
            copy.write_bytes(original)
            require(browser.get("/health").status_code == 503, "Access reopened")
            start = monotonic()
            recover()
            verify_scratch(socket, unrelated, rows)
            elapsed = monotonic() - start
            require(elapsed < 4 * 3600, "Restore target missed")
            print(f"Fenced restore and validation: {elapsed:.3f}s", flush=True)

            # Code rollback keeps the current database. Never replace it with the old dump.
            resume_writes(admin, store)
        require(browser.get("/health").status_code == 200, "Health failed after resume")
        with connect(socket, SOURCE, RUNTIME) as runtime:
            require(
                runtime.execute(
                    "SELECT id::text, inventory_version, inventory_rows "
                    "FROM hosted_owners ORDER BY uid"
                ).fetchall()
                == [
                    (unrelated, 2, [dict(rows[0], quantity=7, version=2)]),
                    (replacement, 1, [dict(rows[0], quantity=1)]),
                ],
                "Acknowledged changes lost",
            )
            require(
                not runtime.execute("SELECT 1 FROM hosted_sessions").fetchone(),
                "Old session survived",
            )
        expect_failure(lambda: connect(socket, "scratch", RUNTIME), psycopg.OperationalError)
    rollback(socket, SOURCE)
    print("Previous app verified the acknowledged edit and saved a new version")


def drill(socket, pg_bin):
    seed(socket)
    store = RecoveryStore(Path(socket) / "owner-storage")
    old, _ = register(socket, "returning", 9)
    unrelated, rows = register(socket, "other", 3)
    start = datetime.now(UTC)
    first = backup(store, pg_bin, socket, SOURCE, start)
    stale = (store.directory / "deletions").read_bytes()
    delete_owner(socket, store, old)
    replacement, _ = register(socket, "returning", 1)
    require(old != replacement, "Owner UUID reused")
    with client(socket, SOURCE) as browser:
        save(browser, login(browser, "other"), 1, 7)
    expect_failure(
        lambda: restore(store, pg_bin, socket, SOURCE, "scratch", first, start + DAY),
        RuntimeError,
    )
    exercise_cutover(socket, pg_bin, store, first, start + DAY, unrelated, rows, replacement, stale)
    times = [start]
    with connect(socket, SOURCE, ADMIN) as admin:
        stop_writes(admin)
        for day in range(1, 9):
            now = start + DAY * day
            name = backup(store, pg_bin, socket, SOURCE, now)
            scratch = f"daily_{day}"
            restore(store, pg_bin, socket, SOURCE, scratch, name, now)
            with connect(socket, scratch, ADMIN) as target:
                require(
                    target.execute("SELECT count(*) FROM hosted_owners").fetchone() == (2,),
                    "Daily owner count mismatch",
                )
            admin.execute(sql.SQL("DROP DATABASE {}").format(sql.Identifier(scratch)))
            times.append(now)
            expire(store, admin, now)
            require((str(old) in markers(admin)) == (day < 7), "Incorrect marker lifetime")
            require(len(store.record()["copies"]) == min(day + 1, 7), "Retention failed")
        require(not (store.directory / first).exists(), "Expired backup retained")
        require(not store.record()["deletions"], "External marker retained")
        resume_writes(admin, store)
    gap = max(b - a for a, b in zip(times[:-1], times[1:], strict=True))
    print(f"Verified copies: {len(times)}, maximum simulated gap: {gap}, retained: 7")
    require(gap <= DAY, "Backup gap exceeded 24 hours")
    missed = times[2] - times[0]
    alerts = []
    monitor(alerts.append, status=200, usage=[], backup_age=missed)
    require(alerts == [Alert.BACKUP], "Missed run went undetected")
    print(f"Missed daily run: {missed}, overdue alert delivered")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pg-bin", type=Path, required=True)
    pg_bin = parser.parse_args().pg_bin.resolve()
    pg_ctl = pg_bin / "pg_ctl"
    version = run(pg_ctl, "--version", capture_output=True, text=True).stdout.strip()
    require(version.startswith("pg_ctl (PostgreSQL) 17."), "PostgreSQL 17 required")
    for key in tuple(os.environ):
        if key.startswith("PG"):
            del os.environ[key]
    with TemporaryDirectory(prefix="scout-recovery-", dir="/tmp") as socket:
        data = Path(socket) / "data"
        run(
            pg_bin / "initdb",
            "-D",
            data,
            "-U",
            ADMIN,
            "--no-instructions",
            "--auth-local=trust",
            "--auth-host=reject",
            "--locale=C",
            "--encoding=UTF8",
            stdout=subprocess.DEVNULL,
        )
        run(
            pg_ctl,
            "-D",
            data,
            "-l",
            Path(socket) / "postgres.log",
            "-o",
            f"-k {socket} -p 5432 -h ''",
            "start",
        )
        try:
            with connect(socket, "postgres", ADMIN) as admin:
                require(admin.execute("SHOW listen_addresses").fetchone() == ("",), "TCP enabled")
                for role in (OPERATOR, RUNTIME):
                    admin.execute(
                        sql.SQL("CREATE ROLE {} LOGIN NOINHERIT").format(sql.Identifier(role))
                    )
            drill(socket, pg_bin)
        finally:
            run(pg_ctl, "-D", data, "-m", "fast", "stop")


if __name__ == "__main__":
    main()
