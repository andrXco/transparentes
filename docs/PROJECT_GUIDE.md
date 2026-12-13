# Transparentes project guide

Cinco Reyes built **Transparentes** for the Transparency track at GovTech Hackathon 2026. The project follows recovery assistance for informal merchants in Cali, Pereira, and Manizales. **Traza** is the name of its Spanish-language web interface. The implementation and screen coverage described here were reviewed against the pilot baseline on `main`. [Project README](../README.md) · [Pilot baseline](https://github.com/andrXco/transparentes/commit/81d54a22519b37cddaf0686fc7c355800762206b) · [Official challenge](https://hack.usecroma.com/retos/apoyos-que-se-pueden-seguir)

## Problem and scope

Municipal and private organizations keep separate records. A merchant who has lost stock or a place to sell can miss assistance entirely, receive conflicting information about a request, or appear in two registries for similar aid. Public oversight needs to answer what was delivered, when, where, and for how much while protecting individuals.

The prototype uses fictional identities, municipal and private source records, and scripted deliveries for the three cities. Real open-data snapshots provide statistical context. The pilot demonstrates traceability and privacy controls with repeatable inputs. Its results describe the fixture scenario and API behavior. [Product requirements](producto/REQUISITOS.md) · [Source catalog](datos/FUENTES.md)

## Actors and permissions

| Actor | What they can do | Access boundary |
| --- | --- | --- |
| Public visitor | Read published aid totals and territorial indicators, or send a citizen report and receive a receipt ID. | Public endpoints return aggregates or receipts. |
| Merchant | Register or redeem an assisted registration code, submit a request to a configured program, follow a private case, and confirm a recorded delivery. | The merchant credential is scoped to the holder. File fingerprints appear in the private case view. |
| Institution | Import source records, review its cases, resolve its duplicate alerts, record decisions and deliveries, and manage evidence for those deliveries. | The bearer credential identifies the institution and actor. Report retrieval uses the municipalities configured on that credential. |
| Operator | Seed the pilot, rebuild the public summary, apply migrations, and verify chains or export a checkpoint. | These commands run in the backend environment with access to its configured data store. |
| Independent custodian | Sign a checkpoint outside the operational environment and preserve the dated manifest and detached signature. | The verifier receives the Ed25519 public key. The private signing key stays with the custodian. |

[OpenAPI contract](arquitectura/openapi.yaml) · [Merchant access design](arquitectura/propuesta-d5-credencial-comerciante.md) · [Custody procedure](entrega/CHECKPOINT.md)

## Case lifecycle

| Stage | What happens | Evidence retained |
| --- | --- | --- |
| Register | A merchant submits an application, or an institution imports a row for a supported program. An equivalent import can be retried using the organization, source system, and external record ID. | The case, receiving program, source record, and initial `registered` event. |
| Review | An institution starts review and records approval or rejection. The default duplicate policy compares the same merchant and aid type within an inclusive 30-day window across organizations or municipalities. | Append-only review and decision events. A possible match creates an alert for each side, with a recorded resolution reason from its owning institution. |
| Deliver | The institution records delivery after approval and resolution of its pending alerts. A voucher and training can coexist for the same merchant. | Delivery amount, date, source and actor, with optional PDF, JPEG or PNG evidence. |
| Correct or follow up | A correction references the latest delivery or correction. A recovery report records an outcome, and a merchant may confirm receipt once. | The original delivery, each subsequent event, and the evidence associated with the applicable event. |
| Publish | The refresh finds delivered cases, uses their effective amounts, and groups them by city, original delivery month, and aid type. | A public projection with counts, amounts in Colombian pesos, source, and cutoff timestamp. |

[Lifecycle diagram](mapas/recorrido-apoyo.puml) · [Business rules](../backend/app/supports.py) · [Duplicate review](../backend/DUPLICATE_REVIEW.md) · [Public projection](entrega/ANALITICA.md)

## System architecture

| Component | Implementation and rationale |
| --- | --- |
| Web interface | React 19, TypeScript, Vite, Tailwind CSS, and D3 for the Colombia map. FastAPI serves the built client and API on the same origin. The client types come from the checked-in OpenAPI contract. |
| API and domain | FastAPI routes validate requests and apply access rules. Python modules manage merchant identity, imports, case transitions, duplicate review, reports, and public reads. |
| Operational persistence | SQLAlchemy and Alembic manage SQLite. Writes that determine a new event sequence use a serialized transaction. The event, head and case transition commit together. Evidence files live on the persistent volume. |
| Analytics | SQLite resolves eligible deliveries, correction chains, and distinct-merchant counts. DuckDB receives the dimensions, amounts, and group counts. SQLite stores the resulting projection for public reads. |
| Open-data providers | The application reads local Croma and Socrata snapshots by default. The optional HTTP mode uses provider adapters. Data retains its original period, geographic level, source and retrieval date. |
| Integrity | SHA-256 links the events for each support case. Ed25519 signatures let an independent verifier check a previously certified chain prefix. HMAC-SHA-256 derives merchant identity fingerprints. SHA-256 also identifies evidence files and protects the stored representation of random merchant credentials. |

[Architecture diagram](../README.md#architecture) · [Backend architecture](arquitectura/README.md) · [Cryptographic integrity and verification](arquitectura/INTEGRITY.md)

## Data and publication

| Data | Scope in the pilot | How it is presented |
| --- | --- | --- |
| Program, requests, deliveries, and evidence | Municipal and private synthetic sources for Pereira (`66001`), Cali (`76001`), and Manizales (`17001`). | Private case views and public aggregate figures labeled as simulated. |
| DANE unemployment through Croma | October 2026 rolling quarter, corresponding to the metropolitan area. | The original metropolitan scope stays visible. |
| DANE multidimensional poverty and informal work deprivation through Croma | 2018 census, corresponding to the selected municipality. | The original census year and municipal scope stay visible. |
| Confecámaras RUES through datos.gov.co | Active individual business registrations, counted by chamber jurisdiction. | Counts retain the chamber scope and source cutoff. |

The public API publishes a fixed cell only when it meets both thresholds. The defaults are five deliveries and five distinct merchants. Requests pending delivery are outside the projection. Corrections change the amount while preserving the original month, and the client sums only the cells it receives. A failed refresh preserves the last committed summary. [Data model](datos/MODELO.md) · [Territorial snapshots](../backend/snapshots/territorios/README.md) · [Aggregation and suppression](entrega/ANALITICA.md)

## Requirements and verification matrix

The IDs match the original requirements. An API test establishes backend behavior. Screen references and open issues describe the current browser coverage.

| ID | Requirement | Implementation and verification |
| --- | --- | --- |
| RF01 | Accessible merchant registration | Registration accepts a limited characterization, and the request endpoint routes it to a configured municipal program. The browser intake remains a prototype flow on `main`. [Citizen request tests](../backend/tests/test_citizen_requests.py) · [Merchant UI PR](https://github.com/andrXco/transparentes/pull/87) |
| RF02 | Traceable register across sources | Imports retain provenance, isolate bad rows, and preserve results on equivalent retries. [Import tests](../backend/tests/test_imports.py) · [Three-city fixture tests](../backend/tests/test_demo_deliveries.py) |
| RF03 | Detect possible duplicate aid before delivery | The default policy flags eligible pairs, routes review to the owning institution, and blocks a pending delivery until resolution. [Duplicate tests](../backend/tests/test_duplicates.py) |
| RF04 | Follow each case from registration through delivery | The API records state transitions and retains the ordered case history. [Case lifecycle tests](../backend/tests/test_supports.py) · [Institutional reads](../backend/tests/test_support_reads.py) |
| RF05 | Record delivery evidence and outcomes | The API supports delivery attachments, corrections, and recovery outcomes. Evidence is checked by content hash and case events by their chain. [Evidence tests](../backend/tests/test_evidence.py) · [Event integrity tests](../backend/tests/test_event_integrity.py) · [Independent validation](https://github.com/andrXco/transparentes/issues/58) |
| RF06 | Private merchant case tracking | The API restricts lookups and confirmations to the holder. Browser integration is tracked separately. [Merchant tests](../backend/tests/test_merchants.py) · [Merchant UI PR](https://github.com/andrXco/transparentes/pull/87) |
| RF07 | Public oversight dashboard | The Observatory reads published aid totals and territorial context. Tests reconcile the three-city figures with the expected cells. [Observatory data client](../frontend/src/screens/observatory/usePublicData.ts) · [Projection tests](../backend/tests/test_analytics.py) |
| RF08 | Citizen reports of irregularities | The API returns a receipt, excludes sender fields, and limits institutional reads by municipality. The report screen integration is tracked in its own PR. [Report tests](../backend/tests/test_reports.py) · [Report UI PR](https://github.com/andrXco/transparentes/pull/99) |
| RF09 | Open data with provenance | The snapshots carry official source and scope metadata, and the tests cover offline providers and the three cities. [Territorial tests](../backend/tests/test_territory_snapshots.py) · [Provider tests](../backend/tests/test_territory_providers.py) |
| RNF01 | Low-end device and limited connectivity | The app has mobile and desktop layouts, bundles fonts locally, and can serve territorial snapshots offline. Device and network validation is tracked separately. [Mobile references](frontend/vistas/mobile) · [Field validation task](https://github.com/andrXco/transparentes/issues/13) |
| RNF02 | Ease of use for people with limited digital skills | The ten-screen design provides dedicated flows for requesting support and checking status. Comprehension and accessibility require user validation. [Design references](frontend/vistas/composite) · [Acceptance plan](entrega/ACEPTACION.md) |
| RNF03 | Protect beneficiary identities | The demo uses synthetic identities, case-scoped reads, and independent publication thresholds. [Identity implementation](../backend/app/identity.py) · [Merchant tests](../backend/tests/test_merchants.py) · [Suppression tests](../backend/tests/test_analytics.py) |

## API and screen coverage

| Workflow | API entry points | Browser on `main` |
| --- | --- | --- |
| Registration and Aid Passport | `POST /v1/merchants`, `POST /v1/merchants/claim`, `POST /v1/me/supports`, `POST /v1/me/supports/{case_id}/lookup`, and `GET /v1/me/supports/{case_id}`. | Home and Passport include a prototype lookup flow. Request and receipt screens provide the prototype navigation for intake. |
| Institutional operations | `POST /v1/imports`, `GET /v1/supports`, `GET /v1/supports/{id}`, and the event, evidence, claim-code, duplicate-check and resolution routes. | Sign-in, registry, review, and delivery have design implementations. Their API integration is tracked in [PR #86](https://github.com/andrXco/transparentes/pull/86). |
| Observatory | `GET /v1/public/summary` and `GET /v1/public/territories`. | The Observatory and the public summary on the home screen fetch API data. The map identifies the three pilot cities. |
| Citizen report | `POST /v1/reports` for submission and `GET /v1/reports` for authorized institutional retrieval. | The report screen shows the prototype submission and receipt sequence. |
| Integrity | The local and signed checks are exposed through `python -m app.cli integrity`. | An institutional HTTP status endpoint is tracked in [issue #69](https://github.com/andrXco/transparentes/issues/69). |

[Complete API contract](arquitectura/openapi.yaml) · [Screen integration notes](frontend/INTEGRACION.md)

## Reproduce the three-city demo

1. Build and start the integrated container with the [local setup guide](entrega/LOCAL.md). Use a fresh SQLite database and a local test identity key.
2. Seed Pereira, Cali, and Manizales in that order with the [README commands](../README.md#three-city-demo). Re-run the seed to check that the same fixture records and deliveries are preserved.
3. Run `python -m app.cli analytics refresh` in the backend environment. Compare the public Observatory with the expected published cells below.
4. Inspect the cross-city voucher alert between Cali and Manizales, the compatible training aid in Cali, and the corrected voucher in Pereira in the [demo manifest](entrega/DEMO-TRES-CIUDADES.md).
5. Run the [local chain verification](arquitectura/INTEGRITY.md#run-the-verifiers). The [custody procedure](entrega/CHECKPOINT.md) documents independent verification of the signed checkpoint.

| City | Fixture deliveries | Published voucher deliveries | Published amount (COP) |
| --- | ---: | ---: | ---: |
| Pereira | 13 | 6 | 980,000 |
| Cali | 7 | 5 | 750,000 |
| Manizales | 7 | 5 | 750,000 |
| Total | 27 | 16 | 2,480,000 |

The total is calculated from the three published voucher cells for this guide. The API publishes the eligible cells. Other fixture deliveries sit in groups below at least one threshold. [Expected cells and reconciliation](entrega/DEMO-TRES-CIUDADES.md) · [Automated three-city reproduction](../backend/tests/test_demo_deliveries.py)

## Testing and delivery

| Layer | How it is checked |
| --- | --- |
| API and domain | Run `uv run --locked pytest` from `backend/`. Tests cover authorization, imports, transitions, evidence, provider contracts, and projections. The migration workflow also checks a fresh SQLite database. |
| Web client | From `frontend/`, run `pnpm install --frozen-lockfile`, `pnpm test`, and `pnpm build`. CI regenerates API types and compares them with the committed version. |
| Integrated image | Container CI builds the single-origin image and checks live HTTP responses for health, frontend assets, and the initialized public summary. |
| Release and recovery | The package workflow publishes image digests to GHCR. The deployment instructions cover staging checks, promotion, backups, and rollback. The delivery checkpoint and staging decision are tracked in issue #14. |

[Acceptance guide](entrega/ACEPTACION.md) · [Deployment and rollback](entrega/DESPLIEGUE.md) · [Staging and delivery task](https://github.com/andrXco/transparentes/issues/14)

## Related development

The `develop` branch contains a ClickHouse-backed geographic evidence service and a Telegram pilot for simulated household and business intake. Their deployment and verification belong to that branch’s environment. [Development branch guide](https://github.com/andrXco/transparentes/tree/develop#readme) · [Geographic API](https://github.com/andrXco/transparentes/tree/develop/services/map_api) · [Telegram pilot](https://github.com/andrXco/transparentes/tree/develop/services/telegram_bot)
