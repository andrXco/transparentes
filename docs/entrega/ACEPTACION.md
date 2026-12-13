# Guion de aceptación local de Pereira

Para la demo de tres ciudades, usa el [manifiesto de fixtures](DEMO-TRES-CIUDADES.md).

Este guion valida el contrato y los recorridos de la API implementados en el piloto local. Usa identidades y ayudas ficticias, una SQLite temporal por prueba y no requiere servicios remotos.

## Preparación desde una copia limpia

Con Python 3.12–3.14 y `uv` instalados, en PowerShell:

```powershell
Set-Location backend
uv sync --locked
uv run --locked --offline python scripts/acceptance.py
```

El script crea una base SQLite temporal y la migra en cada prueba. No reutiliza `backend/data/transparentes.sqlite3` ni altera el contrato. El conjunto verifica `/health`, `/openapi.json`, los esquemas de las operaciones servidas, autorización institucional, transiciones, historial, consulta privada y confirmación repetida.

## Matriz

| Escenario | Entrada ficticia / petición | Resultado esperado | Verificación actual |
| --- | --- | --- | --- |
| Contrato y disponibilidad | `GET /health` y `GET /openapi.json` mediante el cliente HTTP local de FastAPI | `200`, `{"status":"ok"}` y esquema OpenAPI válido con las rutas implementadas | `test_local_health_and_openapi_endpoints`, `test_openapi_contract_and_served_operations` |
| Reintento del mismo apoyo | Repetir `POST /v1/supports` con la misma clave de origen municipal | `409 origin_conflict`; no se crea un segundo apoyo | `test_transitions_preserve_provenance_and_correct_by_appending` |
| Fila inválida aislada de importación | `POST /v1/imports` con una fecha sin zona horaria en una fila del lote | `rejected / invalid_request`; las filas válidas del lote se procesan | `test_pereira_sources_match_expected_results_and_counts` y `test_api_reports_each_row_independently` (#23) |
| Revisión previa a entrega | Intentar `delivered` antes de `approved` y luego entregar con la política por defecto y sin coincidencias | `409 invalid_transition` antes de aprobación y `201` al entregar sin alertas pendientes. Un fallo de escritura revierte el evento parcial. | `test_transitions_preserve_provenance_and_correct_by_appending`, `test_unit_of_work_rolls_back_and_default_review_allows_delivery` |
| Historial y corrección | Registrar `review_started`, `approved`, `delivered`, corregir el monto y reportar recuperación | Cada cambio se agrega como evento; el evento corregido sigue en el historial con su referencia | `test_transitions_preserve_provenance_and_correct_by_appending` |
| Caso propio y ajeno | Consultar el caso `DEMO-PEREIRA-01` con su credencial y con la credencial de `DEMO-PEREIRA-02` | El dueño ve su historial; la otra identidad recibe `404` | `test_private_case_is_owner_scoped_and_confirmation_is_idempotent` |
| Confirmación repetida | Repetir `POST /v1/me/supports/{case_id}/confirmation` para la misma entrega | Misma respuesta y un solo evento `merchant_confirmed` | `test_private_case_is_owner_scoped_and_confirmation_is_idempotent` |
| Reconciliación pública y privacidad | Cargar los fixtures de Pereira, refrescar la proyección y consultar `GET /v1/public/summary` | Solo se publica la celda de bono. La corrección se cuenta una vez y el resumen excluye identificadores operativos. | `test_observatory_fixtures_match_public_summary` y [guía local](ANALITICA.md) |
| Duplicidad plausible | Ejecutar `POST /v1/supports/{id}/duplicate-check` para las dos filas `DEMO-PEREIRA-01` de las fuentes municipal y privada | `review_required`; dos apoyos de `DEMO-PEREIRA-02` (`bono` y `capacitacion`) resultan `clear` | Política de prueba de #35 en `test_delivery_persists_alert_and_allows_delivery_after_resolution` y `test_compatible_support_can_be_delivered`. Cruce de los CSV pendiente de la prueba integral |

## Resultados esperados de los fixtures

Desde `backend/`, ejecutar `uv run --locked --offline pytest -q tests/test_imports.py tests/test_duplicates.py` con #23 y #35 incorporadas. La [matriz por fila](../../backend/fixtures/pereira/resultados-esperados.csv) de #22 es la referencia para ambos lotes.

| Lote | Primera importación | Reintento del lote |
| --- | --- | --- |
| `municipal.csv` | 6 `created` | 6 `unchanged` |
| `privada.csv` | 9 `created`, 1 `rejected` | 9 `unchanged`, 1 `rejected` |

La fila 4 privada (`FCD-2026-104`) carece de zona horaria en `occurred_at` y devuelve `invalid_request` en ambos intentos. Tras importar los dos lotes quedan 15 apoyos, 10 comerciantes, 15 registros de origen y 15 eventos de registro.

## Reconciliación del observatorio

Desde `backend/`, con una base SQLite temporal y los umbrales D6 en cinco:

```powershell
$demoDir = Join-Path ([IO.Path]::GetTempPath()) ("transparentes-pereira-" + [guid]::NewGuid())
New-Item -ItemType Directory -Path $demoDir | Out-Null
$env:TRANSPARENTES_DATABASE_PATH = Join-Path $demoDir "demo.sqlite3"
$env:TRANSPARENTES_IDENTITY_KEY = [guid]::NewGuid().ToString("N")
$env:TRANSPARENTES_SUPPRESSION_THRESHOLD = "5"
$env:TRANSPARENTES_SUPPRESSION_MIN_MERCHANTS = "5"
uv run --locked --offline alembic upgrade head
uv run --locked --offline python -m app.cli demo seed --city 66001
uv run --locked --offline python -m app.cli demo seed --city 66001
uv run --locked --offline python -m app.cli analytics refresh
uv run --locked --offline pytest -q tests/test_demo_deliveries.py -k observatory
```

La primera carga genera 13 entregas y 55 eventos en total. La CLI informa 12 filas como `delivered` y una como `corrected`: el monto de `MUN-PEI-0003` pasa de 150 000 a 180 000 COP. La segunda carga informa 13 entregas sin cambios y no agrega eventos.

La prueba repite el recorrido en su propia base temporal. Compara las tres celdas de Pereira (`66001`) para noviembre de 2026 con [celdas-esperadas.csv](../../backend/fixtures/pereira/celdas-esperadas.csv) y consulta el resumen público sin autenticación.

| Tipo de apoyo | Entregas | Comerciantes distintos | Monto interno (COP) | Resultado público |
| --- | ---: | ---: | ---: | --- |
| Bono | 6 | 6 | 980 000 | Publicado |
| Capacitación | 2 | 2 | 160 000 | Suprimido por número de entregas |
| Insumos | 5 | 3 | 300 000 | Suprimido por número de comerciantes |

## Cobertura y pendientes

- D1 activa la revisión para el mismo comerciante y tipo de apoyo dentro de una ventana configurable de 30 días, también entre municipios y dentro de una misma organización. Con alerta abierta, intentar la entrega devuelve `409 duplicate_review_required`. Tras resolverla con el comando institucional se permite la entrega.
- Los fixtures incluyen un par de posibles duplicados entre entidades y otro dentro de la alcaldía. `demo seed` entrega solo un miembro de cada par e incorpora el motivo de la resolución desde `entregas.csv`.
- D6 exige inicialmente cinco entregas y cinco comerciantes distintos por celda. D11 conserva el nivel geográfico y el periodo de cada indicador oficial.
