# HTTP contracts

Each process publishes its own `/openapi.json`. Keep DIVIPOLA, H3, snapshot, case and feature identifiers as strings. The two APIs share a path prefix and have separate origins.

## Application · `app.main:app`

`GET /` serves the client. `GET /healthz` checks the local store and reports `synthetic: true`. The paths below are relative to `/api/v1`. API responses carry `Cache-Control: no-store`. The interactive documentation routes are disabled.

| Method and path | Contract |
| --- | --- |
| `GET /catalog` | Pilot vocabulary, zones and synthetic examples for each city. |
| `GET /baseline` | Local CENU 2024 municipal aggregates and provenance. |
| `GET /summary` | Synthetic coverage, case and program summaries. |
| `GET /zones.geojson` | Synthetic H3 FeatureCollection. Optional `city` filters the collection. |
| `GET /deliveries` | Public delivery records for the required `city`. |
| `GET /recovery` | Aggregate follow-up observations. |
| `POST /verify` | JSON `code` with a `TC-` case reference or `VR-` receipt. Optional `amount` in COP. |
| `POST /priority` | Four integer scores from 0 through 100 named `damage`, `vulnerability`, `criticality` and `unmet`. Returns priority and weights. |
| `GET /cases` | Operator list. Requires `city`. Optional `sector`, `status`, `search` and `page` starting at 1. Returns `total`, `counts` and up to 24 `records`. |
| `GET /cases/{ref}`, `GET /cases/{ref}/graph` | Operator detail and relationship graph. |
| `POST /cases` | Operator intake. Requires the four priority inputs plus `subject`, `org`, `zone`, `sector`, `loss`, `amount`, `evidence` and `channel`. Returns 201. |
| `POST /cases/{ref}/actions` | Operator transition. Send the current `version`, `action` and the applicable evidence or follow-up fields. |
| `POST /portfolio` | Operator simulation for `budget` and 1–24 unique `refs`. Does not move funds. |

Cities are Cali `76001`, Pereira `66001` and Manizales `17001`. Only use simulated `SIM-` subjects from the exercise. Use `Authorization: Bearer <token>` for operator routes when `OPERATOR_KEY` is configured. Send a UUID `Idempotency-Key` for both intake and actions. Reuse that UUID only for a retry of the same request. Actions include `validate`, `allocate`, `deliver`, `reconcile`, `resolve` and `followup`. Check the schema for field constraints. Errors include 401 for operator access, 409 for conflicts and 422 for invalid inputs.

The existing Worker in `hosting/` uses `X-Demo-Workspace` for workspace state. It implements the client exercise separately and does not supply the Python baseline or graph routes.

## Canonical geographic API · `services/map_api/map_api.py`

The service exposes GET endpoints and interactive documentation at `/docs`. Municipality defaults to Pereira `66001`, the only supported municipality. The app's synthetic H3 codes cannot be used as census-block identifiers.

| Path | Behavior |
| --- | --- |
| `/health/live` | Process liveness. No database query. |
| `/health` | Checks the reader with `SELECT 1`. |
| `/api/v1/territories` | Static municipality list. |
| `/api/v1/layers` | Returns `municipality_code`, `geographic_layers` with snapshot IDs and sources, and `pending_layers`. |
| `/api/v1/map/features` | Returns a GeoJSON FeatureCollection with `snapshot_id`, `total_matching` and `next_offset`. |
| `/api/v1/zones/{zone_id}/metrics` | Census-block metrics for a feature ID, with provenance, population, mixed-use units and dwelling internet exclusion. |

For geographic data, select a layer from `/api/v1/layers?municipality=66001`. Use `layer=census_block` (default) or `layer=barrio` on the features route. Supply `snapshot_id` whenever the layer has multiple snapshots. Preserve that ID while paging. The metrics route accepts `municipality` and `snapshot_id` for census blocks only.

`bbox=west,south,east,north` uses longitude and latitude in degrees. Intersections are filtered before pagination, ordered by feature ID. `offset` defaults to 0 and `limit` defaults to 500 with a range of 1–1000. Pass the returned `next_offset` with the same filters until it is null.

| Status | Examples |
| --- | --- |
| 404 | Unsupported municipality, missing layer, unknown snapshot or block. |
| 409 | Ambiguous snapshot selection or duplicate block ID. |
| 422 | Invalid code format, layer, bounds or page arguments. |
| 502 | The upstream query failed. |
| 503 | Missing reader configuration or more than 10,000 features in one snapshot. |

Successful versioned GET responses allow private caching for 300 seconds. Other responses use `no-store`. GZIP starts at 1,024 bytes when negotiated. Each process caches up to 16 metadata entries for 900 seconds, two indexed feature snapshots for 3,600 seconds and 512 metric lookups for 3,600 seconds. A cold lookup reads the full bounded snapshot. A small page size does not reduce that first read.
