#!/bin/sh
set -eu
.venv/bin/alembic upgrade head
.venv/bin/python -m app.cli seed-sample
exec .venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000
