# Entorno local y primer piloto de Pereira

[Índice de documentación](../README.md) · [Plan por fases](MVP.md)

El equipo empieza con un entorno común de Docker Compose. La API usa SQLite como base relacional para el piloto local, con datos ficticios de Pereira (`66001`). La plataforma de despliegue se define después de validar la demo.

## Arrancar con Docker Compose

Desde la raíz del repositorio, con Docker en modo de contenedores Linux y Compose 2.24 o posterior:

```sh
docker compose up --build --wait
```

La primera construcción descarga las imágenes base, instala las dependencias de `backend/uv.lock` y compila el frontend con las de `frontend/pnpm-lock.yaml`. Compose pasa `frontend/` como contexto adicional de la construcción. Con `docker build` directo, agrega `--build-context frontend=frontend`. Al arrancar, el contenedor aplica las migraciones de Alembic y después inicia FastAPI.

| Para comprobar… | Abre |
| --- | --- |
| Aplicación web (las diez pantallas) | [`/`](http://127.0.0.1:8000/) |
| Salud del servicio | [`/health`](http://127.0.0.1:8000/health) |
| Swagger UI | [`/docs`](http://127.0.0.1:8000/docs) |
| Esquema de las rutas implementadas | [`/openapi.json`](http://127.0.0.1:8000/openapi.json) |

Si el puerto 8000 está ocupado, define `TRANSPARENTES_PORT=8001` en el entorno de la terminal o en un archivo `.env` en la raíz, y abre el puerto configurado. El archivo `backend/.env` es opcional y se usa para las variables de la aplicación. Compose fija la ruta de SQLite dentro del volumen `sqlite-data`.

```sh
docker compose ps
docker compose logs api
docker compose exec api alembic current
docker compose down
```

`docker compose down` detiene el entorno y conserva el volumen. Usa `docker compose up --build --wait` después de actualizar la rama para reconstruir la imagen y aplicar nuevas migraciones.

Las evidencias de entrega (#88) se guardan en el mismo volumen, en `/var/lib/transparentes/evidence` (`TRANSPARENTES_EVIDENCE_PATH`). Un volumen creado antes de #88 no tiene ese directorio, y el servicio, que corre como usuario sin privilegios, no puede crearlo: la subida responde `503 unavailable`. Créalo una sola vez:

```sh
docker compose run --rm --no-deps -u 0 --cap-add CHOWN --cap-add FOWNER --entrypoint install api -d -o 10001 -g 10001 -m 0750 /var/lib/transparentes/evidence
```

Un volumen nuevo ya lo trae creado desde la imagen.

La migración inicial crea las tablas de municipios, entidades, programas e identidad seudónima, y registra el código DIVIPOLA de Pereira.

## Cargar los fixtures de Pereira

El comando `demo seed` registra las entidades y programas ficticios y luego importa las dos fuentes de [`backend/fixtures/pereira`](../../backend/fixtures/pereira/README.md). Necesita `TRANSPARENTES_IDENTITY_KEY` en `backend/.env` o en el entorno.

```sh
docker compose exec api python -m app.cli demo seed --city 66001
```

Imprime un resumen por fuente y las filas que hay que revisar o reintentar, sin identidades. La primera carga crea 7 apoyos y rechaza una fila; repetirla deja los apoyos sin cambios. En modo nativo, ejecuta `uv run --locked --offline python -m app.cli demo seed --city 66001` desde `backend/`.

## Arranque nativo en Windows

Para consultar reportes en la demo, configura las credenciales en
`TRANSPARENTES_INSTITUTION_CREDENTIALS` con un token aleatorio distinto por
actor. Asigna `"municipalities":["66001"]` a la credencial de
`alcaldia-pereira`, `"municipalities":["76001"]` a la de `alcaldia-cali`
y `"municipalities":["17001"]` a la de `alcaldia-manizales`.
Sin ese campo, la credencial recibe una lista vacía de reportes.

Para mostrar la consulta institucional de integridad (#69), custodia puede
publicar el manifiesto y su firma en dos archivos configurados como
`TRANSPARENTES_CHECKPOINT_MANIFEST_PATH` y
`TRANSPARENTES_CHECKPOINT_SIGNATURE_PATH`. Configura además
`TRANSPARENTES_CHECKPOINT_PUBLIC_KEY` con la clave pública Ed25519 de 64
caracteres hexadecimales. Las rutas relativas se resuelven desde `backend/`.
La API solo lee estos archivos; si falta la clave o alguna ruta, el campo
`checkpoint` de `/v1/integrity` es `null`.

El [issue #1](https://github.com/andrXco/transparentes/issues/1) también se puede verificar con Python 3.12 a 3.14 y `uv` instalados. Desde la raíz, ejecuta en PowerShell:

```powershell
Set-Location backend
Copy-Item .env.example .env
uv sync --locked
uv run --locked --offline alembic upgrade head
uv run --locked --offline uvicorn app.main:app --host 127.0.0.1 --port 8000
```

En modo nativo, SQLite usa `backend/data/transparentes.sqlite3` por defecto. Define `TRANSPARENTES_DATABASE_PATH` en el entorno o en `backend/.env` para usar otra ruta. Las rutas relativas se resuelven desde `backend/`.

Desde `backend/`, ejecuta `uv run --locked --offline pytest` para verificar la migración y la API. Una vez instaladas las dependencias, las verificaciones locales funcionan sin conexión.

## Reproducir la CI del backend

Desde la raíz, usa PowerShell 7.4 o posterior con `uv` 0.10.11. La CI usa Python 3.14.3, igual que el contenedor del backend. `uv` puede descargar esa versión si hace falta.

```powershell
Set-Location backend
$env:UV_PYTHON = '3.14.3'
uv lock --check
uv sync --locked
uv run --locked pytest
$previousDatabasePath = $env:TRANSPARENTES_DATABASE_PATH
$env:TRANSPARENTES_DATABASE_PATH = Join-Path ([System.IO.Directory]::CreateTempSubdirectory().FullName) 'transparentes.sqlite3'
uv run --locked python -c "import subprocess, sys; heads = subprocess.check_output([sys.executable, '-m', 'alembic', 'heads'], text=True); print(heads, end=''); sys.exit(0 if len(heads.splitlines()) == 1 else 'Expected exactly one Alembic head')"
uv run --locked alembic upgrade head
$env:TRANSPARENTES_DATABASE_PATH = $previousDatabasePath
```

Las pruebas incluyen la validación del contrato OpenAPI. Alembic comprueba que haya exactamente una cabeza y aplica todas las migraciones a un archivo SQLite nuevo en un directorio temporal.
