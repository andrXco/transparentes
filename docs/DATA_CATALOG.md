# Data catalog

Paths are relative to the repository root. Keep downloads immutable, outputs under `data/processed/` and checksum lists under `data/manifests/`. [Local data instructions](../data/README.md) explain verification. The catalog and checksums can travel with the code. The raw inputs, metrics extracts and original handoff ZIPs stay local.

## Source files

| Source | Local path | Scope and use |
| --- | --- | --- |
| DANE CENU 2024 | `data/processed/cenu-2024.json` | Municipal economic-unit counts for Cali, Pereira and Manizales. Required for the application. The embedded SHA-256 identifies the source response. The file manifest hashes the normalized JSON. |
| DANE MGN/CNPV 2018 | `data/raw/dane/mgn2018/` | Original `SHP_MGN2018_INTGRD_MANZ.zip`, data dictionary workbook and `MGN_ANM_MANZANA` shapefile with all six sidecars. Keep them together. Select the full block ID beginning with `66001` for Pereira. |
| DANE MGN 2021 | `data/raw/dane/mgn2021/SHP_MGN2021_COLOMBIA.zip` | Separate geographic vintage. No automatic substitution for 2018 census geometry. |
| CRC mobile coverage | `data/raw/crc/Datos_Cobertura Movil_1T_2023 a 2T_2026.csv` | Population-centre observations by period, technology and signal. Do not sum overlapping operator coverage or infer individual connectivity. |
| Copernicus EMS | `data/raw/copernicus/EMSR916_products.zip` | Source archive. Verify AOI02, exact product, observation time and selected vector layer before processing. |
| RUD | `data/raw/rud/reporte-consolidado-rud.xlsx` and `data/raw/rud/rud_history.json` | Restricted originals. Their contents and publication status have not been reviewed here. Keep them out of sample output, uploads, tests and the public API. |
| DANE statistics via Croma | `data/processed/metrics.jsonl` and `metrics.csv` in the same directory | Equivalent representations for ingestion and review. Only JSONL feeds the loader. |
| Pereira barrios | ArcGIS source in `scripts/ingestion/ingest.py` | Acquired separately with `--barrios`. Requires network access even in dry-run mode. |
| Street-map assets | `scripts/fetch_maps.py`, `scripts/maps.py` | Local OSM cache in `.local/osm/` and derived SVG files in `web/`. The prepared client already includes its map assets. |

The December 2026 technical handoff describes 244 statistical rows. These include 56 CNPV and 48 IPM municipal records for 2018, 130 GEIH metropolitan rolling-period records for January–October 2026 and 10 exploratory EMICRON records for Risaralda in 2025. The last group uses national weights and should not be published as official departmental estimates.

The same handoff reports 4,787 census blocks, 486 barrios and 11,061 CRC observations for 76 population centres. These are historical inventory figures. No remote counts were queried during consolidation. A stored source, a verified observation and a layer available from the geographic API are different states.

## Preparation and destinations

Install the `data` dependency group as described in [Deployment](DEPLOYMENT.md). All three ingestion commands also support direct invocation from `scripts/ingestion/`. **Include `--dry-run` for validation.** Omitting it can create databases or tables and insert rows. The shared loader retains its legacy host and username defaults. Set the destination and ingestion identity explicitly before any authorized load. Use only reviewed public inputs, since inspection and the supplementary loader can print samples.

| Module | Inputs | ClickHouse destination under `territorial_recovery` |
| --- | --- | --- |
| `scripts.ingestion.ingest` | Local `--metrics`, optional `--barrios` or `--mgn PATH --code-field FIELD`. The full layer is read before filtering. | `source_metrics_v1` and `source_geometries_v1` |
| `scripts.ingestion.ingest_extra` | CSV, XLSX or JSON path, `--dataset`, `--source-url` and either `--municipality-field` or an explicit `--all-rows`. Select sheet/header or JSON path where needed. The CRC view expects `crc_mobile_coverage`. | `source_raw_records_v1` |
| `scripts.ingestion.ingest_disaster` | Extracted vector file, `--role damage` or `--role assessment_extent`, `--product-id` and `--observed-at` from the product metadata. | `source_disaster_geometries_v1` |

For a local metrics check, use the included command with the ignored JSONL present.

```sh
.venv/bin/python -m scripts.ingestion.ingest --metrics --dry-run
```

Use `python -m scripts.cenu --file PATH --output PATH` with a previously saved public response and a separate review output. Without `--file` this contacts DANE. Without `--output` it replaces the runtime baseline. Refresh checksums deliberately after reviewing a new release.

## SQL and versioning

`sql/analysis/analysis.sql` contains inventory, diagnostics and statistical queries. `sql/views/map_views.sql` defines `census_blocks_map_v1`, `comuna_census_metrics_v1` and `crc_population_centre_v1` in dependency order. Creating views changes the database. The map service reads the source table directly.

`sql/analysis/comuna_internet.sql` illustrates selecting one historical snapshot. Confirm its ID before reuse. Never sum multiple releases of the same observations. The loaders hash canonicalized rows for snapshot identity. Raw-file SHA-256 values serve a separate file-integrity check. See [Methodology](METHODOLOGY.md) for denominator and interpretation limits.
