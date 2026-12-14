FROM ghcr.io/astral-sh/uv:0.12.13 AS uv
FROM python:3.13-slim

COPY --from=uv /uv /uvx /bin/
ENV UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
RUN groupadd --gid 10001 scout && useradd --uid 10001 --gid scout --create-home scout
COPY --chown=scout:scout app ./app
COPY --chown=scout:scout migrations ./migrations
COPY --chown=scout:scout alembic.ini ./
COPY --chown=scout:scout data/sample_inventory.csv ./data/sample_inventory.csv
COPY --chown=scout:scout scripts/start.sh ./scripts/start.sh
USER scout
EXPOSE 8000
CMD ["sh", "scripts/start.sh"]
