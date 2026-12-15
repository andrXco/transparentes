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
| 409 | La identidad ya existe, la clave de origen entra en conflicto, la transición es inválida, falta resolver una posible duplicidad o el titular alcanzó el límite de solicitudes abiertas (`open_request_limit`). |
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

`GET /v1/public/summary` aplica la regla aprobada D6. Con la configuración inicial, cada celda fija de municipio, tipo de apoyo y mes requiere al menos cinco entregas y cinco comerciantes distintos. Los filtros solo seleccionan celdas visibles. La respuesta omite el conteo de comerciantes y los totales marginales que permitirían reconstruir celdas suprimidas.

La prueba de contrato valida el documento y comprueba los métodos, identificadores, códigos y esquemas de seguridad de las operaciones que FastAPI va publicando. Los módulos de importación, duplicidad y proyección usan este archivo como propuesta de integración para revisión en el issue #2.

## Integración de apoyos y duplicidad

El backend local resuelve las credenciales institucionales mediante `TRANSPARENTES_INSTITUTION_CREDENTIALS`. Es una matriz JSON de objetos con `actor_id`, `organization_id` y `token`. Genera cada token fuera de Git. La organización de la credencial debe tener un programa en la base operativa.

El caso se abre en estado registrado y sus eventos institucionales usan la procedencia del alta. Para declarar la entrega, el caso debe estar aprobado. FastAPI activa la política D1 por defecto y permite inyectar otra mediante `create_app(delivery_review=...)`. La revisión y la entrega usan la misma unidad de trabajo de SQLite. Una alerta pendiente se conserva y la API devuelve `duplicate_review_required`. La entidad titular puede resolverla con `POST /v1/supports/{id}/duplicate-alerts/{alert_id}/resolution` (cuerpo `{reason}`) o con el [comando institucional](../../backend/DUPLICATE_REVIEW.md). Ambos reutilizan `DuplicateReview.resolve` y registran el motivo, quién resolvió y cuándo. Una alerta ajena o inexistente devuelve `404` y una ya resuelta, `409 invalid_transition`. La respuesta es el estado de duplicidad actualizado. La alerta no decide elegibilidad ni fraude (D1).

## Credencial del comerciante

Configura `TRANSPARENTES_IDENTITY_KEY` con un secreto aleatorio de al menos 32 caracteres. `TRANSPARENTES_IDENTITY_KEY_VERSION` identifica la versión usada para las huellas. El registro y la futura importación comparten la normalización de `app.identity`. Mantén la clave y versión durante el piloto. Cambiarlas requiere migrar las identidades existentes.

Registra una identidad ficticia con `POST /v1/merchants`. La entidad usa el `merchant_id` opaco al abrir el apoyo. El titular usa el código asignado al caso junto con el token de su registro en `Authorization: Bearer`. El servidor guarda una huella del token y las consultas de caso excluyen actores, procedencia interna e identificadores de identidad. La confirmación registra un evento separado y conserva el mismo resultado si se reintenta.

### Caracterización mínima y solicitud ciudadana (#67)

`POST /v1/merchants` acepta dos campos opcionales de lista cerrada: `municipality` (`66001`, `76001` o `17001`) y `economic_activity` (`street_vending`, `personal_services` o `artisan_production`, las opciones de la pantalla 02). Se guardan en `merchant_profile`, separados de la identidad. El esquema rechaza cualquier otro campo, de modo que no entran datos sensibles (salud, etnia, género). Un campo de enfoque diferencial requiere una decisión de @andrXco.

`POST /v1/me/supports`, con la credencial del titular, crea un apoyo en estado `registered` con `municipality` y `support_type` (`bono`, `insumos` o `capacitacion`). Devuelve el caso como `OwnSupport`, con su `case_id`. El cliente no envía programa ni entidad: el servidor toma el programa receptor de `TRANSPARENTES_CITIZEN_PROGRAMS` (JSON `{"66001": "<program_id>", ...}`) y exige que una credencial institucional de la entidad dueña de ese programa cubra el municipio en `municipalities`. Si falta la configuración o la cobertura, responde `503 unavailable`.

