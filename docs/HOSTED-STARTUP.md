# Hosted startup

Build the hosted image from the project root with `rtk proxy docker build -t deck-scout-hosted:local .`. The default target starts `app.hosted:create_hosted_app` as UID 10001. Docker Compose selects the `local` target for the desktop application and its existing migrations and sample setup.

| Setting | Hosted contract |
| --- | --- |
| `PORT` | Internal HTTP port. Defaults to 10000. |
| `DECK_SCOUT_PUBLIC_ORIGIN` | The exact lowercase HTTPS origin without a trailing slash. Example `https://deck-scout.example`. |
| `DATABASE_URL` | A `postgresql+psycopg` URL for the Neon pooler with `sslmode=verify-full&sslrootcert=system`. Use a runtime role. Keep the separate direct migration connection on the operator machine. |
| `FIREBASE_PROJECT_ID` | The intended Firebase project ID. |
| `FIREBASE_ADMIN_CREDENTIALS_FILE` | Absolute path to a readable service-account JSON file with the matching project ID. Mount it at runtime as a provider secret file. |

The Phase 2 app checks configuration at startup and releases only the landing page, stylesheet, mark and process health response. It opens no database or Firebase connections. Local tests can supply a syntactically valid placeholder Neon URL and synthetic service-account JSON. Those fixtures never belong in deployment settings.

Use the canonical hostname in the HTTP `Host` header for local smoke tests. Publish the container port only on loopback. The provider edge terminates HTTPS in the eventual Render environment. Render uses the service hostname for HTTP health checks. Run with its default Docker command, set the health path to `/health`, and verify HTTPS and proxy behavior at release. [Render web services](https://render.com/docs/web-services#connect-to-your-web-service) · [Render health checks](https://render.com/docs/health-checks)

Keep credentials outside the build context and Git. For a planned rotation, install a replacement secret, restart the service and verify the new credential works before revoking the previous one. For suspected exposure, revoke the affected credential promptly and restore service with a fresh secret. Check database connectivity, migrations, and Firebase sign-in separately from process health once their phases are implemented.
