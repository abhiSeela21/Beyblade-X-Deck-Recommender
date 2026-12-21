# Local accounts

Run Deck Scout as a single Uvicorn worker bound to `127.0.0.1:8000` for this
stage, with `--no-proxy-headers`. PostgreSQL stays on loopback. Account creation and password reset happen
in an interactive terminal on the host.

```sh
rtk proxy env DATABASE_URL=postgresql+psycopg://scout@127.0.0.1:55432/scout .venv/bin/alembic upgrade head
rtk proxy env DATABASE_URL=postgresql+psycopg://scout@127.0.0.1:55432/scout .venv/bin/python -m scripts.local_account create owner
```

Open **Local account inventory** in the Builder and sign in. Choose **Review
guest copy** to inspect the saved guest collection, then explicitly save or
replace the account inventory. Unresolved rows keep their original names, kinds
and quantities. The account copy is separate from guest storage and the Builder
continues to use the guest collection during this stage. Use **Sign out** to end
the session. The host command also accepts `reset-password` in place of
`create` and revokes that account's sessions.

The account API uses a secure, HTTP-only, host-only cookie and denies caching.
Login requires the same origin and an application header. Saving and signing
out also require the active session's CSRF token. The single worker admits at
most five sign-in attempts per minute per username or client address and 20
total. The limiter resets on restart. Inventory reads and writes derive the
owner from the session. Bulk replacement checks the inventory version inside
the write transaction. Each row carries the version of its last quantity
change for the later sync stage.

## PostgreSQL backup rehearsal

Store custom-format dumps as private files under ignored `data/local/backups/`.
After the accounts migration they include password hashes, session records and
private inventories. Run the following from the repository root with a fresh
archive filename and a new scratch database name. The restore's clean option
replaces the empty public schema created with the scratch database.

```sh
rtk proxy mkdir -p -m 700 data/local/backups
rtk proxy sh -c 'umask 077 && pg_dump -h 127.0.0.1 -p 55432 -U scout -Fc --schema=public -f data/local/backups/scout-YYYYMMDD.dump scout'
rtk proxy createdb -h 127.0.0.1 -p 55432 -U scout scout_restore_check
rtk proxy pg_restore -h 127.0.0.1 -p 55432 -U scout --clean --if-exists --exit-on-error --single-transaction -d scout_restore_check data/local/backups/scout-YYYYMMDD.dump
```

Compare row counts and contents with the source snapshot, including matched and
unresolved inventory rows, before removing the scratch database. Keep the live
database separate from the restore check. If restoring a backup for actual use,
revoke restored sessions before reopening Deck Scout.
