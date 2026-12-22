# Local accounts

Run the desktop Deck Scout server as a single Uvicorn worker bound to
`127.0.0.1:8000` with `--no-proxy-headers`. PostgreSQL stays on loopback.
Account creation and password reset happen in an interactive terminal on the host.

```sh
rtk proxy env DATABASE_URL=postgresql+psycopg://scout@127.0.0.1:55432/scout .venv/bin/alembic upgrade head
rtk proxy env DATABASE_URL=postgresql+psycopg://scout@127.0.0.1:55432/scout .venv/bin/python -m scripts.local_account create owner
```

Open **Local account inventory** in the Builder and sign in. Choose **Review
guest copy** to inspect the saved guest collection, then explicitly save or
replace the account inventory. Unresolved rows keep their original names, kinds
and quantities. The signed-in Builder reads and edits the account inventory.
The guest copy stays in browser storage for use after signing out. The host
command also accepts `reset-password` in place of `create` and revokes that
account's sessions.

The account API uses a secure, HTTP-only, host-only cookie and denies caching.
Login requires the same origin and an application header. Saving and signing
out also require the active session's CSRF token. The single worker admits at
most five sign-in attempts per minute per username or client address and 20
total. The limiter resets on restart. Inventory reads and writes derive the
owner from the session. Bulk replacement checks the inventory version inside
the write transaction. Quantity edits carry the version last read for that
part. Edits to different parts can both save. A stale edit to the same part
shows the saved and proposed values for review. Zero-quantity rows retain
their versions after removal. Bulk CSV import, guest copy, and clearing use
the full inventory version. CSV previews leave the shared catalog untouched.

## Connect a phone over LAN HTTPS

The Mac advertises its Bonjour name on the home network. The managed LAN
listener derives its current IPv4 address and subnet from Wi-Fi (`en0`) when it
starts. The URL stays the same across DHCP changes. Run `start` again after the
Mac changes networks or addresses to rebind the listener.

```sh
rtk proxy .venv/bin/python -m scripts.lan_https start
rtk proxy .venv/bin/python -m scripts.lan_https status
rtk proxy .venv/bin/python -m scripts.lan_https stop
rtk proxy .venv/bin/python -m scripts.lan_https renew
```

Use the URL printed by `start` or `status`, such as
`https://your-mac.local:8444/`. Keep the Mac awake and the phone on the
same Wi-Fi. Install and trust
`data/local/lan-https/ca/Deck-Scout-Home-CA.cer` on the phone once, then sign in
with the existing account. On iPhone, enable full trust for **Deck Scout Home
LAN CA** under **Settings → General → About → Certificate Trust Settings**.

The server runs under the logged-in Mac user's launchd session. It survives
closing the terminal. After logging out or rebooting, run `start` again.
The listener checks the exact HTTPS hostname and the client's LAN subnet.
Its endpoint allowlist covers the UI, public catalog and evidence, and account
operations. PostgreSQL and the desktop HTTP listener stay on loopback.

`status` reports the current 90-day server certificate's expiration.
Run `renew` before that date. It issues a fresh certificate from the same
local CA, verifies it, and briefly restarts the LAN listener if it was running.
Phones keep trusting the same CA. If startup with the new certificate fails,
the command restores the previous certificate and attempts to restart it.
The CA has a five-year lifetime. Keep its private key and server keys on the
Mac under ignored `data/local/lan-https/`. Transfer only the public `.cer`
file. The CA from the temporary IP-address probe is separate.

Edits save to PostgreSQL. The other device checks for updates when the app
opens or returns to the foreground. **Reload saved inventory** also fetches
the latest copy. If a quantity save loses its response, the open tab keeps
the proposal and checks PostgreSQL before retrying. Sign-in sessions are
separate on the desktop and phone.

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
