# Transparentes

Transparentes coordinates simulated recovery assistance for businesses in Cali, Pereira and Manizales. The application serves its Spanish web client and ledger together. A separate read-only service exposes versioned geographic evidence for Pereira.

## Run locally

Use Python 3.12 and uv from the repository root. Start the application with no remote `DATABASE_URL` in the environment.

```sh
./run
```

Open [the application](http://127.0.0.1:8000/) or its [OpenAPI schema](http://127.0.0.1:8000/openapi.json). The default database is local SQLite. The app includes its small CENU reference snapshot and needs no national datasets.

For development, tests and the separate geographic API, use a second terminal.

```sh
uv sync --locked --inexact --group data
.venv/bin/python -m pytest -q
smoke_dir=$(mktemp -d)
DATABASE_URL="sqlite:///$smoke_dir/test.sqlite" OPERATOR_KEY= .venv/bin/python -m scripts.smoke
.venv/bin/python -m uvicorn map_api:app --app-dir services/map_api --host 127.0.0.1 --port 8080
```

The [map liveness check](http://127.0.0.1:8080/health/live), [territory list](http://127.0.0.1:8080/api/v1/territories) and [API explorer](http://127.0.0.1:8080/docs) work without credentials. Map data queries require a separately configured ClickHouse reader. The Cloud Run source directory is **`services/map_api/`**.

## Repository guide

| Need | Reference |
| --- | --- |
| Component ownership and boundaries | [Architecture](docs/ARCHITECTURE.md) |
| Routes, schemas and compatibility | [API](docs/API.md) |
| Files, provenance and loader paths | [Data catalog](docs/DATA_CATALOG.md) and [local data](data/README.md) |
| Isolated environments and build context | [Deployment](docs/DEPLOYMENT.md) |
| Estimation and interpretation | [Methodology](docs/METHODOLOGY.md) |
| Previous handoffs and remaining checks | [Handoff](docs/HANDOFF.md) |
