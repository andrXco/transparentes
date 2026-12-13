FROM python:3.14.3-slim-bookworm@sha256:f21c0d5a44c56805654c15abccc1b2fd576c8d93aca0a3f74b4aba2dc92510e2 AS python-base

# D7: the React bundle is compiled here and served by FastAPI from the same origin.
# Compose passes ../frontend as the named build context "frontend".
FROM node:22-bookworm-slim@sha256:bb1bfa8eeb0ecbb463fc52f1b689d147b73f53cc57ab6cf0d22eb27504e27070 AS frontend-build
WORKDIR /frontend
RUN corepack enable
COPY --from=frontend package.json pnpm-lock.yaml ./
RUN pnpm install --frozen-lockfile
COPY --from=frontend . .
RUN pnpm build

FROM python-base AS dependencies
COPY --from=ghcr.io/astral-sh/uv:0.10.11@sha256:3472e43b4e738cf911c99d41bb34331280efad54c73b1def654a6227bb59b2b4 /uv /usr/local/bin/uv
WORKDIR /app
ENV UV_PYTHON_DOWNLOADS=never
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-cache

FROM python-base AS runtime
WORKDIR /app
ENV PATH="/app/.venv/bin:${PATH}" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    TRANSPARENTES_DATABASE_PATH=/var/lib/transparentes/sqlite/transparentes.sqlite3 \
    TRANSPARENTES_EVIDENCE_PATH=/var/lib/transparentes/evidence \
    TRANSPARENTES_FRONTEND_DIST_PATH=/app/frontend-dist

RUN groupadd --gid 10001 transparentes \
    && useradd --uid 10001 --gid 10001 --no-create-home transparentes \
    && install -d -o 10001 -g 10001 /var/lib/transparentes/sqlite \
    && install -d -o 10001 -g 10001 -m 0750 /var/lib/transparentes/evidence

COPY --from=dependencies /app/.venv .venv
COPY --from=frontend-build /frontend/dist frontend-dist
COPY . ./
USER 10001:10001
EXPOSE 8000
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000"]
