"""Run real Alembic and privilege checks on a fresh, socket-only PG17."""

import argparse
import os
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

import psycopg
from psycopg import sql
from sqlalchemy import create_engine
from sqlalchemy.engine import URL
from sqlalchemy.orm import Session
from sqlalchemy.pool import NullPool

from app.db import HostedSession, utcnow
from app.hosted_identity import resolve_hosted_owner
from app.hosted_traffic import charge, reserve_optimizer
from scripts.hosted_session_admin import open_registration
from scripts.rehearsal_commands import ROOT, run
from scripts.verify_neon_connectivity import SHARED

ADMIN = "rehearsal_admin"
OPERATOR = "deck_scout_operator"
RUNTIME = "deck_scout_runtime"
CATALOG_REVISION = "d2e9e4522dce"
ACCOUNT_REVISION = "24c815818fe2"
IDENTITY_REVISION = "7db28cb4051e"
SESSION_REVISION = "92be643fa060"
INVENTORY_REVISION = "b728a70c1d2e"
DELETION_REVISION = "2fa70c682ed1"
HOSTED_HEAD = "c8d4e9a1f2b3"
IDENTITY = ("hosted_projects", "hosted_owners")
PRIVATE = (
    "import_runs",
    "recommendations",
    "local_accounts",
    "local_sessions",
    "alembic_version",
    "hosted_deletions",
)
CATALOG_FIXTURE = """
INSERT INTO parts (kind, name, normalized_name, configuration, duplicate_group, metadata_json)
VALUES ('blade', 'Fixture Blade', 'fixture blade', 'integrated', '', '{}'),
       ('bit', 'Fixture Bit', 'fixture bit', 'conventional', '', '{}');
INSERT INTO aliases (kind, normalized_name, part_id) VALUES ('blade', 'fixture alias', 1);
INSERT INTO source_parts (source, kind, external_id, part_id)
VALUES ('fixture', 'blade', 'synthetic-1', 1);
INSERT INTO events (source, local_id, title, occurred_at, timezone, format_code, source_url,
                    first_battle_type, combo_status, raw)
VALUES ('fixture', 'synthetic-event', 'Fixture Event', '2026-01-01T12:00:00Z', 'UTC', 10,
        'https://example.invalid/fixture', 1, 'available', '{}');
INSERT INTO combos (composition_key) VALUES ('blade:1|bit:2');
INSERT INTO combo_components (combo_id, role, part_id) VALUES (1, 'blade', 1), (1, 'bit', 2);
INSERT INTO observations (event_id, source_row_id, combo_id, placement, first, finals)
VALUES (1, 'fixture-row', 1, 1, true, false);
"""
ACCOUNT_FIXTURE = """
INSERT INTO local_accounts (username, password_hash, inventory_version, inventory_rows)
VALUES ('fixture-owner', 'unusable-fixture-hash', 1, '[{"part_id":1,"quantity":2}]');
INSERT INTO local_sessions (token_hash, account_id, csrf_token, expires_at)
VALUES ('fixture-token-hash', 1, 'fixture-csrf', '2026-01-02T12:00:00Z');
"""


def connect(socket, database, role):
    return psycopg.connect(host=socket, port=5432, dbname=database, user=role, autocommit=True)


def database_url(socket, database, role):
    return URL.create(
        "postgresql+psycopg",
        username=role,
        database=database,
        query={"host": socket, "port": "5432"},
    )


def database_env(socket, database):
    url = database_url(socket, database, OPERATOR)
    return {**os.environ, "DATABASE_URL": str(url), "TEST_DATABASE_URL": str(url)}


def create_database(socket, database):
    with connect(socket, "postgres", ADMIN) as admin:
        name = sql.Identifier(database)
        admin.execute(sql.SQL("CREATE DATABASE {}").format(name))
        admin.execute(sql.SQL("REVOKE ALL ON DATABASE {} FROM PUBLIC").format(name))
        admin.execute(
            sql.SQL("GRANT CONNECT ON DATABASE {} TO {}, {}").format(
                name, sql.Identifier(OPERATOR), sql.Identifier(RUNTIME)
            )
        )
    with connect(socket, database, ADMIN) as admin:
        admin.execute(sql.SQL("ALTER SCHEMA public OWNER TO {}").format(sql.Identifier(OPERATOR)))


