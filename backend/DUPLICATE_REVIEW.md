# Revisión de duplicidades en Pereira

La composición del piloto recibe una instancia de `DuplicateReview` en
`create_app(settings, delivery_review=review)`. Para construirla, pasa
un `DuplicatePolicy` con la ventana temporal y una función que determine
si dos apoyos se consideran la misma ayuda a partir de su tipo, programa
y organización. La configuración definitiva depende de D1 en la PR #22.

El motor busca apoyos de la misma identidad pseudónima y municipio. La
ventana compara las fechas de ocurrencia de los eventos de registro. Cada
par evaluado tiene una alerta persistente que conserva su resolución al
repetir la consulta. La respuesta institucional expone el identificador y
estado de la alerta y su código de motivo.

La entrega usa la misma comprobación dentro de la transacción de escritura.
Una alerta pendiente se confirma en SQLite y la entrega devuelve
`duplicate_review_required`. Un fallo al escribir la entrega revierte
también las escrituras de la revisión en esa transacción.

La resolución interna registra el motivo, el actor y la fecha. Quien invoque
`DuplicateReview.resolve` debe autorizar el acceso al apoyo y proporcionar
su conexión de escritura. La API de comprobación solo consulta y genera
alertas.
