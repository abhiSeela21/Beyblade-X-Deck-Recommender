"""Verify the Task 03.2 Neon database using reversible, synthetic probes."""

import os
import re
from uuid import uuid4

import psycopg
from alembic.config import Config
from alembic.script import ScriptDirectory
from psycopg import sql
from sqlalchemy import event, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError, DBAPIError, TimeoutError

from app.db import make_session_factory
from app.hosted import create_hosted_engine, pooled_database_url

SHARED = (
    "parts",
    "aliases",
    "source_parts",
    "events",
    "combos",
    "combo_components",
    "observations",
    "published_refreshes",
)
PRIVATE = ("import_runs", "recommendations", "local_accounts", "local_sessions")


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def verify_direct(operator):
    revision = ScriptDirectory.from_config(Config("alembic.ini")).get_current_head()
    require(operator.pgconn.ssl_in_use, "Direct operator connection is not using TLS")
    require(170000 <= operator.info.server_version < 180000, "Expected PostgreSQL 17")
    installed = operator.execute("SELECT version_num FROM public.alembic_version").fetchall()
    require(installed == [(revision,)], f"Unexpected migration revision: {installed}")
    owner = operator.execute("""
        SELECT session_user = current_user AND pg_get_userbyid(nspowner) = current_user
        FROM pg_namespace WHERE nspname = 'public'
    """).fetchone()
    require(owner == (True,), "Direct operator does not own the public schema")


def open_neon_operator(env_var: str = "NEON_DIRECT_DATABASE_URL", *, empty: bool = False):
    """Open and verify a direct Oregon operator session factory at Alembic head."""
    direct = direct_operator_url(os.environ[env_var])
    require(
        direct.database == "deck_scout"
        and re.fullmatch(
            r"ep-[a-z0-9-]+(?:\.[a-z0-9-]+)*\.us-west-2\.aws\.neon\.tech", direct.host or ""
        )
        and not direct.host.split(".")[0].endswith("-pooler"),
        "Expected the direct Oregon operator connection with verified TLS",
    )
    factory = make_session_factory(direct)
    try:
        with factory() as session:
            session.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"))
            raw = session.connection().connection.driver_connection
            verify_direct(raw)
            if empty:
                verify_empty(raw)
        return factory
    except Exception:
        factory.kw["bind"].dispose()
        raise


def verify_empty(operator):
    for table in (
        *SHARED,
        *PRIVATE,
        "hosted_projects",
        "hosted_owners",
        "hosted_sessions",
        "hosted_deletions",
        "hosted_traffic",
    ):
        statement = sql.SQL("SELECT count(*) FROM public.{}").format(sql.Identifier(table))
        require(operator.execute(statement).fetchone() == (0,), f"Expected empty table: {table}")


def expect_denied(conn, statement):
    savepoint = conn.begin_nested()
    try:
        conn.exec_driver_sql(statement)
    except DBAPIError as exc:
        require(exc.orig.sqlstate == "42501", f"Unexpected SQLSTATE for {statement}")
    else:
        raise RuntimeError(f"Runtime was allowed to execute {statement}")
    finally:
        savepoint.rollback()


def verify_runtime(conn, username, marker):
    raw = conn.connection.driver_connection
    require(raw.pgconn.ssl_in_use, "Pooled runtime connection is not using TLS")
    role = conn.exec_driver_sql("""
        SELECT session_user, current_user,
               rolsuper OR rolcreaterole OR rolcreatedb OR rolreplication OR rolbypassrls,
               EXISTS (SELECT 1 FROM pg_auth_members WHERE member = pg_roles.oid)
        FROM pg_roles WHERE rolname = current_user
    """).one()
    require(
        role == (username, username, False, False), "Unexpected runtime attributes or membership"
    )
    for table in SHARED:
        conn.exec_driver_sql(f"SELECT count(*) FROM public.{table}").scalar_one()
        writes = conn.exec_driver_sql(
            "SELECT has_any_column_privilege(%s, 'INSERT, UPDATE, REFERENCES'), "
            "has_table_privilege(%s, "
            "'DELETE, TRUNCATE, TRIGGER, MAINTAIN, SELECT WITH GRANT OPTION')",
            (f"public.{table}", f"public.{table}"),
        ).one()
        require(writes == (False, False), f"Runtime has excess rights on {table}")
    for table, column in (("parts", "name"), ("events", "title")):
        count = conn.exec_driver_sql(
            f"SELECT count(*) FROM public.{table} WHERE {column} = %s", (marker,)
        ).scalar_one()
        require(count == 1, f"Runtime could not read synthetic {table} evidence")
        expect_denied(conn, f"UPDATE public.{table} SET {column} = {column} WHERE false")
    expect_denied(conn, "INSERT INTO public.parts DEFAULT VALUES")
    expect_denied(conn, "DELETE FROM public.events WHERE false")
    expect_denied(conn, "CREATE TABLE public.connectivity_probe (id integer)")
    expect_denied(conn, "CREATE TEMP TABLE connectivity_probe (id integer)")
    expect_denied(conn, "SELECT * FROM public.alembic_version")
    for table in PRIVATE:
        expect_denied(conn, f"SELECT * FROM public.{table}")
    sequences = conn.exec_driver_sql("""
        SELECT oid FROM pg_class
        WHERE relnamespace = 'public'::regnamespace AND relkind = 'S'
    """).all()
    require(sequences, "Expected application sequences")
    for (oid,) in sequences:
        granted = conn.exec_driver_sql(
            "SELECT has_sequence_privilege(%s::oid, 'USAGE, SELECT, UPDATE')", (oid,)
        ).scalar_one()
        require(not granted, "Runtime has unexpected sequence privileges")


