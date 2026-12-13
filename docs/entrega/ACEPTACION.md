# Guion de aceptación local de Pereira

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
| Fila inválida aislada de importación | `POST /v1/imports` con una fecha sin zona horaria en una fila del lote | `rejected / invalid_request`; las filas válidas del lote se procesan | Esperado según `backend/fixtures/pereira/resultados-esperados.csv` de la PR #22. Pendiente del importador #6 |
| Revisión previa a entrega | Intentar `delivered` antes de `approved`, luego solicitar entrega sin política de revisión | `409 invalid_transition` antes de aprobación y `503 unavailable` si falta la revisión de entrega; sin evento parcial | `test_transitions_preserve_provenance_and_correct_by_appending`, `test_unit_of_work_rolls_back_and_missing_review_blocks_delivery` |
| Historial y corrección | Registrar `review_started`, `approved`, `delivered`, corregir el monto y reportar recuperación | Cada cambio se agrega como evento; el evento corregido sigue en el historial con su referencia | `test_transitions_preserve_provenance_and_correct_by_appending` |
| Caso propio y ajeno | Consultar el caso `DEMO-PEREIRA-01` con su credencial y con la credencial de `DEMO-PEREIRA-02` | El dueño ve su historial; la otra identidad recibe `404` | `test_private_case_is_owner_scoped_and_confirmation_is_idempotent` |
| Confirmación repetida | Repetir `POST /v1/me/supports/{case_id}/confirmation` para la misma entrega | Misma respuesta y un solo evento `merchant_confirmed` | `test_private_case_is_owner_scoped_and_confirmation_is_idempotent` |
| Reconciliación pública y privacidad | Proyectar los CSV ficticios de Pereira y consultar resumen/territorios | 7 apoyos, 5 comerciantes, 7 fuentes y 7 eventos después de ambos lotes; sin datos identificables en la respuesta pública | Conteos descritos en la PR #22. Pendiente de importador #6 y proyección #9 |
| Duplicidad plausible | Contrastar las dos filas `DEMO-PEREIRA-01` de las fuentes municipal y privada | `review_required`; dos apoyos de `DEMO-PEREIRA-02` (`bono` y `capacitacion`) resultan `clear` | Casos esperados de la PR #22. Pendiente del servicio de duplicidad #7 |

## Resultados esperados de los fixtures

Los fixtures ficticios están en la rama de la PR [#22](https://github.com/andrXco/transparentes/pull/22), aún abierta al preparar este guion. `municipal.csv` debe producir cuatro `created` y al repetirse cuatro `unchanged`. `privada.csv` debe producir tres `created` y una fila `rejected / invalid_request`; al repetirse, tres `unchanged` y una `rejected`. Los conteos finales esperados son 7 apoyos, 5 comerciantes, 7 registros de origen y 7 eventos. Este guion usa esos resultados como expectativa de integración, sin copiar ni modificar archivos de la PR.

## Bloqueos reales

- La importación por lote aún no está implementada (#6), por lo que los CSV no se pueden ejecutar de punta a punta desde este checkout.
- El criterio de duplicidad permanece por acordar en #7 y su endpoint aún no está implementado.
- Los endpoints de resumen público y territorios del contrato aún no están implementados (#9). La prueba de reconciliación queda pendiente.
- La prueba de punta a punta del proceso de importación se reserva para el Sprint 2. Este guion cubre la API local ya disponible.
