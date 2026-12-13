# Architecture

Transparentes has two independently started ASGI applications. Both use a versioned HTTP API, but they serve different geographic units and carry different privileges.

| Component | Entry point | Data and responsibility |
| --- | --- | --- |
| Application | `app.main:app` via `./run` | Serves `web/`, coordinates synthetic cases and exposes H3 survey areas in three cities. |
| Geographic service | `map_api:app` under `services/map_api/` | Reads versioned Pereira census blocks and barrios from ClickHouse over HTTPS. |
| Hosted exercise | `hosting/worker.mjs` with `hosting/build.mjs` | Uses the same web files, an exported synthetic seed and isolated D1 changes. Drizzle migrations remain in `hosting/drizzle/`. |
| Data preparation | `scripts/ingestion/` | Prepares normalized statistical records, geometries, supplementary public sources and selected disaster vectors. |
| SQL | `sql/analysis/`, `sql/views/` | Contains diagnostic queries and optional ClickHouse views. Future ClickHouse migrations belong in `sql/migrations/`. |

## Application boundary

`app/catalog.py` holds the pilot vocabulary and H3 geometry. `fixtures.py` creates deterministic synthetic cases. The CENU baseline path is shared by the fixture provenance record, baseline endpoint and census exporter through `app.db.CENU_BASELINE`. Baseline totals never generate beneficiary identities.

`policy.py` validates inputs, computes priority, matches scoped tokens and estimates coverage. `domain.py` owns case transitions and audit events. `repository.py` persists these changes using the constraints and transactions in `db.py`. SQLite is the default. The PostgreSQL configuration requires a persistent matching secret. Startup initializes tables and synthetic data, so local checks must use a disposable or local database.

The JavaScript modules for territory, intake, cases, deliveries and impact consume the existing application routes. The service worker caches selected public responses and the shell. Assisted submissions retain idempotency keys when queued offline. No frontend redesign or authentication change is required to run either service.

## Why the geographic API stays separate

The app returns synthetic H3 polygons through `/api/v1/zones.geojson`. The standalone map service returns source geometries through `/api/v1/map/features` and metrics keyed by census-block ID. An H3 index is not a census-block ID. The existing client continues to call the app.

Version 0.2.0 of the geographic service retains all five 0.1.0 paths and adds `/health/live`. It adds bounded, demand-driven caches, exact intersection using Shapely STRtree and GZIP. A snapshot above 10,000 features is explicitly refused. The first request still loads the snapshot in memory.

Isolation keeps the service free of account, ledger, payment and database-initialization code. It issues parameterized SELECT queries against `territorial_recovery.source_geometries_v1 FINAL` with the ClickHouse read-only setting. Optional views are not runtime dependencies. Only the service needs a reader identity. The frontend never needs a database password.

See [API contracts](API.md), [deployment boundaries](DEPLOYMENT.md) and [source provenance](DATA_CATALOG.md).
