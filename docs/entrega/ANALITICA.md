# Proyección pública local

El refresco lee apoyos con estado `delivered` y su evento `delivered` vigente. Sigue la cadena de correcciones autorizadas para usar el monto efectivo, conserva el mes de la entrega original y deja fuera solicitudes y casos pendientes. DuckDB agrega únicamente municipio, mes, tipo y monto. Ningún identificador de comerciante, caso, fuente o evento se copia a la proyección.

El resultado se publica en `public_summary_cell` y `public_summary_metadata` dentro de SQLite en una transacción. Si la lectura, agregación o escritura falla, la transacción conserva el último resumen y su fecha de corte. El resumen indica `simulated: true` y la procedencia `Piloto local SQLite`.

## Estado del refresco

La implementación de refresco está disponible como `python -m app.analytics_cli refresh`. Su registro en `python -m app.cli analytics refresh` queda pendiente de la integración de la CLI en la PR #23, para evitar duplicar el archivo de comando que otro worker está preparando.

## Vistas públicas y privacidad

`GET /v1/public/summary` ofrece celdas fijas por municipio, periodo y tipo. Los filtros seleccionan celdas ya agregadas y solo se publican celdas con cinco o más entregas. No se calculan totales marginales. El umbral de cinco sigue siendo la propuesta de `docs/arquitectura/API.md`, pendiente de confirmación del equipo en la issue #9. Por eso el issue no debe marcarse como terminado todavía.

`GET /v1/public/territories` solo expone snapshots que cumplan las enumeraciones y el formato de periodo del OpenAPI actual. No hay datos territoriales compatibles aún. La PR #29 contiene indicadores por área metropolitana y jurisdicción de cámara, además de un periodo censal `2018`, que no caben en el contrato vigente. Esta implementación los omite. La decisión sobre cómo representarlos corresponde al responsable del contrato y no se resuelve aquí.

Los endpoints no consultan servicios remotos. Los snapshots compatibles se leen desde `backend/snapshots/territorios/indicadores.csv` cuando el archivo esté disponible en la base de trabajo.
