# Proyección pública local

El refresco lee apoyos con estado `delivered`. Sigue la cadena de correcciones para usar el monto efectivo, conserva el mes de la entrega original y deja fuera solicitudes y casos pendientes. Un reporte de recuperación posterior (`recovery_reported`) conserva el estado `delivered` y la entrega sigue contando una sola vez por su monto corregido.

En la misma consulta SQLite cuenta comerciantes distintos por municipio, mes de entrega y tipo. DuckDB recibe esas tres dimensiones, el monto efectivo y el conteo de comerciantes de la celda. El conteo se repite por entrega y se toma una sola vez por grupo. Ningún identificador de comerciante, caso, fuente o evento pasa a DuckDB.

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

La migración `0004` crea dos tablas reconstruibles. La clave de `public_summary_cell` combina `municipality`, `period` y `support_type`. Sus medidas son `count` (entregas), `amount_cop` (monto en COP) y `merchant_count` (comerciantes distintos). Esta última se conserva para aplicar la supresión al leer y nunca se publica. La fila única de `public_summary_metadata` conserva `singleton = 1`, corte UTC (`cutoff_at`), procedencia (`source`) y simulación (`simulated`).

`GET /v1/public/summary` aplica D6 a celdas fijas sin totales marginales. Cada celda requiere al menos `TRANSPARENTES_SUPPRESSION_THRESHOLD` entregas (5 por defecto) y al menos 5 comerciantes distintos. Con un umbral de 6, cinco entregas a cinco comerciantes quedan ocultas, al igual que seis entregas a cuatro comerciantes. Seis entregas a cinco comerciantes sí se publican. Ningún filtro reagrupa las celdas ocultas.

`GET /v1/public/territories` usa exclusivamente snapshots locales de Croma y Socrata mediante los puertos territoriales. Mantiene proveedor, fuente y `simulated: false`. D11 sigue pendiente. El contrato vigente admite meses y niveles municipal, departamental o nacional. Las observaciones censales anuales, metropolitanas y de jurisdicción de cámara se conservan en los proveedores y se omiten de la respuesta. Por eso Pereira devuelve `{"indicators":[]}` con los snapshots actuales.