def alembic(socket, database, *args):
    run(sys.executable, "-m", "alembic", *args, env=database_env(socket, database))


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def snapshot(conn, tables):
    rows = {}
    for table in tables:
        query = sql.SQL("SELECT to_jsonb(t) FROM public.{} t ORDER BY 1")
        rows[table] = conn.execute(query.format(sql.Identifier(table))).fetchall()
        require(rows[table], f"Fixture missing from {table}")
    return rows


def verify_revision(conn, revision):
    revisions = conn.execute("SELECT version_num FROM alembic_version").fetchall()
    require(revisions == [(revision,)], f"Expected Alembic revision {revision}, found {revisions}")


def denied(conn, statement):
    try:
        with conn.transaction(force_rollback=True):
            conn.execute(statement)
    except psycopg.errors.InsufficientPrivilege:
        return
    raise AssertionError(f"Runtime operation was allowed: {statement}")


def verify_runtime_acl(runtime, owners):
    for name, kind, _ in owners:
        relation = sql.Identifier("public", name).as_string(runtime)
        if kind == "S":
            privileges = runtime.execute(
                "SELECT has_sequence_privilege(%s, 'USAGE, SELECT, UPDATE')", (relation,)
            ).fetchone()
            require(privileges == (False,), f"Runtime has privileges on sequence {relation}")
            denied(runtime, sql.SQL("SELECT nextval({})").format(sql.Literal(relation)))
            continue

        privileges = runtime.execute(
            """
            SELECT has_table_privilege(%s, 'SELECT'),
                   has_any_column_privilege(%s, 'SELECT'),
                   has_any_column_privilege(%s, 'INSERT, UPDATE, REFERENCES'),
                   has_table_privilege(
                       %s, 'DELETE, TRUNCATE, TRIGGER, MAINTAIN, SELECT WITH GRANT OPTION'
                   ),
                   has_any_column_privilege(%s, 'SELECT WITH GRANT OPTION')
            """,
            (relation,) * 5,
        ).fetchone()
        writable = name in ("hosted_sessions", "hosted_traffic")
        readable = name in (*SHARED, *IDENTITY) or writable
        can_insert = name == "hosted_owners" or writable
        require(
            privileges == (readable, readable, can_insert, writable, False),
            f"Unexpected runtime table or column privileges on {relation}: {privileges}",
        )


