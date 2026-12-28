"""Recovery operations for the disposable, socket-only PostgreSQL cluster."""

import hashlib
import json
import subprocess
from dataclasses import dataclass
from datetime import UTC
from pathlib import Path

from psycopg import sql

from scripts.recovery_store import RecoveryStore
from scripts.rehearsal_commands import ROOT, run
from scripts.rehearse_hosted_postgres import (
    ADMIN,
    HOSTED_HEAD,
    OPERATOR,
    RUNTIME,
    connect,
    create_database,
    require,
    verify_revision,
)


def fingerprint(conn):
    """Compare every public table, including empty tables, and sequence positions."""
    result = {}
    tables = conn.execute("SELECT tablename FROM pg_tables WHERE schemaname = 'public'").fetchall()
    for (table,) in tables:
        query = sql.SQL("SELECT to_jsonb(t)::text FROM public.{} t ORDER BY 1")
        rows = conn.execute(query.format(sql.Identifier(table))).fetchall()
        result[table] = hashlib.sha256(json.dumps(rows).encode()).hexdigest()
    sequences = conn.execute(
        "SELECT sequencename FROM pg_sequences WHERE schemaname = 'public'"
    ).fetchall()
    for (sequence,) in sequences:
        query = sql.SQL("SELECT last_value, is_called FROM public.{}")
        result[f"sequence:{sequence}"] = list(
            conn.execute(query.format(sql.Identifier(sequence))).fetchone()
        )
    return result


def markers(conn):
    return {
        str(owner): timestamp.astimezone(UTC).isoformat()
        for owner, timestamp in conn.execute("SELECT owner_id, deleted_at FROM hosted_deletions")
    }


@dataclass(frozen=True)
class Recovery:
    store: RecoveryStore
    pg_bin: Path
    socket: str
    database: str


def backup(recovery, now):
    store, pg_bin, socket, database = (
        recovery.store,
        recovery.pg_bin,
        recovery.socket,
        recovery.database,
    )
    with connect(socket, database, ADMIN) as conn, conn.transaction():
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        verify_revision(conn, HOSTED_HEAD)
        snapshot = conn.execute("SELECT pg_export_snapshot()").fetchone()[0]
        dump = run(
            pg_bin / "pg_dump",
            "-h",
            socket,
            "-p",
            "5432",
            "-U",
            ADMIN,
            "-d",
            database,
            "--format=custom",
            # Keep marker lifetimes independent of newer dumps.
            "--exclude-table-data=public.hosted_deletions",
            "--snapshot",
            snapshot,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        ).stdout
        owners = [str(row[0]) for row in conn.execute("SELECT id FROM hosted_owners")]
        expected = fingerprint(conn)
        expected["hosted_deletions"] = hashlib.sha256(b"[]").hexdigest()
        return store.backup(now, dump, expected, owners, markers(conn))


def stop_writes(admin):
    """Fence both logins before draining them. The isolated administrator stays online."""
    for role in (RUNTIME, OPERATOR):
        admin.execute(sql.SQL("ALTER ROLE {} NOLOGIN").format(sql.Identifier(role)))
    for (pid,) in admin.execute(
        "SELECT pid FROM pg_stat_activity WHERE usename IN (%s, %s)", (RUNTIME, OPERATOR)
    ):
        require(
            admin.execute("SELECT pg_terminate_backend(%s, 5000)", (pid,)).fetchone()[0],
            "Writer termination failed",
        )
    require_closed(admin)


def require_closed(admin):
    require(
        not admin.execute(
            "SELECT 1 FROM pg_roles WHERE rolname IN (%s, %s) AND rolcanlogin",
            (RUNTIME, OPERATOR),
        ).fetchone()
        and not admin.execute(
            "SELECT 1 FROM pg_stat_activity WHERE usename IN (%s, %s)", (RUNTIME, OPERATOR)
        ).fetchone(),
        "Writers still active",
    )


def restore(recovery, scratch, name, now):
    store, pg_bin, socket = recovery.store, recovery.pg_bin, recovery.socket
    with connect(socket, "postgres", ADMIN) as admin:
        require_closed(admin)
        record = store.frozen_record()
        if admin.execute(
            "SELECT 1 FROM pg_database WHERE datname = %s", (recovery.database,)
        ).fetchone():
            with connect(socket, recovery.database, ADMIN) as source:
                store.verify_deletions(markers(source))
        dump, expected = store.read(name, now)
        create_database(socket, scratch)
        with connect(socket, scratch, ADMIN) as target:
            target.execute(
                sql.SQL("REVOKE CONNECT ON DATABASE {} FROM {}, {}").format(
                    sql.Identifier(scratch), sql.Identifier(RUNTIME), sql.Identifier(OPERATOR)
                )
            )
        run(
            pg_bin / "pg_restore",
            "-h",
            socket,
            "-p",
            "5432",
            "-U",
            ADMIN,
            "-d",
            scratch,
            "--role",
            OPERATOR,
            "--single-transaction",
            "--exit-on-error",
            input=dump,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        with connect(socket, scratch, ADMIN) as target, target.transaction():
            verify_revision(target, HOSTED_HEAD)
            require(fingerprint(target) == expected, "Restored data mismatch")
            for owner, timestamp in record["deletions"].items():
                target.execute(
                    "INSERT INTO hosted_deletions VALUES (%s, %s) ON CONFLICT DO NOTHING",
                    (owner, timestamp),
                )
                target.execute("DELETE FROM hosted_owners WHERE id = %s", (owner,))
            target.execute("DELETE FROM hosted_sessions")
            require(markers(target) == record["deletions"], "Deletion record mismatch")
            require(
                not target.execute(
                    "SELECT 1 FROM hosted_owners JOIN hosted_deletions ON id = owner_id"
                ).fetchone(),
                "Deleted owner survived",
            )
            require(
                not target.execute("SELECT 1 FROM hosted_sessions").fetchone(), "Session survived"
            )
        with connect(socket, scratch, ADMIN) as target:
            target.execute(sql.SQL("SET ROLE {}").format(sql.Identifier(OPERATOR)))
            target.execute((ROOT / "scripts/hosted_runtime_grants.sql").read_text())


def resume_writes(admin, store):
    """Resume only the original database after checking cutover and invalidating sessions."""
    require_closed(admin)
    store.frozen_record()
    store.verify_deletions(markers(admin))
    verify_revision(admin, HOSTED_HEAD)
    require(
        not admin.execute(
            "SELECT 1 FROM hosted_owners JOIN hosted_deletions ON id = owner_id"
        ).fetchone(),
        "Deleted owner survived",
    )
    with admin.transaction():
        admin.execute("DELETE FROM hosted_sessions")
        store.set_cutover(markers(admin), closed=False)
        for role in (OPERATOR, RUNTIME):
            admin.execute(sql.SQL("ALTER ROLE {} LOGIN").format(sql.Identifier(role)))


def expire(store, admin, now):
    require_closed(admin)
    for owner in store.expire(now, markers(admin)):
        admin.execute("DELETE FROM hosted_deletions WHERE owner_id = %s", (owner,))
