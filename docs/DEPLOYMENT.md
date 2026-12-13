# Running and packaging Transparentes

Use the repository root for development. The only Cloud Run source directory is **`services/map_api/`**. The commands here prepare and verify local processes. None publish a service.

## Application and tests

Python 3.12 and uv are the reference environment. `pyproject.toml` and `uv.lock` define the application and dependency groups. The `dev` group includes the geographic libraries for tests. The `data` group adds file readers and geospatial processing. The `research` group is optional. `--inexact` keeps independently installed packages in an existing checkout.

```sh
uv sync --locked --inexact --group data
uv lock --check
.venv/bin/python -m pytest -q
smoke_dir=$(mktemp -d)
DATABASE_URL="sqlite:///$smoke_dir/test.sqlite" OPERATOR_KEY= .venv/bin/python -m scripts.smoke
```

For a persistent local exercise, use a shell without a remote `DATABASE_URL`. A fresh checkout starts with SQLite at `.local/demo.sqlite`. The launcher uses uv when available and falls back to the root `requirements.txt` for an application-only installation. It binds to `127.0.0.1:8000` unless `HOST` or `PORT` are set.

```sh
./run
```

Open `http://127.0.0.1:8000/`. Use `/healthz` and `/openapi.json` for local checks. The browser acceptance test creates and updates synthetic cases. For an isolated exercise use these commands in separate terminals, with a fresh temporary directory for each run.

```sh
# Terminal 1, from the root
exercise_dir=$(mktemp -d)
DATABASE_URL="sqlite:///$exercise_dir/demo.sqlite" OPERATOR_KEY= HOST=127.0.0.1 PORT=18000 ./run
```

```sh
# Terminal 2, from the root, with Chromium available
.venv/bin/python -m scripts.browser_check --url http://127.0.0.1:18000
```

Screenshots go to `.local/screens/`. The app initializes its tables and seed on startup. For PostgreSQL, configure a persistent `MATCH_SECRET` of at least 32 bytes. Keep the secret stable for the life of a database. The local default is stored in `.local/match.key`. `OPERATOR_KEY` enables the existing bearer check. `.env.example` lists variables and is never loaded automatically.

## Geographic service

For day-to-day development after the root sync, run the following from the root.

```sh
.venv/bin/python -m uvicorn map_api:app --app-dir services/map_api --host 127.0.0.1 --port 8080
```

For parity with the image, create a dedicated environment in a fresh path. The service has four direct pins in `requirements.in`. Its generated `requirements.txt` includes the transitive dependencies for Python 3.12. The regeneration command is in the file header.

```sh
uv venv --python 3.12 .local/map-venv
uv pip install --python .local/map-venv/bin/python -r services/map_api/requirements.txt
uv pip check --python .local/map-venv/bin/python
.local/map-venv/bin/python -m uvicorn map_api:app --app-dir services/map_api --host 127.0.0.1 --port 8080
```

For the isolated service tests, add the test client separately. ClickHouse calls are mocked.

```sh
uv pip install --python .local/map-venv/bin/python -c services/map_api/requirements.txt httpx==0.28.1
.local/map-venv/bin/python -m unittest discover -s tests -p 'test_map*.py'
```

`GET /health/live` and `GET /api/v1/territories` work without secrets. Use `/health/live` for automated liveness. `GET /health` performs a real database query when configured. A 503 is expected without reader configuration.

| Setting | Value |
| --- | --- |
| `CLICKHOUSE_HOST` | Bare DNS name. HTTPS is supplied by the service. |
| `CLICKHOUSE_PORT` | HTTPS port, default 8443. |
| `CLICKHOUSE_USERNAME` | Dedicated reader with SELECT access to `territorial_recovery.source_geometries_v1`. |
| `CLICKHOUSE_PASSWORD` | Reader password supplied at runtime by the secret manager. |
| `API_CORS_ORIGINS` | Optional comma-separated exact browser origins. CORS is independent of caller authorization. |

Keep all administrator credentials outside the checkout. Have the credential owner revoke and replace any key whose exposure cannot be ruled out. No API, test or build needs the administrator key. Use an independent identity for authorized ingestion.

## Cloud Run build boundary

The repository root excludes everything from Docker and Google Cloud source uploads. Use only the self-contained `services/map_api/` directory. Its Google Cloud allowlist contains `Dockerfile`, `.dockerignore`, `requirements.txt` and `map_api.py`. Inspect the list locally without uploading anything.

```sh
(cd services/map_api && gcloud meta list-files-for-upload)
```

The image uses Python 3.12 slim, a non-root user and one Uvicorn worker on `0.0.0.0` with the supplied `PORT` or 8080. Keep ingress and invocation restricted until reviewed. The old handoff suggested 1 CPU, 512 MiB, 0–1 instances, concurrency 8 and a 90-second timeout. These are unverified sizing suggestions. Measure cold-load memory with representative geometry before adopting them. Caches are per worker.

## Existing Worker build

The separate Node project uses `hosting/package-lock.json`. Its Drizzle history remains under `hosting/drizzle/`. Run `npm ci` in `hosting/` only when installing from that lock. The local exercise exporter expects an already initialized `.local/site/.openai/hosting.json`. It updates that local checkout and writes a deterministic synthetic seed. Use it only when intentionally refreshing that checkout.

```sh
.venv/bin/python -m scripts.export_demo
(cd .local/site && node build.mjs)
node hosting/preview.mjs
```

The preview uses Miniflare and disposable local D1 at `127.0.0.1:8787`. Its migration history and generated Worker bundle stay separate from the Cloud Run image.