La solicitud reutiliza el flujo ordinario: un `source_record` con `system = "canal-ciudadano"` y `external_id = case_id`, y un evento `registered` del canal `merchant` en la cadena de hashes, sin cambios en `canonical_event_v1`. La entidad receptora la ve en `GET /v1/supports`, la revisa con `duplicate-check` y la avanza con los eventos de siempre. Cada titular puede tener como máximo tres solicitudes ciudadanas abiertas (`registered` o `under_review`); la cuarta responde `409 open_request_limit`.

### Alta asistida de comerciantes importados

Tras verificar presencialmente al titular, la entidad que posee el apoyo llama a
`POST /v1/supports/{case_id}/merchant-claim` con su credencial institucional. La
operación registra el actor, la entidad, el caso y la fecha. Entrega un código
de un solo uso al operador para el titular y reemplaza cualquier código vigente
del caso. El servidor guarda únicamente su digest y aplica un vencimiento de
24 horas por defecto.

El titular envía el caso, el documento y el código a `POST /v1/merchants/claim`.
El servidor compara el HMAC versionado del documento y emite la credencial una
sola vez en la misma transacción que invalida el código. Conserva el identificador
del comerciante y sus apoyos. Un código ausente, ajeno, vencido o inválido devuelve
`404 not_found`; el límite de intentos por caso y origen devuelve `429 rate_limited`.
La consulta con documento usa `POST /v1/me/supports/{case_id}/lookup`, con el
documento en el cuerpo y la credencial en `Authorization: Bearer`. La confirmación
usa el endpoint existente.

Se pueden configurar `TRANSPARENTES_CLAIM_CODE_TTL_SECONDS`,
`TRANSPARENTES_CLAIM_ATTEMPT_LIMIT` y `TRANSPARENTES_CLAIM_ATTEMPT_WINDOW_SECONDS`.
El límite por defecto es de cinco fallos por ventana de 15 minutos.

## Reporte ciudadano

`POST /v1/reports` requiere `category`, `description` y el código
DIVIPOLA `municipality` (`66001`, `76001` o `17001`). Puede incluir
el texto `case_reference` de hasta 64
caracteres. La referencia orienta la revisión institucional. La respuesta
`201` contiene solo el `receipt_id` del acuse.

La recepción admite hasta 30 reportes por minuto para toda la instancia
que comparte la base de datos. Al alcanzar el límite devuelve
`429 rate_limited`. El límite usa la hora de recepción de los reportes
y el backend no guarda la IP ni campos de identificación del remitente.

`GET /v1/reports` requiere una credencial institucional. Devuelve una
lista de reportes con su acuse, categoría, descripción, municipio,
referencia del caso y estado `received`. La lista incluye únicamente
municipios asignados a esa credencial. Sin cobertura configurada devuelve
`200` con una lista vacía. Los reportes sin municipio quedan fuera de la
consulta institucional.

## Frontend en el mismo origen

FastAPI sirve el bundle de React compilado en `frontend/dist` (en la imagen, `TRANSPARENTES_FRONTEND_DIST_PATH=/app/frontend-dist`). Las rutas que no son archivos del bundle devuelven `index.html`, salvo las de la API (`/v1`, `/health`, `/openapi.json`, `/docs` y `/redoc`), que responden `404 not_found` con el formato de error del contrato. Esa ruta de respaldo no forma parte del contrato OpenAPI. Sin bundle compilado, el servicio funciona solo como API.

Todas las respuestas incluyen `Content-Security-Policy` estricta (`default-src 'self'`, scripts y estilos solo del mismo origen, sin `unsafe-inline` ni `unsafe-eval`, `connect-src 'self'` y `frame-ancestors 'none'`), además de `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer` y `X-Frame-Options: DENY`. `/docs` y `/redoc` no reciben la CSP, porque Swagger UI y ReDoc cargan sus recursos desde un CDN. Las fuentes del frontend se empaquetan en el bundle.

