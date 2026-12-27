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
  runtime grants, synthetic import and replay. Pytest runs the hosted API,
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
Docker resolves base image tags at build time. Record the image digest when
preparing a deployment.