def verify_pool(engine, username, marker):
    with engine.connect() as conn:
        verify_runtime(conn, username, marker)
        stale = conn.connection.driver_connection
    # Simulate an already-closed idle client socket while its record remains in the pool.
    stale.close()
    with engine.connect() as first, engine.connect() as second:
        require(first.connection.driver_connection is not stale, "Pool reused a closed client")
        for conn in (first, second):
            require(
                conn.exec_driver_sql("SELECT current_user").scalar_one() == username,
                "Runtime query failed after pool reconnect",
            )
        try:
            with engine.connect():
                raise RuntimeError("Pool allowed a third client checkout")
        except TimeoutError:
            pass
    print(
        "Pooled TLS, runtime reads and denials, two-client cap, and stale-client reconnect passed."
    )


def direct_operator_url(value):
    try:
        direct = make_url(value)
    except (ArgumentError, ValueError):
        raise ValueError("Invalid direct operator URL") from None
    require(
        direct.drivername == "postgresql+psycopg"
        and direct.port in (5432, None)
        and direct.username == "deck_scout_owner"
        and direct.password
        and direct.query
        == {"sslmode": "verify-full", "sslrootcert": "system", "channel_binding": "require"},
        "Expected the direct operator login and verified TLS",
    )
    return direct


def main():
    direct = direct_operator_url(os.environ["NEON_DIRECT_DATABASE_URL"])
    pooled = pooled_database_url(os.environ["NEON_POOLED_DATABASE_URL"])
    label, suffix = pooled.host.split(".", 1)
    expected_host = f"{label.removesuffix('-pooler')}.{suffix}"
    require(
        direct.host == expected_host
        and direct.database == pooled.database
        and direct.username != pooled.username,
        "Expected matching Neon endpoints with distinct logins and verified TLS",
    )
    engine = create_hosted_engine(pooled)

    @event.listens_for(engine, "connect")
    def verify_client_tls(connection, _record):
        require(connection.pgconn.ssl_in_use, "New pooled client is not using TLS")

    marker = f"neon-connectivity-{uuid4().hex}"
    try:
        with psycopg.connect(
            **direct.translate_connect_args(username="user", database="dbname"),
            **dict(direct.query),
            connect_timeout=10,
            autocommit=True,
        ) as operator:
            verify_direct(operator)
            verify_empty(operator)
            with operator.transaction():
                operator.execute(
                    """
                    INSERT INTO public.parts
                        (id, kind, name, normalized_name, configuration,
                         duplicate_group, metadata_json)
                    VALUES (-1, 'blade', %s, %s, 'conventional', '', '{}')
                """,
                    (marker, marker),
                )
                operator.execute(
                    """
                    INSERT INTO public.events
                        (id, source, local_id, title, occurred_at, timezone, format_code,
                         source_url, combo_status, raw)
                    VALUES (-1, 'fixture', %s, %s, now(), 'UTC', 10,
                            'https://example.invalid/fixture', 'available', '{}')
                """,
                    (marker, marker),
                )
            try:
                verify_pool(engine, pooled.username, marker)
            finally:
                with operator.transaction():
                    operator.execute(
                        "DELETE FROM public.parts WHERE id = -1 AND name = %s", (marker,)
                    )
                    operator.execute(
                        "DELETE FROM public.events WHERE id = -1 AND title = %s", (marker,)
                    )
                verify_empty(operator)
            print(
                "Direct PostgreSQL 17 TLS, ownership and revision verified. Fixture rows removed."
            )
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
