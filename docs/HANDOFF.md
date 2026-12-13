# Maintenance handoff

The December 2026 Pereira packages were compared locally. Use the source paths below for changes. Historical ZIPs remain in the ignored `.local/handoffs/` directory. They are recovery copies and are excluded from builds.

| Previous location | Canonical location and decision |
| --- | --- |
| `docs/transparentes_lowcost_api/` | `services/map_api/` retains the original optimized 0.2.0 source and Dockerfile. The runtime dependencies now include exact transitive pins. |
| `docs/transparentes_handoff_v2/` | The duplicate 0.1.0 API and older build variant are archived. The five original paths are preserved. The current version adds `/health/live`. Mocked service tests live in `tests/`. |
| `data/ingest*.py` and handoff loaders | `scripts/ingestion/` is the single implementation for the three loaders. Run from the root as modules or by script path. |
| Loose data files | `data/raw/` holds originals by source. `data/processed/` holds the three application or ingestion artifacts. `data/manifests/` holds checksums. |
| Embedded SQL and handoff examples | `sql/views/map_views.sql` defines views. `sql/analysis/` holds the inventory queries and the separate snapshot example. |
| Handoff instructions | [Architecture](ARCHITECTURE.md), [API](API.md), [data catalog](DATA_CATALOG.md), [deployment](DEPLOYMENT.md) and [methodology](METHODOLOGY.md). |

The optimized API source as received has SHA-256 `cac4aa5624e6ccaf860fb4a7ac390f508db38d9456d7f79564805e5d06a312c0`. Repeated source files were compared byte for byte before removing extracted copies. `data/manifests/handoffs.sha256` covers the three original ZIPs and a local archive of the alternate deployment directory. `data/manifests/datasets.sha256` covers the 17 relocated dataset files. See [verification commands](../data/README.md).

## Before any future release

- Keep the administrator key outside the repository in an approved secret store. A filename-only tracking check in this checkout cannot establish past exposure. Rotate or revoke the key if exposure is possible. Never supply it to the geographic service.
- Use a dedicated reader. Verify real snapshot availability, access grants, cache memory use and latency in a separately authorized environment. Local tests use mocked ClickHouse and disposable application stores.
- Review source permissions, disclosure rules, CRS and time coverage before adding layers. Pending layers and proposed endpoints from older notes are not active contracts.
- Use exactly `services/map_api/` for any future Cloud Run build. Keep the Worker checkout, Drizzle migrations, datasets, archives and local environments outside that source.
