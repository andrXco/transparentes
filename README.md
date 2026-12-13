<p align="center">
  <img src="frontend/public/assets/traza/mark.svg" width="88" height="88" alt="Traza app icon">
</p>

# Transparentes

Transparentes is a civic-tech prototype built by **Cinco Reyes** to track earthquake recovery assistance for informal merchants in Cali, Pereira, and Manizales, Colombia. The web app, **Traza**, gives merchants a private way to follow their cases and gives the public a way to see what assistance was delivered, where, when, and for how much.

[What we built](#what-we-built) · [App preview](#app-preview) · [Architecture](#architecture) · [Run locally](#run-locally) · [Project guide](docs/PROJECT_GUIDE.md) · [Hackathon](#hackathon)

## The problem

After the earthquake, street vendors, shopkeepers, and other informal merchants lost inventory, places to sell, or access to customers. Merchants working outside formal business registries could miss programs that relied on those records. Cities and aid providers kept separate lists, making it hard to tell where aid had already reached someone and where gaps remained. Merchants needed to know where their case stood, and the public needed verifiable figures on deliveries and spending. [Challenge context](https://hack.usecroma.com/retos/apoyos-que-se-pueden-seguir/md)

## What we built

| For | What Traza provides |
| --- | --- |
| Merchants | Register directly or claim an assisted registration, request aid, follow their private case history in the **Aid Passport**, and confirm receipt. |
| Institutions | Import municipal and private records, review applications, resolve possible duplicates, record approvals and deliveries, attach delivery evidence, and enter corrections or recovery updates. |
| The public | Explore aid deliveries and totals in Colombian pesos in the **Public Observatory**, see official territorial indicators, and report suspected irregularities through the public API. |

### How a case moves through Traza

1. A merchant requests aid or an institution imports a case. Each import keeps the organization, source system, and external record ID so the same batch can be safely retried.
2. An institution reviews the case. The system flags overlapping assistance of the same type for the same merchant, including across municipalities. Authorized reviewers resolve alerts with a recorded reason.
3. The institution records the decision and delivery. It can attach evidence or append a correction, and the merchant can check the case timeline and confirm receipt.
4. A projection combines delivered aid by municipality, month, and aid type for the Observatory. The public sees totals from groups that meet the privacy thresholds.

[Support lifecycle](docs/mapas/recorrido-apoyo.puml) · [Duplicate review](backend/DUPLICATE_REVIEW.md) · [API contract](docs/arquitectura/openapi.yaml)

## App preview

Traza’s Spanish-language interface covers merchant intake and lookup, public oversight, and institutional casework. These desktop and mobile design references show the intended experience. The [frontend integration matrix](docs/frontend/INTEGRACION.md) tracks the API integration for each screen.

| Aid Passport | Public Observatory |
| --- | --- |
| [<img src="docs/frontend/vistas/composite/04-pasaporte.webp" width="380" alt="Aid Passport design showing a private case timeline on desktop and mobile">](docs/frontend/vistas/composite/04-pasaporte.webp) | [<img src="docs/frontend/vistas/composite/05-observatorio.webp" width="380" alt="Public Observatory design showing delivery totals and city filters on desktop and mobile">](docs/frontend/vistas/composite/05-observatorio.webp) |

[Application form](docs/frontend/vistas/composite/02-solicitud.webp) · [Institutional registry](docs/frontend/vistas/composite/08-registro-institucional.webp) · [Delivery form](docs/frontend/vistas/composite/10-registro-de-entrega.webp) · [All ten screen designs](docs/frontend/vistas/composite)

## Architecture

FastAPI serves the React client and the API from the same origin. SQLite holds operational records and the public projection. A refresh command uses DuckDB to calculate aggregate figures. Territorial indicators come through a separate read path so they retain their source and geographic scope.

```mermaid
flowchart LR
    Web["Traza web app"] --> API["FastAPI"]
    API --> Ledger["SQLite case ledger"]
    API --> Evidence["Private evidence files"]
    Ledger --> Analytics["DuckDB aggregation"]
    Analytics --> Projection["SQLite public summary"]
    Projection --> API
    Snapshots["Croma and Socrata snapshots"] --> API
```

| Component | Implementation |
| --- | --- |
| Web client | React 19, TypeScript, Vite, and Tailwind CSS. The typed API client is generated from the OpenAPI contract. |
| API and persistence | FastAPI, SQLAlchemy, and Alembic. Merchant and institution credentials scope access to cases and evidence. |
| Integrity | The ledger appends status changes and corrections as events. SHA-256 links each event to the preceding event for that case, and Ed25519 signatures authenticate checkpoints held outside the backend. |
| Local environment | Docker Compose runs the API and web client together and keeps the SQLite database and evidence files in a persistent volume. |

[Architecture notes](docs/arquitectura/README.md) · [Checkpoint procedure](docs/entrega/CHECKPOINT.md)

## Verifiable history

Each case has its own SHA-256 event chain. The backend hashes a versioned representation of each event, including its sequence and the previous digest. A correction adds a new event and preserves the earlier record. The local verifier checks the whole chain against the stored head. An independently signed Ed25519 checkpoint lets a reviewer confirm that the recorded history still contains the certified prefix, even after valid events are added.

The project also uses HMAC-SHA-256 to derive pseudonymous merchant fingerprints and SHA-256 to check the contents of delivery evidence files. These mechanisms serve different parts of the architecture. The [integrity guide](docs/arquitectura/INTEGRITY.md) explains what each check covers and how to run it. [Independent validation record](https://github.com/andrXco/transparentes/issues/58)

## Data and transparency

- **Assistance records.** The demo uses fictional merchant identities, programs, and deliveries. The public summary uses the latest corrected amounts. By default, a group needs at least five deliveries and five distinct merchants to be published. The public API includes a source and cutoff timestamp. [Public aggregation](docs/entrega/ANALITICA.md)
- **Identity and evidence.** The ledger uses a pseudonymous merchant identifier derived with HMAC. Institutions can retrieve evidence files for their own cases. Public endpoints return aggregated aid figures and territorial indicators. [Data model](docs/datos/MODELO.md) · [API contract](docs/arquitectura/openapi.yaml)
- **Territorial context.** The Observatory uses DANE labor market and census indicators accessed through Croma, plus business registration counts from Confecámaras via Colombia’s open data portal. Each indicator retains its original geographic level, period, and source. The default local setup reads checked-in snapshots. [Data sources](docs/datos/FUENTES.md) · [Territorial snapshots](backend/snapshots/territorios/README.md)

## Run locally

From the repository root, use Docker with Linux containers and Docker Compose 2.24 or later.

```sh
docker compose up --build --wait
```

Open the [web app](http://127.0.0.1:8000/), the [Public Observatory](http://127.0.0.1:8000/#/observatory), or the [interactive API documentation](http://127.0.0.1:8000/docs). Compose applies the database migrations on startup. See the [local setup guide](docs/entrega/LOCAL.md) for port configuration and a native Windows setup.

## Three-city demo

On a fresh local instance, copy [`backend/.env.example`](backend/.env.example) to `backend/.env`, set `TRANSPARENTES_IDENTITY_KEY` to a random local value of at least 32 characters, and run the startup command above again so the service picks up the setting. Load the sample deliveries and refresh the Observatory.

```sh
docker compose exec -T api python -m app.cli demo seed --city 66001
docker compose exec -T api python -m app.cli demo seed --city 76001
docker compose exec -T api python -m app.cli demo seed --city 17001
docker compose exec -T api python -m app.cli analytics refresh
```

The demo shows a voucher flagged for review across Cali and Manizales, a training grant that can coexist with the voucher, and a corrected voucher amount in Pereira. The Observatory publishes the voucher groups for each city and suppresses groups below the privacy thresholds. [Three-city demo manifest](docs/entrega/DEMO-TRES-CIUDADES.md)

## Development and testing

From `backend/`, use Python 3.12–3.14 and uv to run the API, domain, and fixture tests.

```sh
uv sync --locked
uv run --locked pytest
```

From `frontend/`, use Node.js 22 and the pnpm version pinned in `package.json` to test and build the client. Use `pnpm dev` to run Vite with its local API proxy. [Frontend setup](frontend/README.md)

```sh
pnpm install --frozen-lockfile
pnpm test
pnpm build
```

GitHub Actions validates the backend, checks that the generated API types match the contract, builds the frontend, and smoke-tests the integrated container. The release workflow publishes images to GitHub Container Registry. The [deployment guide](docs/entrega/DESPLIEGUE.md) covers image digests, staging, promotion, and rollback. [Local acceptance scenarios](docs/entrega/ACEPTACION.md)

## Repository structure

| Path | Contents |
| --- | --- |
| [`backend/`](backend) | FastAPI application, migrations, synthetic city fixtures, territorial snapshots, and tests. |
| [`frontend/`](frontend) | Traza screens, assets, typed API client, and frontend tests. |
| [`docs/`](docs) | Product requirements, API contract, architecture diagrams, interface references, and demo guides. |
| [`scripts/`](scripts) and [`.github/workflows/`](.github/workflows) | Container smoke checks, continuous integration, and release automation. |

The `develop` branch also contains a separate [geographic evidence API](https://github.com/andrXco/transparentes/tree/develop/services/map_api) backed by ClickHouse and a [Telegram pilot](https://github.com/andrXco/transparentes/tree/develop/services/telegram_bot) for simulated household and business intake. See the [development branch guide](https://github.com/andrXco/transparentes/tree/develop#readme) for that environment.

## Documentation

| Topic | Reference |
| --- | --- |
| Full project guide and requirements matrix | [Project guide](docs/PROJECT_GUIDE.md) · [Requirements and verification matrix](docs/PROJECT_GUIDE.md#requirements-and-verification-matrix) |
| Project context and scope | [Project context](docs/CONTEXTO.md) · [Product requirements](docs/producto/REQUISITOS.md) · [MVP plan](docs/entrega/MVP.md) |
| Domain and design | [Data model](docs/datos/MODELO.md) · [Diagrams](docs/mapas/README.md) |
| Event history and cryptographic checks | [Integrity architecture](docs/arquitectura/INTEGRITY.md) · [Custody procedure](docs/entrega/CHECKPOINT.md) |
| API and client | [API reference](docs/arquitectura/API.md) · [Frontend README](frontend/README.md) |
| Repository workflow | [Collaboration guide](AGENTS.md) · [Documentation index](docs/README.md) |

## Hackathon

<a href="https://hack.usecroma.com/">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://hack.usecroma.com/brand/logo-govtech-blanco.png">
    <img src="https://hack.usecroma.com/brand/logo-govtech-negro.png" width="280" alt="GovTech Hackathon 2026">
  </picture>
</a>

Cinco Reyes participated in the **Transparency** track at GovTech Hackathon 2026, held on December 12–13 at Universidad del Rosario in Bogotá. Colombia’s Ministry of Information and Communications Technologies (MinTIC) set the challenge, *Trackable Recovery Assistance*, to make aid delivery easier to follow and verify while protecting personal information. [Official challenge brief](https://hack.usecroma.com/retos/apoyos-que-se-pueden-seguir) · [Event website](https://latamgovtech.com/hackathon)

## Credits

**Cinco Reyes** · [Project contributors](https://github.com/andrXco/transparentes/graphs/contributors)

Event marks and partner logos come from the [official hackathon site](https://hack.usecroma.com/).

| <img src="https://hack.usecroma.com/icon.png?icon.30okv94i5r6j2.png" width="36" height="36" alt="GovTech Hackathon icon"> | <img src="https://hack.usecroma.com/partners/croma.svg" width="74" alt=""> | <img src="https://hack.usecroma.com/partners/claude-community.webp" width="100" alt=""> | <img src="https://hack.usecroma.com/partners/motherduck.svg" width="96" alt=""> |
| :---: | :---: | :---: | :---: |
| GovTech Hackathon | Croma | Claude Community | MotherDuck |
| <img src="https://hack.usecroma.com/partners/typesafe.png" width="90" alt=""> | <img src="https://hack.usecroma.com/partners/clickhouse.png" width="96" alt=""> | <img src="https://hack.usecroma.com/partners/firecrawl.svg" width="86" alt=""> | |
| TypeSafe AI | ClickHouse | Firecrawl | |