def verify_roles(socket, database, operator):
    operator.execute((ROOT / "scripts/hosted_runtime_grants.sql").read_text())
    operator.execute("CREATE TABLE future_table (id serial PRIMARY KEY)")
    operator.execute("CREATE FUNCTION future_function() RETURNS int LANGUAGE sql AS 'SELECT 1'")
    operator.execute("CREATE TYPE future_type AS ENUM ('fixture')")
    operator.execute("INSERT INTO future_table DEFAULT VALUES")
    result = operator.execute("SELECT id, future_function() FROM future_table").fetchone()
    require(result == (1, 1), "Operator could not read the future table or execute the routine")

    schema_owner = operator.execute(
        "SELECT pg_get_userbyid(nspowner) FROM pg_namespace WHERE nspname = 'public'"
    ).fetchone()
    require(schema_owner == (OPERATOR,), "Operator does not own the public schema")
    owners = operator.execute("""
        SELECT relname, relkind, pg_get_userbyid(relowner) FROM pg_class
        WHERE relnamespace = 'public'::regnamespace AND relkind IN ('r', 'S')
    """).fetchall()
    tables = {name for name, kind, _ in owners if kind == "r"}
    require(
        tables
        == {*SHARED, *PRIVATE, *IDENTITY, "hosted_sessions", "hosted_traffic", "future_table"},
        "Unexpected set of application tables",
    )
    require(
        {owner for _, _, owner in owners} == {OPERATOR},
        "Operator does not own every application table and sequence",
    )

    with connect(socket, database, RUNTIME) as runtime:
        identity = runtime.execute("SELECT session_user, current_user").fetchone()
        require(identity == (RUNTIME, RUNTIME), f"Unexpected runtime login and role: {identity}")
        require(
            snapshot(runtime, SHARED) == snapshot(operator, SHARED),
            "Runtime catalog and evidence rows differ from the operator's rows",
        )
        verify_runtime_acl(runtime, owners)
        operator_engine = create_engine(
            database_url(socket, database, OPERATOR), poolclass=NullPool
        )
        with Session(operator_engine) as session, session.begin():
            open_registration(session, project_id="fixture-project")
            open_registration(session, project_id="fixture-project")
        engine = create_engine(database_url(socket, database, RUNTIME), poolclass=NullPool)
        with Session(engine) as session:
            charge(session, "csv", "192.0.2.1")
            reserve_optimizer(session)
            session.commit()
            charge(session, "csv", "192.0.2.1")
            session.commit()
            require(
                runtime.execute("SELECT requests FROM hosted_traffic").fetchone() == (2,),
                "Runtime could not increment shared traffic counters",
            )
            runtime.execute("DELETE FROM hosted_traffic")
            identity = {"configured_project": "fixture-project", "project_id": "fixture-project"}
            owner = resolve_hosted_owner(session, **identity, uid="new-fixture")
            session.commit()
            require(
                resolve_hosted_owner(session, **identity, uid="new-fixture") == owner,
                "Runtime registration did not retain its owner",
            )
            device = HostedSession(
                token_hash="fixture-device",
                owner_id=owner,
                csrf_token="fixture",
                expires_at=utcnow(),
            )
            session.add(device)
            session.commit()
            session.delete(session.get(HostedSession, "fixture-device"))
            session.commit()
            require(session.get(HostedSession, "fixture-device") is None, "Device deletion failed")
        require(
            runtime.execute(
                "UPDATE hosted_owners SET inventory_version = 1, inventory_rows = '[]' "
                "WHERE id = %s",
                (owner,),
            ).rowcount
            == 1,
            "Runtime inventory update failed",
        )
        for table in SHARED:
            denied(runtime, f"INSERT INTO public.{table} SELECT * FROM public.{table}")
            denied(runtime, f"UPDATE public.{table} SET id = id")
            denied(runtime, f"DELETE FROM public.{table}")
            denied(runtime, f"TRUNCATE public.{table} CASCADE")
        runtime.execute(
            "INSERT INTO hosted_sessions VALUES "
            "('delete-device', %s, 'fixture', now() + interval '1 day')",
            (owner,),
        )
        remove = "SELECT delete_hosted_account(%s, %s, 'fixture-project')"
        require(runtime.execute(remove, (owner, "wrong")).fetchone() == (False,), "Wrong device")
        require(
            runtime.execute(remove, (owner, "delete-device")).fetchone() == (True,),
            "Deletion failed",
        )
        require(
            runtime.execute(remove, (owner, "delete-device")).fetchone() == (False,),
            "Repeated deletion",
        )
        require(
            operator.execute("SELECT owner_id FROM hosted_deletions").fetchall() == [(owner,)],
            "Restore marker missing",
        )
        require(
            runtime.execute(
                "SELECT count(*) FROM hosted_sessions WHERE owner_id = %s", (owner,)
            ).fetchone()
            == (0,),
            "Device survived deletion",
        )
        for table in (*PRIVATE, "future_table"):
            denied(runtime, f"SELECT * FROM public.{table}")
            denied(runtime, f"INSERT INTO public.{table} DEFAULT VALUES")
            denied(runtime, f"DELETE FROM public.{table}")
        for statement in (
            "INSERT INTO hosted_projects VALUES ('fixture-project', true)",
            "UPDATE hosted_projects SET registration_open = true",
            "UPDATE hosted_projects SET registration_paused = true",
            "UPDATE hosted_owners SET suspended = false",
            "UPDATE hosted_owners SET accepted = true",
            "UPDATE hosted_owners SET uid = 'other'",
            "UPDATE hosted_owners SET project_id = 'other'",
            "INSERT INTO hosted_owners (accepted) VALUES (true)",
            "INSERT INTO hosted_owners (suspended) VALUES (false)",
            "DELETE FROM hosted_owners",
            "DELETE FROM hosted_projects",
            "UPDATE hosted_sessions SET expires_at = now()",
            "TRUNCATE hosted_sessions",
            "TRUNCATE hosted_traffic",
            "CREATE TABLE public.rehearsal_ddl (id int)",
            "CREATE TEMP TABLE rehearsal_ddl (id int)",
            "CREATE SCHEMA rehearsal_ddl",
            "ALTER TABLE public.parts ADD COLUMN rehearsal_ddl int",
            "DROP TABLE public.parts CASCADE",
            f"SET ROLE {OPERATOR}",
            "SELECT public.future_function()",
        ):
            denied(runtime, statement)
        type_privilege = runtime.execute(
            "SELECT has_type_privilege('public.future_type', 'USAGE')"
        ).fetchone()
        require(type_privilege == (False,), "Runtime has USAGE on the future type")
    print("Verified operator ownership and runtime reads, denied writes/DDL, and future defaults.")


