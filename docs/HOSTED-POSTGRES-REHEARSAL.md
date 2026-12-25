# Hosted PostgreSQL role and migration rehearsal

Task 03.1 passed on local PostgreSQL 17.11 with synthetic catalog, tournament,
account and session rows. The runner creates a fresh cluster in a private
temporary directory, disables TCP, and connects through that directory’s Unix
socket. It stops the cluster and removes the directory on exit. The rehearsal
uses local trust authentication on that socket and requires no credentials.

## Reproduce

From the repository root, with the project `.venv` and PostgreSQL 17 binaries
installed, run the following command. Substitute your PostgreSQL binary directory
if it differs from the Homebrew installation shown here.

```sh
rtk proxy .venv/bin/python -m scripts.rehearse_hosted_postgres \
  --pg-bin /opt/homebrew/opt/postgresql@17/bin
```

Add `--regression` to run the full pytest suite with Chromium. The runner sets
both `DATABASE_URL` and `TEST_DATABASE_URL` to a third scratch database for
that suite. Only there, the operator also gets database `CREATE` so the existing
test fixtures can create and drop their isolated schemas.

## Role matrix

The bootstrap administrator owns the database. It creates the two separate
logins without elevated attributes or role memberships, revokes `PUBLIC`
database access including `TEMPORARY`, grants each login `CONNECT`, and assigns
`public` schema ownership to `deck_scout_operator`. The rehearsal uses fresh
roles in a dedicated database.

| Scope | `deck_scout_operator` | `deck_scout_runtime` |
| --- | --- | --- |
| Connection | Direct operator connection | Separate login for the future app connection |
| `public` schema | Owner. Creates and migrates app objects and grants access. | `USAGE`. PostgreSQL denied creating objects in `public`, creating new schemas or temp tables, and altering or dropping shared tables. |
| Catalog and evidence | Owns tables and sequences. Can load and maintain shared rows. | `SELECT` on `parts`, `aliases`, `source_parts`, `events`, `combos`, `combo_components` and `observations`. PostgreSQL denied `INSERT`, `UPDATE`, `DELETE` and `TRUNCATE` on every one. |
| Operator and LAN tables | Owns `alembic_version`, `import_runs`, `recommendations`, `local_accounts` and `local_sessions`. | PostgreSQL denied reading, inserting and deleting rows in these tables and advancing app sequences. |
| Hosted identity | Owns `hosted_projects` and `hosted_owners`. Controls registration, acceptance and suspension. | Reads both tables. Inserts only `id`, `project_id` and `uid` on hosted owners. |
| New objects | Owns objects created by Alembic or operator SQL. | No automatic access. A future table, sequence, SQL function and enum type verified the default privileges. PostgreSQL also denied `SET ROLE deck_scout_operator`. |

Use the operator login for both Alembic and
[`scripts/hosted_runtime_grants.sql`](../scripts/hosted_runtime_grants.sql).
Alembic takes its connection from `DATABASE_URL`. The grant script assigns
schema usage, names the seven shared tables and two identity tables, and sets fail-closed
defaults for objects created by the operator in that database. PostgreSQL
applies default privileges according to the role that creates each object.
Routine execution and type usage must be revoked from `PUBLIC` at database
scope to remove their built-in defaults.
[PostgreSQL 17 default privileges](https://www.postgresql.org/docs/17/sql-alterdefaultprivileges.html)

Phase 2 opens no database connection. This access pattern prepares shared
catalog and evidence reads. The current local evidence loader also reads
`import_runs` for freshness. Review how hosted freshness is exposed when wiring
the hosted endpoints, along with explicit grants for the future hosted accounts,
inventory and sessions.

## Recorded Task 03.1 checks

| Path | Result |
| --- | --- |
| Empty database → `d2e9e4522dce` → `24c815818fe2` | `upgrade head` succeeded, `alembic check` found no pending schema operations, and the catalog was empty. |
| Seeded catalog baseline `d2e9e4522dce` → `24c815818fe2` | Compared full rows before and after across seven tables. Two parts, one alias, one source mapping, one event, one combo, two components and one observation matched. `alembic check` passed. |
| Seeded current baseline `24c815818fe2` → `head` | The repeat upgrade stayed at `24c815818fe2`. Catalog and evidence rows, one synthetic account with inventory JSON, and its linked session matched. |
| Effective permissions | Verified schema, table and sequence ownership. A direct runtime login read the same fixture rows as the operator on every granted table. Effective table, column and sequence privileges matched the runtime allowlist. Every denied SQL probe returned SQLSTATE `42501`. The operator created and used future objects that were private by default. |
| Regression | 624 tests passed with PostgreSQL and Chromium, with two dependency warnings. Ruff lint and format passed for the Deck Scout Python directories. |

The LAN database and provider endpoints were outside the rehearsal. Verification
of actual Neon role memberships, direct and pooled connections, and TLS belongs
to task 03.2 after provisioning approval.
