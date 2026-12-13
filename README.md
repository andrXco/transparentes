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

---

## Plataforma territorial y Telegram


Transparentes explora cómo hacer trazables los apoyos de reactivación para comerciantes informales afectados por el sismo en Pereira, Cali y Manizales. Busca que cada comerciante pueda consultar su caso y que la ciudadanía vea qué apoyos se entregaron, cuándo, dónde y por qué monto.

El proyecto responde a **«Apoyos que se pueden seguir»**, del track Transparencia del GovTech Hackathon 2026. «Cuentas Claras» es el nombre de producto propuesto. [Enunciado oficial del reto](https://hack.usecroma.com/retos/apoyos-que-se-pueden-seguir/md)

## Punto de partida

El entorno común del equipo arranca con Docker Compose y una base relacional SQLite para el piloto local de Pereira. La demo del reto debe cubrir las tres ciudades. La plataforma de despliegue se definirá después de validar la demo y WhatsApp queda para la última fase. [Requisitos de producto](docs/producto/REQUISITOS.md) · [Plan por fases](docs/entrega/MVP.md)

[Recorrido de un apoyo en PlantUML](docs/mapas/recorrido-apoyo.puml) · [Arranque con Docker Compose](docs/entrega/LOCAL.md#arrancar-con-docker-compose)

## Documentación

| Si necesitas… | Abre |
| --- | --- |
| Entender el problema, los actores y las decisiones abiertas | [Contexto del proyecto](docs/CONTEXTO.md) |
| Ver las prioridades y los criterios de aceptación | [Requisitos y evaluación del reto](docs/producto/REQUISITOS.md) |
| Consultar los antecedentes del diseño técnico | [Arquitectura previa](docs/arquitectura/README.md) y [API propuesta](docs/arquitectura/API.md) |
| Ver las entidades, sus relaciones y las fuentes | [Modelo de datos](docs/datos/MODELO.md) y [catálogo de fuentes](docs/datos/FUENTES.md) |
| Revisar la primera fase, las verificaciones y la demo | [Arranque con Docker Compose](docs/entrega/LOCAL.md#arrancar-con-docker-compose) e [implementación y demo](docs/entrega/MVP.md) |
| Consultar y renderizar las fuentes PlantUML | [Mapas y diagramas](docs/mapas/README.md) |

El [índice de documentación](docs/README.md) indica dónde actualizar cada tema cuando cambie el diseño.

## Colaboración

Consulta las [instrucciones del repositorio](AGENTS.md) para verificar tu cuenta de GitHub CLI, aplicar Conventional Commits, actualizar GitHub Projects y coordinar el trabajo en las pull requests.

### Integración con servicios desplegados

- [Guía de integración](docs/FRONTEND_INTEGRATION.md)
- [Servicio Telegram](services/telegram_bot/README.md)
- [Bot de Telegram](https://t.me/TransparentesColombiaBot)