def rehearse(socket):
    create_database(socket, "clean")
    alembic(socket, "clean", "upgrade", "head")
    alembic(socket, "clean", "check")
    with connect(socket, "clean", OPERATOR) as conn:
        verify_revision(conn, HOSTED_HEAD)
        require(
            conn.execute("SELECT count(*) FROM parts").fetchone() == (0,), "Catalog is not empty"
        )
    print(f"Clean upgrade reached {HOSTED_HEAD} with an empty catalog.")

    create_database(socket, "baseline")
    alembic(socket, "baseline", "upgrade", CATALOG_REVISION)
    with connect(socket, "baseline", OPERATOR) as conn:
        verify_revision(conn, CATALOG_REVISION)
        conn.execute(CATALOG_FIXTURE)
        baseline_tables = tuple(table for table in SHARED if table != "published_refreshes")
        catalog = snapshot(conn, baseline_tables)
        alembic(socket, "baseline", "upgrade", ACCOUNT_REVISION)
        verify_revision(conn, ACCOUNT_REVISION)
        require(
            snapshot(conn, baseline_tables) == catalog, "Catalog or evidence changed during upgrade"
        )
        conn.execute(ACCOUNT_FIXTURE)
        accounts = snapshot(conn, ("local_accounts", "local_sessions"))
        alembic(socket, "baseline", "upgrade", IDENTITY_REVISION)
        verify_revision(conn, IDENTITY_REVISION)
        for table in IDENTITY:
            require(conn.execute(f"SELECT count(*) FROM {table}").fetchone() == (0,), table)
        conn.execute("INSERT INTO hosted_projects (project_id) VALUES ('fixture-project')")
        insert = """
            INSERT INTO hosted_owners (id, project_id, uid)
            VALUES (gen_random_uuid(), 'fixture-project', 'fixture-owner')
        """
        conn.execute(insert)
        try:
            conn.execute(insert)
        except psycopg.errors.UniqueViolation:
            pass
        else:
            raise AssertionError("Duplicate hosted mapping was accepted")
        identity_rows = conn.execute(
            "SELECT id, project_id, uid, accepted, suspended FROM hosted_owners"
        ).fetchall()
        alembic(socket, "baseline", "upgrade", SESSION_REVISION)
        verify_revision(conn, SESSION_REVISION)
        require(conn.execute("SELECT count(*) FROM hosted_sessions").fetchone() == (0,), "Sessions")
        conn.execute("""
            INSERT INTO hosted_sessions (token_hash, owner_id, csrf_token, expires_at)
            SELECT 'fixture-session', id, 'fixture-csrf', now() FROM hosted_owners
        """)
        sessions = snapshot(conn, ("hosted_sessions",))
        alembic(socket, "baseline", "upgrade", INVENTORY_REVISION)
        verify_revision(conn, INVENTORY_REVISION)
        require(
            conn.execute(
                "SELECT id, project_id, uid, accepted, suspended FROM hosted_owners"
            ).fetchall()
            == identity_rows,
            "Hosted identities changed during inventory migration",
        )
        require(
            conn.execute("SELECT inventory_version, inventory_rows FROM hosted_owners").fetchone()
            == (0, []),
            "Existing owner did not receive an empty inventory",
        )
        conn.execute("UPDATE hosted_owners SET inventory_version = 1, inventory_rows = '[{}]'")
        alembic(socket, "baseline", "upgrade", "head")
        alembic(socket, "baseline", "check")
        verify_revision(conn, HOSTED_HEAD)
        conn.execute("""
            INSERT INTO published_refreshes (
                source, snapshot_sha256, published_at, eligible_events, eligible_observations,
                broader_events, broader_observations, first_event_date, last_event_date
            ) VALUES (
                'fixture', repeat('a', 64), '2026-01-01T12:00:00Z',
                1, 1, 1, 1, '2026-01-01', '2026-01-01'
            )
        """)
        require(
            conn.execute("SELECT registration_paused FROM hosted_projects").fetchone() == (False,),
            "Existing project registration policy changed",
        )
        identities = snapshot(conn, IDENTITY)
        shared = snapshot(conn, SHARED)
        alembic(socket, "baseline", "upgrade", "head")
        require(snapshot(conn, tuple(sessions)) == sessions, "Sessions changed on replay")
        require(snapshot(conn, IDENTITY) == identities, "Hosted identities changed on replay")
        require(snapshot(conn, SHARED) == shared, "Shared data changed on repeat upgrade")
        require(snapshot(conn, tuple(accounts)) == accounts, "Accounts changed on repeat upgrade")
        print("Preserved catalog, evidence, LAN accounts, sessions and hosted mappings.")
        print("Rejected duplicate Firebase project and UID.")
        verify_roles(socket, "baseline", conn)


