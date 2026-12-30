FROM ghcr.io/astral-sh/uv:0.12.13@sha256:b485bd65cc2cf1c9a93b3554012c9c3778cf7b1b5fd3d3096ce9e1226c97e1e6 AS uv

FROM node:24.18.1-slim@sha256:235600a8101ab264e117b1768e925532262668dc9b581ef1dd7d96ced463b8e7 AS frontend
WORKDIR /build
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --ignore-scripts --no-audit --no-fund
COPY frontend/index.html frontend/vite.config.ts frontend/tsconfig.json frontend/postcss.config.js ./
COPY frontend/public ./public
COPY frontend/src ./src
RUN npm run build

FROM python:3.13-slim@sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f AS runtime

COPY --from=uv /uv /uvx /bin/
ENV UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
RUN groupadd --gid 10001 scout && useradd --uid 10001 --gid scout --create-home scout
COPY --chown=scout:scout app ./app
COPY --from=frontend --chown=scout:scout /build/dist ./frontend/dist

FROM runtime AS local
COPY --chown=scout:scout migrations ./migrations
COPY --chown=scout:scout alembic.ini ./
COPY --chown=scout:scout data/sample_inventory.csv ./data/sample_inventory.csv
COPY --chown=scout:scout scripts/start.sh ./scripts/start.sh
USER scout
EXPOSE 8000
CMD ["sh", "scripts/start.sh"]

FROM runtime AS hosted
COPY hosted-requirements.txt ./
RUN uv pip install --require-hashes -r hosted-requirements.txt
COPY --chown=scout:scout scripts/start-hosted.sh ./scripts/start-hosted.sh
USER scout
EXPOSE 10000
CMD ["sh", "scripts/start-hosted.sh"]
