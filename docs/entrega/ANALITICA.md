# Proyección pública local

El refresco lee apoyos con estado `delivered` y su evento `delivered` vigente. Sigue la cadena de correcciones autorizadas para usar el monto efectivo, conserva el mes de la entrega original y deja fuera solicitudes y casos pendientes. DuckDB agrega únicamente municipio, mes, tipo y monto. Ningún identificador de comerciante, caso, fuente o evento se copia a la proyección.

El resultado se publica en `public_summary_cell` y `public_summary_metadata` dentro de SQLite en una transacción. Si la lectura, agregación o escritura falla, la transacción conserva el último resumen y su fecha de corte. El resumen indica `simulated: true` y la procedencia `Piloto local SQLite`.

## Reproducción desde backend

Con una base nueva migrada y la clave de identidad de prueba configurada, ejecuta:

```sh
uv run --locked --offline python -m app.cli demo seed --city 66001
uv run --locked --offline python -m app.cli analytics refresh
uv run --locked --offline pytest tests/test_analytics.py
```

Los siete apoyos de cinco comerciantes están pendientes tras la carga. El resumen inicial tiene corte y cero celdas. La prueba agrega una entrega ficticia de 100 COP corregida a 125 COP. La proyección interna conserva una entrega por 125 COP y el resumen público la suprime.

## Tablas y privacidad

La clave de cada fila de `public_summary_cell` combina municipio, mes y tipo. Sus medidas son el número de entregas y el monto en COP. La fila única de `public_summary_metadata` conserva corte UTC, procedencia y simulación. Son datos reconstruibles. La propuesta de actualización de MODELO.md queda sujeta a aprobación.

`GET /v1/public/summary` filtra celdas fijas sin totales marginales. D6 propone un mínimo de cinco entregas, configurable con `TRANSPARENTES_SUPPRESSION_THRESHOLD`. Las combinaciones de filtros no permiten reagrupar filas ocultas.

`GET /v1/public/territories` usa exclusivamente snapshots locales de Croma y Socrata mediante los puertos territoriales. Mantiene proveedor, fuente y `simulated: false`. D11 sigue pendiente. El contrato vigente admite meses y niveles municipal, departamental o nacional. Las observaciones censales anuales, metropolitanas y de jurisdicción de cámara se conservan en los proveedores y se omiten de la respuesta. Por eso Pereira devuelve `{"indicators":[]}` con los snapshots actuales.
