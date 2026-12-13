# Revisión de duplicidades en Pereira

El piloto activa D1 por defecto. Busca apoyos de una misma identidad seudónima
y un mismo tipo, dentro de una organización y entre organizaciones y municipios.
`TRANSPARENTES_DUPLICATE_WINDOW_DAYS` fija la ventana inclusiva en días
(30 por defecto) entre las fechas de ocurrencia de los eventos de registro.
La alerta solicita revisión. La decisión de elegibilidad o fraude queda fuera
del motor. Las pruebas pueden inyectar otra política por el puerto
`create_app(settings, delivery_review=review)`.

Cada coincidencia tiene una alerta persistente que conserva su resolución al
repetir la consulta. La respuesta institucional expone el identificador y
estado de la alerta y su código de motivo.

La entrega usa la misma comprobación dentro de la transacción de escritura.
Una alerta pendiente se confirma en SQLite y la entrega devuelve
`duplicate_review_required`. Un fallo al escribir la entrega revierte
también las escrituras de la revisión en esa transacción.

Para resolver una alerta pendiente, usa el ID del apoyo y el ID devuelto
por `duplicate-check`. Desde `backend/`, con la misma configuración y base
de datos que usa la API, ejecuta:

```sh
uv run --locked --offline python -m app.cli duplicates resolve --support-id UUID_APOYO --alert-id UUID_ALERTA --reason "Revisión institucional completada"
```

En Compose, ejecuta `docker compose exec api python -m app.cli duplicates resolve`
con los mismos argumentos. El comando solicita el token institucional sin
mostrarlo. Solo la organización dueña del apoyo puede resolver su alerta.
El procedimiento guarda el motivo, el actor autenticado y la fecha, y conserva
la resolución original ante un reintento. Usa un motivo sin datos personales.