El cliente de `frontend/src/api/` usa tipos generados desde `openapi.yaml` (`pnpm gen:api`); la CI falla si quedan desactualizados. Guarda la credencial institucional y la del titular en `sessionStorage` y las borra al cerrar sesión. No contiene reglas de negocio.

## Lectura institucional de apoyos

`GET /v1/supports` requiere una credencial institucional y lista los apoyos de
su organización. Admite los filtros combinables `municipality`, `status`,
`has_open_alert` y `assigned_to`. Usa `limit` (25 por defecto, máximo 100) y `offset` (0 por
defecto). La respuesta contiene `items` y `next_offset`, que es `null` en la
última página. El orden es por fecha de registro descendente y por ID en caso de
empate. `GET /v1/supports?limit=1` permite validar la credencial (401 si es inválida).

`GET /v1/supports/{id}` devuelve el mismo resumen, los eventos en orden de
registro y las alertas direccionales del apoyo. Una alerta pendiente suma a
`open_alerts`. La contraparte se describe por municipio y programa. Las fechas
`registered_at` y `updated_at` corresponden al primer y último evento registrados.
Para IDs inexistentes o de otra organización, la respuesta es 404.

## Asignación a funcionarios

`GET /v1/institution/officials` lista los funcionarios con credencial de la misma organización (`actor_id` y `display_name`, una etiqueta de rol opcional sin datos personales), ordenados por `actor_id`. Nunca expone tokens ni funcionarios de otra entidad.

`POST /v1/supports/{id}/assignment` con `{assigned_to}` asigna un apoyo propio a uno de esos funcionarios; `assigned_to: null` quita la asignación vigente. Solo la entidad dueña puede hacerlo: un apoyo ajeno o inexistente responde `404 not_found`, un funcionario de otra entidad o desconocido responde `422 invalid_request` y repetir la asignación vigente responde `409 invalid_transition`. La respuesta (`201`) incluye `support_id`, `assigned_to`, `assigned_by` y `assigned_at`.

Cada cambio se guarda como una fila nueva de `support_assignment`, que no admite actualizaciones ni borrados, de modo que el historial de quién asignó a quién y cuándo es auditable. La asignación vigente es la última fila y aparece como `assigned_to` (o `null`) en `GET /v1/supports` y `GET /v1/supports/{id}`. `canonical_event_v1` y la cadena de hashes no cambian.

## Evidencia de entregas

`POST /v1/supports/{id}/events/{event_id}/evidence` recibe un archivo multipart (`file`) de la entidad dueña del apoyo, solo en eventos `delivered` o `corrected`; en otro tipo de evento responde `409 invalid_transition`. El tipo se decide por la firma del archivo (`%PDF-`, JPEG o PNG) y nunca por el `Content-Type` o el nombre: un archivo con otra firma, o vacío, responde `422 invalid_request`. El máximo es 5 MB (5 242 880 bytes); por encima responde `413 invalid_request`. La respuesta incluye `evidence_id`, `sha256`, `media_type`, `size_bytes` y `uploaded_at`. Subir otra vez el mismo archivo al mismo evento devuelve el registro existente.

El archivo se guarda en `TRANSPARENTES_EVIDENCE_PATH` (en la imagen, `/var/lib/transparentes/evidence`, dentro del volumen persistente) con su `sha256` como nombre, de forma atómica y fuera de SQLite. La tabla `delivery_evidence` lo enlaza con el evento. `canonical_event_v1` y la cadena de hashes no cambian: la evidencia respalda una entrega, pero no forma parte de su historial firmado.

`GET /v1/supports/{id}/events/{event_id}/evidence/{evidence_id}` entrega el archivo solo a la entidad dueña, con `Content-Disposition: attachment`, `X-Content-Type-Options: nosniff` y `Cache-Control: no-store`. Antes de servirlo recalcula el SHA-256; si el archivo falta o no coincide, responde `503 unavailable` y no lo entrega. Otra entidad recibe `404 not_found`, igual que con cualquier apoyo ajeno.

El titular ve en `GET /v1/me/supports/{case_id}` (y en `lookup`) `evidence_count` y `evidence_sha256`, nunca los archivos ni sus identificadores.
