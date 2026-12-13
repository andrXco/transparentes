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

`GET /v1/public/summary` aplica D6 a celdas fijas sin totales marginales. Cada celda debe alcanzar dos mínimos independientes, ambos con valor inicial 5. `TRANSPARENTES_SUPPRESSION_THRESHOLD` controla las entregas y `TRANSPARENTES_SUPPRESSION_MIN_MERCHANTS` los comerciantes distintos. Este último admite enteros desde 5. Al reiniciar la aplicación, los nuevos mínimos se aplican al consultar la proyección existente.

Con seis entregas a cinco comerciantes, la celda se publica con los valores iniciales. Si el mínimo de comerciantes sube a seis, se oculta aunque siga cumpliendo el mínimo de entregas. Ningún filtro reagrupa las celdas ocultas.

`GET /v1/public/territories` usa snapshots locales de Croma y Socrata mediante los puertos territoriales. D11 conserva el proveedor, la fuente, `simulated: false` y el nivel y periodo originales. En Pereira, el desempleo corresponde al área metropolitana, los indicadores censales al municipio y las matrículas a la jurisdicción de la cámara.
