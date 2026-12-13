# Working on Transparentes

- Preserve uncommitted changes. Check `git status --short --branch` before editing. Keep the frontend and authentication contracts stable during maintenance.
- `app.main:app` owns the synthetic ledger, H3 zones and the static `web/` client. `hosting/` contains the Worker adapter and its Drizzle history. Keep published migrations intact.
- `services/map_api/map_api.py` is the canonical read-only Pereira API. Keep it independent of the transactional app. Preserve existing paths, method names, query defaults, snapshot selection, pagination and response shapes. Keep IDs as strings.
- From the root use `uv sync --locked --inexact --group data`, then `./run` for the app. For the map use `.venv/bin/python -m uvicorn map_api:app --app-dir services/map_api --host 127.0.0.1 --port 8080`. Use only `services/map_api/` as the Cloud Run source.
- Use `scripts/ingestion/` for loaders, `sql/analysis/` for queries and `sql/views/` for views. Validate locally with `--dry-run`. Loading without it can write to ClickHouse. Keep database changes and publication separate from local verification.
- Protect `data/GeoEspacial/`, `data/raw/`, `.env*` and `.local/`. Never open, stage, copy, upload or print administrator credentials. Check tracking by filename only. Keep original datasets byte-identical. Use synthetic fixtures in tests.
- Run `.venv/bin/python -m pytest -q` and `.venv/bin/python -m scripts.smoke` with a local SQLite configuration. Map tests mock the database. See [deployment notes](docs/DEPLOYMENT.md) for isolated checks.