@contextmanager
def disposable_cluster(pg_bin):
    pg_ctl = pg_bin.resolve() / "pg_ctl"
    version = run(pg_ctl, "--version", capture_output=True, text=True).stdout.strip()
    if not version.startswith("pg_ctl (PostgreSQL) 17."):
        raise ValueError(f"PostgreSQL 17 required; found {version}")
    print(version, flush=True)

    # Ignore inherited libpq settings. Every connection names the private socket explicitly.
    for name in tuple(os.environ):
        if name.startswith("PG"):
            del os.environ[name]
    with TemporaryDirectory(prefix="scout-pg17-", dir="/tmp") as socket:
        data = Path(socket) / "data"
        log = Path(socket) / "postgres.log"
        run(
            pg_ctl.with_name("initdb"),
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
        run(pg_ctl, "-D", data, "-l", log, "-o", f"-k {socket} -p 5432 -h ''", "start")
        try:
            with connect(socket, "postgres", ADMIN) as admin:
                require(170000 <= admin.info.server_version < 180000, "Server is not PostgreSQL 17")
                require(
                    admin.execute("SHOW listen_addresses").fetchone() == ("",),
                    "Rehearsal server has a TCP listen address",
                )
                for role in (OPERATOR, RUNTIME):
                    admin.execute(
                        sql.SQL("CREATE ROLE {} LOGIN NOINHERIT").format(sql.Identifier(role))
                    )
            yield socket
        finally:
            run(pg_ctl, "-D", data, "-m", "fast", "stop")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pg-bin", type=Path, required=True, help="PostgreSQL 17 bin directory")
    parser.add_argument("--regression", action="store_true", help="Also run pytest with Chromium")
    parser.add_argument("--seed", action="store_true", help="Also rehearse synthetic seeding")
    parser.add_argument(
        "--publish", action="store_true", help="Also rehearse manual WBO publishing"
    )
    args = parser.parse_args()
    with disposable_cluster(args.pg_bin) as socket:
        rehearse(socket)
        if args.seed:
            from scripts.rehearse_hosted_seed import rehearse_seed

            rehearse_seed(socket)
        if args.publish:
            from scripts.rehearse_publish_wbo import rehearse_publish

            rehearse_publish(socket)
        if args.regression:
            create_database(socket, "regression")
            with connect(socket, "regression", ADMIN) as admin:
                # Existing PostgreSQL pytest fixtures create one schema per test.
                admin.execute(
                    sql.SQL("GRANT CREATE ON DATABASE regression TO {}").format(
                        sql.Identifier(OPERATOR)
                    )
                )
            run(
                sys.executable,
                "-m",
                "pytest",
                "-q",
                "--run-browser",
                # The cluster clears inherited PG* settings. The recovery test needs
                # the verified binary directory to start its own disposable cluster.
                env={**database_env(socket, "regression"), "PG17_BIN": str(args.pg_bin.resolve())},
            )


if __name__ == "__main__":
    main()
