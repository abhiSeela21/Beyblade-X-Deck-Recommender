# Hosted release checks

Use a clean checkout with full Git history. The frozen evaluation tests read
commit `4ad327b`. Run from the repository root as a non-root user with
Python 3.13, uv 0.12.13, Node 24.18.1 with npm, PostgreSQL 17 binaries
and a running Docker daemon. The Auth emulator needs loopback port 9099.
The first run downloads dependencies, Chromium, Firebase CLI and Docker
base images. On Linux, install Chromium system libraries as in the workflow.

```sh
rtk proxy .venv/bin/python -m scripts.check_release
```

On a fresh checkout, use `rtk proxy python3.13 -m scripts.check_release`.
The runner creates its own temporary Python environment. If `pg_config`
points to another PostgreSQL version, set `PG17_BIN` to the PostgreSQL 17
binary directory. The workflow runs the same entry point on push and pull
request. Record the checked commit and GitHub Actions run separately.

## Individual checks

```sh
rtk proxy .venv/bin/python -m scripts.check_release suite
rtk proxy .venv/bin/python -m scripts.check_release firebase
rtk proxy .venv/bin/python -m scripts.check_release docker
```

- **Suite** checks the uv lock, installs the frozen Python dependencies
  and hash-verified hosted requirements, and checks compatibility. It runs
  Ruff, Node syntax checks and the tracked-file secret scan. The PostgreSQL
  rehearsal uses a private socket for clean and seeded Alembic upgrades,
  runtime grants, synthetic import, replay and manual WBO publishing. Pytest runs the hosted API,
  Firebase Admin integration and Chromium flows alongside the local suite.
  Check the summary for skips. Before committing, also run
  `rtk proxy .venv/bin/python scripts/check_secrets.py --staged`.
- **Firebase** starts the Auth emulator with Firebase CLI 16.0.1 and a
  demo project. Admin verifies a synthetic Google identity with revocation
  checking enabled. The hosted verifier must reject emulator mode with 503.
  The separate signed-token tests exercise the hosted exchange.
- **Docker** builds the hosted target and starts its default command with
  synthetic settings and networking disabled. The probe checks UID 10001,
  process health, the homepage and static assets inside the container.
  The database and API checks run in the suite. Use the hosted load rehearsal
  for resource and concurrency measurements.

The Python lock and hosted requirements fix package versions and hashes.
The CLI version is pinned, while npm resolves its transitive dependencies.
The Dockerfile pins both base image indexes by digest. Record the Git
revision, platform, local image ID and platform manifest. After approved
publication, verify the registry digest separately.

## Manual WBO publishing

Use `scripts.publish_wbo` with the approved snapshot, manifest, complete
collector receipt, stage registry and `--review-dir data/local/friday-wbo/review`.
The operator checks each private historical candidate against its pinned
revision and compares event identity, dates, holds and observations.
Keep candidate files private. Use the seed operator for the initial
baseline and manual publishing for later corrections.

## Render launch preparation

Use one **Free** web service in Oregon on the Hobby workspace. Select
Existing Image, specify the verified registry digest, keep the image's
default command, set `PORT=10000` and set the HTTP health path to `/health`.
Use manual releases. Creating the service starts deployment. Obtain owner
approval before publishing an image, changing the live schema, transferring
data or creating the service. [Render images](https://render.com/docs/deploying-an-image)
· [Health checks](https://render.com/docs/health-checks)

| Runtime setting | Value or source |
| --- | --- |
| `RENDER_EXTERNAL_HOSTNAME`, `RENDER_EXTERNAL_URL` | Supplied by Render. Use its assigned subdomain without a custom domain. |
| `DECK_SCOUT_PUBLIC_ORIGIN` | Leave unset. Startup checks the assigned hostname against the HTTPS URL and rejects a conflicting override. |
| `DECK_SCOUT_TRUSTED_PROXIES` | Leave unset until the ingress and spoofed-header checks pass. Shared peers share a visitor quota. |
| `DATABASE_URL` | Pooled Neon `deck_scout_runtime` URL with verified TLS and required channel binding. |
| `FIREBASE_PROJECT_ID`, `FIREBASE_WEB_API_KEY`, `FIREBASE_WEB_APP_ID` | The registered Firebase web app's matching project ID, browser key and app ID. |
| `FIREBASE_ADMIN_CREDENTIALS_FILE` | `/etc/secrets/firebase-admin.json`, mounted from the service's secret file. |
| `DECK_SCOUT_DELETION_CONFIG_FILE` | `/etc/secrets/deletion.json`. A separate secret file with the Drive folder, file-scoped OAuth client and refresh token, and base64-encoded 32-byte encryption key. |
| `DECK_SCOUT_MAINTENANCE` | Leave unset during normal service. A nonzero value returns 503 for application traffic. Canonical GET and HEAD `/health` still report process health. |
| `DECK_SCOUT_SUPPORT_EMAIL` | Owner-approved public support mailbox. Check delivery before opening registration. |

Use the operator's private credential store for the database URL and a
dedicated, unexpired Admin credential with Firebase user lookup access.
Verify the project, permissions and JSON readability as UID 10001. Keep
the direct operator URL, test credentials and private data off Render.
Use runtime settings only. [Render defaults](https://render.com/docs/environment-variables)
· [Secret files](https://render.com/docs/configure-environment-variables)

Before opening registration, verify the dedicated deletion configuration
with a synthetic account. The JSON fields are `folder`, `client_id`,
`client_secret`, `refresh_token` and `key`. Verify the encrypted marker
can be read back and reconciled during recovery. An absent configuration or
failed delivery rolls back deletion and returns 503. The one-time Drive
rehearsal used temporary credentials. Establish durable storage and
independent key custody before launch.

Before any approved transfer, check the target branch, current Alembic
revision, backup and reviewed migration path. Use the direct operator
connection from the Mac. Confirm the revision against the final checkout,
upgrade to the reviewed head, apply `scripts/hosted_runtime_grants.sql`
and run `alembic check`. Confirm runtime access to the required tables
and denial of DDL, catalog writes and private operator tables. Keep
registration closed. Process health needs a separate database readiness
check. The web image never runs migrations.

At approved launch, compare the HTTPS address shown in the owner's Render
dashboard with the assigned hostname. Check `/health` and the guest page.
Add only that hostname, without scheme, path or port, in Firebase
Authentication → Settings → Authorized domains. Check the exact entry
before enabling sign-up and opening app registration. Verify a real Google
session and inventory reload. [Firebase Google sign-in](https://firebase.google.com/docs/auth/web/google-signin)

### Rollback

For a failed first launch, suspend the service, close Firebase sign-up and
pause app registration if initialized. Confirm traffic has stopped. For a
later rollback, fence writes, preserve acknowledged edits and deletion
records, and verify the previous image supports the current schema. Use the
previous verified registry digest and recheck runtime settings, health,
database access and inventory before reopening. Keep access closed if
compatibility or recovery is uncertain. Verify the rollback image still
delivers encrypted deletion records. The synthetic rollback rehearsal uses
`43ee24c` to check inventory and independent deletion delivery. During
maintenance, confirm GET and HEAD `/health` return 200 on the assigned host
and the guest page returns 503. Check the database write fence separately.
After reopening, confirm the guest page returns 200. Suspend Render for
a full outage. A database restore requires a
separate recovery decision and reconciliation of later writes and deletions.
[Render rollbacks](https://render.com/docs/rollbacks)
