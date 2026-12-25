# Hosted startup

Build the hosted image from the project root with `rtk proxy docker build -t deck-scout-hosted:local .`. The default target starts `app.hosted:create_hosted_app` as UID 10001. Docker Compose selects the `local` target for the desktop application and its existing migrations and sample setup.

| Setting | Hosted contract |
| --- | --- |
| `PORT` | Internal HTTP port. Defaults to 10000. |
| `DECK_SCOUT_PUBLIC_ORIGIN` | The exact lowercase HTTPS origin without a trailing slash. Example `https://deck-scout.example`. |
| `DATABASE_URL` | A `postgresql+psycopg` URL for the Neon pooler with `sslmode=verify-full&sslrootcert=system` and the `deck_scout_runtime` login. Keep the separate direct migration connection on the operator machine. |
| `FIREBASE_PROJECT_ID` | The intended Firebase project ID. |
| `FIREBASE_ADMIN_CREDENTIALS_FILE` | Absolute path to a readable service-account JSON file with the matching project ID. Mount it at runtime as a provider secret file. |

The hosted app serves the landing page, stylesheet, mark, process health and the session endpoints below. Its lifespan creates a lazy database engine and initializes Firebase Admin on the first exchange. Startup and process health open no database or Firebase connections. Local tests use a placeholder Neon URL and synthetic service-account JSON. See the [Neon connectivity checks](NEON-CONNECTIVITY.md).

## Hosted session exchange

The hosted image installs Firebase Admin from the hash-pinned
`hosted-requirements.txt` after the shared dependencies. The local and frozen
environments retain their original `uv.lock`. The hosted verifier rejects
emulator configuration. It checks the Firebase ID token with revocation
enabled and requires a Google sign-in for the configured project within
the last five minutes. [Firebase Admin verification](https://firebase.google.com/docs/reference/admin/python/firebase_admin.auth#verify_id_token)

1. Send `POST /api/account/csrf` from the configured HTTPS origin. Keep the
   returned `csrf_token` in memory. The browser also receives a five-minute
   `__Host-deck-scout-login` cookie.
2. Send `POST /api/account/session` with the same origin, the token in
   `X-CSRF-Token` and a JSON object containing only `id_token`. A successful
   exchange clears the login cookie, replaces the device session and returns
   a new `csrf_token`. Use this new value for private writes.
3. Use `GET /api/account/session` to recover the current CSRF token after reload.
   Send `POST /api/account/logout` with the same origin and session CSRF header
   to delete that device session and clear its cookie.

Both cookies are host-only, Secure, HttpOnly and SameSite Strict. Account
responses use `Cache-Control: no-store`. The seven-day device cookie contains
an opaque random token. PostgreSQL stores its hash, owner, expiry and CSRF
value. Private requests recheck expiry, project, admission and suspension.
Firebase revocation is checked at exchange. To invalidate existing devices,
use the [operator revocation procedure](HOSTED-POSTGRES-REHEARSAL.md#task-042-session-controls).

Use the canonical hostname in the HTTP `Host` header for local smoke tests. Publish the container port only on loopback. The provider edge terminates HTTPS in the eventual Render environment. Render uses the service hostname for HTTP health checks. Run with its default Docker command, set the health path to `/health`, and verify HTTPS and proxy behavior at release. [Render web services](https://render.com/docs/web-services#connect-to-your-web-service) · [Render health checks](https://render.com/docs/health-checks)

Keep credentials outside the build context and Git. For a planned rotation, install a replacement secret, restart the service and verify the new credential works before revoking the previous one. For suspected exposure, revoke the affected credential promptly and restore service with a fresh secret. Check database connectivity, migrations, and Firebase sign-in separately from process health once their phases are implemented.
