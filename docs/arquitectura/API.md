# Contrato HTTP del piloto

[OpenAPI 3.1 con ejemplos para importar](openapi.yaml) · [Arquitectura](README.md) · [Modelo de datos](../datos/MODELO.md)

El contrato cubre salud, registro ficticio, importación por filas, apoyos, historial, duplicidad, consulta y confirmación privadas y las vistas públicas. El reporte ciudadano es opcional para la demo. El servidor publica sus operaciones implementadas en `/openapi.json`.

## Permisos y errores

La aplicación resuelve la identidad y el rol a partir del token `Bearer`. Para la entidad, verifica la organización y su acceso al programa, al caso y a la transición. Para el comerciante, coteja su identidad con el titular del caso. El registro entrega la credencial del piloto una sola vez. Una identidad ya registrada se resuelve mediante un flujo autorizado de recuperación, pendiente para el piloto.

| HTTP | Cuándo |
| --- | --- |
| 401 | Falta la credencial, es inválida o pertenece a otro rol. |
| 403 | La entidad autenticada carece de permiso para la acción. |
| 404 | El recurso solicitado no existe o queda fuera del ámbito de la credencial. |
| 409 | La identidad ya existe, la clave de origen entra en conflicto, la transición es inválida o falta resolver una posible duplicidad. |
| 422 | El cuerpo, un parámetro o un filtro no cumple el esquema. |
| 503 | Falta una dependencia requerida para atender la operación. |

Los errores devuelven `error.code`. La API protege los identificadores de entrada, las huellas y las claves internas y omite esos datos de las vistas, los errores y los logs.

## Persistencia y procedencia para importación y apoyos

- Una identidad ficticia tiene país, tipo y número de demostración. Normaliza espacios y mayúsculas antes de calcular un HMAC versionado. Usa códigos de documento con prefijo `DEMO-`. La comparación cruza municipios y la misma identidad puede tener varios apoyos.
- La combinación de organización, sistema e ID externo identifica el registro de origen. Conserva organización, municipio, sistema, ID externo y fecha de ingestión. Una repetición sin cambios devuelve `unchanged`. La misma clave con otro contenido devuelve `origin_conflict`. Las correcciones autorizadas agregan su propio evento con motivo y referencia.
- La numeración de filas arranca en 1. Cada fila válida usa su propio `UnitOfWork` y puede confirmarse independientemente. Un rechazo devuelve `rejected`. Un fallo transitorio devuelve `retryable` para que se pueda repetir la fila.
- Persiste el alta y su primer evento juntos. Cada evento posterior conserva secuencia por apoyo, tipo, actor, procedencia, municipio, fecha de ocurrencia y fecha de registro. Guarda fechas en UTC y acepta fechas con zona horaria. Los montos son enteros COP. Revisión de duplicidad, decisión y evento de entrega comparten la misma unidad de trabajo.
- La confirmación del titular y el resultado de reactivación usan eventos separados. La corrección del monto se agrega al historial y referencia el evento de entrega vigente o su última corrección.

## Proyección pública

Construye agregados reconstruibles por ciudad, tipo y mes a partir de entregas vigentes y sus correcciones. Publica el corte, la procedencia y el indicador de simulación. La actualización mantiene la última proyección exitosa disponible y cambia el corte al publicar un conjunto completo. Los snapshots territoriales conservan nivel, código geográfico, proveedor, conjunto, indicador, periodo, unidad y fecha de consulta.

`GET /v1/public/territories` publica cada indicador oficial con el nivel geográfico y el periodo que publica su fuente (D11). Los niveles son `municipality`, `metropolitan_area`, `chamber_jurisdiction`, `department` y `country`; un área metropolitana o una jurisdicción de cámara nunca se presenta como municipio. `period_type` indica cómo leer `period`: `year` y `census_year` usan `YYYY`, `quarter` usa `YYYY-Qn`, `rolling_quarter` usa `YYYY-MM` (el último de sus tres meses) y `month` usa `YYYY-MM`. Un extracto de registro con corte mensual, como el RUES, se publica como `month`. Cada indicador incluye `geography_name`, `dataset_url`, `source_as_of` (corte del proveedor) y `fetched_at` (fecha de consulta). Los filtros `period` y `period_type` usan esos mismos formatos. El `Period` de los apoyos y del resumen público sigue siendo `YYYY-MM`.

Como propuesta para la revisión de #9, la demo ofrece celdas fijas de ciudad, tipo y mes y suprime las que tienen menos de cinco entregas. Los filtros seleccionan celdas publicadas y el endpoint omite totales marginales que permitirían reconstruir las suprimidas.

La prueba de contrato valida el documento y comprueba los métodos, identificadores, códigos y esquemas de seguridad de las operaciones que FastAPI va publicando. Los módulos de importación, duplicidad y proyección usan este archivo como propuesta de integración para revisión en el issue #2.

## Integración de apoyos y duplicidad

El backend local resuelve las credenciales institucionales mediante `TRANSPARENTES_INSTITUTION_CREDENTIALS`. Es una matriz JSON de objetos con `actor_id`, `organization_id` y `token`. Genera cada token fuera de Git. La organización de la credencial debe tener un programa en la base operativa.

El caso se abre en estado registrado y sus eventos institucionales usan la procedencia del alta. Para declarar la entrega, el caso debe estar aprobado. La composición de FastAPI recibe la política de revisión mediante `create_app(delivery_review=...)`. La política usa la conexión SQLite de la misma unidad de trabajo. Al autorizar, la transacción conserva la revisión y la entrega. Al pedir revisión, puede conservar la alerta y la API devuelve `duplicate_review_required`. Hasta conectar #7, la declaración de entrega devuelve `unavailable`.

## Credencial del comerciante

Configura `TRANSPARENTES_IDENTITY_KEY` con un secreto aleatorio de al menos 32 caracteres. `TRANSPARENTES_IDENTITY_KEY_VERSION` identifica la versión usada para las huellas. El registro y la futura importación comparten la normalización de `app.identity`. Mantén la clave y versión durante el piloto. Cambiarlas requiere migrar las identidades existentes.

Registra una identidad ficticia con `POST /v1/merchants`. La entidad usa el `merchant_id` opaco al abrir el apoyo. El titular usa el código asignado al caso junto con el token de su registro en `Authorization: Bearer`. El servidor guarda una huella del token y las consultas de caso excluyen actores, procedencia interna e identificadores de identidad. La confirmación registra un evento separado y conserva el mismo resultado si se reintenta.
