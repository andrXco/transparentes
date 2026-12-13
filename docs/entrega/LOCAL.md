# Primera fase · Base de datos de Pereira en Firebase

[Índice de documentación](../README.md) · [Plan por fases](MVP.md)

El primer incremento implementa en Firebase la base de datos de apoyos de Pereira (`66001`). Los registros de prueba representan fuentes simuladas y conservan la procedencia del apoyo y su estado inicial.

## Resultado de la fase

- Definir el servicio de base de datos de Firebase y el modelo inicial de apoyos de Pereira.
- Cargar registros ficticios de Pereira y poder consultarlos en Firebase.
- Comprobar que cada registro conserva su municipio, fuente y estado, con acceso limitado a quienes estén autorizados.

La siguiente fase prueba el recorrido completo del apoyo en Pereira. Después se incorporan las otras ciudades, el tablero y, en la fase final, WhatsApp. [Secuencia de implementación](MVP.md#secuencia-de-implementación)

## Backend reproducible con SQLite

El piloto local del [issue #1](https://github.com/andrXco/transparentes/issues/1) usa datos ficticios y SQLite. En Windows, desde un checkout limpio con Python 3.12 a 3.14 y `uv`, ejecuta en PowerShell:

```powershell
Set-Location backend
Copy-Item .env.example .env
uv sync --locked
uv run --locked --offline alembic upgrade head
uv run --locked --offline uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Con Uvicorn en ejecución, usa otra terminal para comprobar la API:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
(Invoke-RestMethod http://127.0.0.1:8000/openapi.json).openapi
```

La primera migración crea las tablas de municipios, entidades, programas e identidad seudónima y deja disponible el código DIVIPOLA de Pereira. SQLite escribe en `backend/data/transparentes.sqlite3` por defecto. Define `TRANSPARENTES_DATABASE_PATH` en el entorno o en `backend/.env` para usar otra ruta. Las rutas relativas se resuelven desde `backend/`.

Desde `backend/`, `uv run --locked --offline pytest` valida la migración repetida, salud y OpenAPI sobre una base temporal. Una vez instaladas las dependencias, estos comandos funcionan sin red ni servicios remotos.
