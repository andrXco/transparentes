# Integración del incremento territorial

El API geográfico sigue privado mediante Google IAM. El BFF obtiene un token de identidad con audiencia igual al origen Cloud Run configurado. No enviar credenciales al navegador. El backend operacional y la UI conservan sus rutas.

## Descubrimiento y consultas

| GET | Contrato nuevo |
| --- | --- |
| `/api/v1/disaster/layers?municipality=66001` | `layers` enumera rol, producto, snapshot, fecha, fuente y cantidad realmente disponibles. |
| `/api/v1/map/damage?municipality=66001&role=damage&snapshot_id=ID&offset=0&limit=500` | FeatureCollection con `snapshot_id`, `total_matching`, `next_offset`. Roles `damage`, `transportation`, `road_barrier`, `area_of_interest`, `assessment_extent`. |
| `/api/v1/zones/ID/impact?municipality=66001&layer=census_block&snapshot_id=ID_ZONA` | `observations` por snapshot de desastre y versión de método. `releases` conserva conteos matched/unmatched/ambiguous de la capa completa. No son conteos de la zona solicitada. |
| `/api/v1/municipalities/66001/sources` | Fuentes municipales y snapshots disponibles, periodo mínimo/máximo, `base_map_available`. También admite Cali 76001 y Manizales 17001, sin mapa base. |
| `/api/v1/municipalities/66001/impact?source=RUD_CONSOLIDATED&snapshot_id=ID` | Filas estadísticas publicadas, fechas, fuente, unidad, evidencia y paginación. Fuentes permitidas `DANE_IPM`, `RUD_ARCHIVE`, `RUD_CONSOLIDATED`, `DANE_CENU`. |

`/territories` y `/layers` conservan el catálogo geográfico legado para no cambiar sus esquemas. El descubrimiento de nuevas capacidades usa los endpoints separados de esta tabla. No interpretar los `pending_layers` legados como inventario de Copernicus. El mapa base continúa limitado a Pereira.

Para daño, conservar snapshot y filtros al pasar `next_offset`. `bbox=west,south,east,north` filtra por intersección real antes de paginar, también líneas y polígonos. Límite predeterminado 500, máximo 1000. El ID GeoJSON combina producto e identificador original, disponibles también en properties. `damage_category` puede ser null. AOI es área de interés, no cobertura efectiva. Hay un máximo explícito de 10.000 geometrías por snapshot en memoria.

En impacto, `snapshot_id` selecciona la versión territorial. Nunca sumar `observations` entre releases de desastre ni métodos. `status` distingue `observed`, `no_observations`, `crosswalk_unavailable`. Zona inexistente devuelve 404, identificador duplicado 409. Todos conservan `assessment_coverage: unknown`. La vista puede faltar mientras su propietario no la haya persistido, en cuyo caso la consulta devuelve error y no cero. La población histórica se obtiene por separado en `/zones/ID/metrics`, sólo para manzanas. No inferir víctimas ni tasas de daño sin denominador.

En estadísticas, elegir source y snapshot explícitos mediante `/sources`. RUD histórico y consolidado son series acumuladas distintas. No sumar días ni versiones. CENU 2024 es contexto económico histórico, no conteo de informales ni recuperación. No bajar a manzana las métricas municipales. El API excluye estadísticas metropolitanas y departamentales de esta consulta.

Los endpoints usan los caches existentes, GZIP y `private,max-age=300`. Un timeout SQL devuelve 503 con `Retry-After: 5`. El BFF puede reintentar GET hasta dos veces con espera y jitter. No reintentar indefinidamente ni mostrar cero durante errores. `/health/live` no consulta ClickHouse y no cambió. No hay cambios de CORS, IAM ni despliegue.

## Validación pendiente en entorno privado

La evidencia del equipo de 11 pruebas en producción se conserva en `docs/production-verification.json`; no se presenta como una prueba de esta revisión. Antes de tráfico, el propietario debe ejecutar el dry-run de `scripts/analytics/persist_crosswalk.py` con su identidad autorizada. No usar el credential administrador del repositorio. `--apply` queda a cargo del propietario. Esperados 386 relaciones, 350 matched, 36 unmatched, cero ambiguas. Vista esperada por barrio 163 edificios/70 destruidos/10 barreras y por manzana 176/73/1. Los valores 114 manzanas observadas y 46 con destrucción son referencias externas de validación, no respuestas fabricadas.

Los permisos de lectura y su reversión se documentan en `sql/analysis/map_reader_permissions.sql`.

## Comandos de revisión privada

No ejecutar despliegue hasta aprobar pruebas. Variables PROJECT, REGION, MAP_SA, PREVIOUS_REVISION y CANDIDATE_URL provienen del entorno autorizado. Conservar la cuenta lectora y secretos actuales del servicio. La configuración del contenedor y la audiencia no cambian. No añadir `--allow-unauthenticated`.

```sh
.venv/bin/python -m pytest -q
.local/map-venv/bin/python -m unittest discover -s tests -p 'test_map*.py'
# Owner, con credenciales reader suficientes para el dry-run, no con el archivo administrador:
.venv/bin/python scripts/analytics/persist_crosswalk.py
# Persistencia y grants sólo después de revisar el dry-run y obtener autorización de escritura.
gcloud run deploy transparentes-api --project="$PROJECT" --region="$REGION" --source=services/map_api --no-allow-unauthenticated --no-traffic --tag=territorial-candidate
# Proxy local autenticado de la revisión etiquetada:
gcloud run services proxy transparentes-api --project="$PROJECT" --region="$REGION" --tag=territorial-candidate --port=8080
```

Desde otro terminal probar catálogo nuevo, GeoJSON paginado, una zona conocida, una zona inexistente, snapshots separados y las 11 comprobaciones de `scripts/verify_production.py`, revisando primero su origen objetivo. No afirmar éxito de producción por tests con mocks. Para volver a la revisión anterior, `gcloud run services update-traffic transparentes-api --project="$PROJECT" --region="$REGION" --to-revisions="$PREVIOUS_REVISION=100"`. No se ejecutaron estos comandos durante la implementación.

La comprobación de las 11 rutas exige HTTPS y cuenta invocadora. Ejecutar contra la URL etiquetada, guardando un informe distinto del histórico.

```sh
.venv/bin/python scripts/verify_production.py --url "$CANDIDATE_URL" --report .local/territorial-candidate-verification.json
```

El lector necesita permiso SELECT para los cuatro objetos indicados en la plantilla SQL, además del permiso territorial previo. El código no concede permisos, no crea la vista y no escribe datos.

## IPM municipal y Telegram

Solicita `GET /api/v1/municipalities/66001/sources` y después `GET /api/v1/municipalities/66001/impact?source=DANE_IPM&snapshot_id=ID`. Conservar el identificador de versión del sobre y los campos `domain`, `group_key`, `period`, `unit`, `source`, `source_url`, `source_as_of` y `evidence_type` de cada fila. No sumar porcentajes. El periodo del indicador y la fecha del extracto cumplen funciones diferentes. Si hay más de una versión, seleccionar explícitamente una. Un municipio sin esa fuente devuelve 404. Un valor ausente no representa un cero.

El extracto local de Pereira tiene 48 filas de 2018 con `group_key=all`, 16 indicadores para cada dominio. El IPM municipal es 15,1 %, el urbano 13,1 % y el rural 24,6 %. La privación municipal por trabajo informal es 75,4 %. Es un indicador de privación censal. No asignar ese porcentaje a una persona, empresa o manzana. Los datos se identifican como históricos en el [anexo municipal de DANE](https://www.dane.gov.co/files/investigaciones/condiciones_vida/pobreza/2018/informacion-censal/anexo-censal-pobreza-municipal-2018.xlsx). Estos valores permiten contrastar la integración y no deben usarse como valores por defecto.

## Contrato pendiente del portal operacional

Esta sección describe un contrato propuesto. El backend actual de casos utiliza sujetos `SIM-*`, una zona H3, sector, pérdida, monto, evidencia y componentes de prioridad del piloto. Su autenticación de operador y el espacio del Worker no acreditan la identidad del titular en Telegram. No existe una ruta operacional verificada para enviar estos formularios. La simulación no invoca `POST /api/v1/cases`. No crear un registro paralelo de beneficiarios.

| Operación requerida | Datos y verificaciones en el backend operacional |
| --- | --- |
| Sesión HTTPS | Enlace de un uso con nonce, expiración, propósito y proceso asociado. El portal autentica al titular u operador, comprueba rol y alcance en cada lectura y escritura, permite revocar y audita acciones. Telegram solo recibe la referencia opaca y el estado autorizado. |
| Consentimiento | Registrar finalidad, versión, fecha, actor, modo propio o asistido y retirada. Permitir corrección. Definir retención y borrado antes de recoger datos reales. Mantener un canal presencial para personas sin internet. |
| Identidad | Resolver persona, hogar o unidad económica mediante los identificadores internos existentes. Separar identidad y contacto de respuestas y analítica. Una coincidencia dudosa pasa a revisión humana. Nunca fusionar registros automáticamente. |
| Borrador | Persistir `draft_id`, titular, `schema_version`, respuestas tipadas, campos omitidos, versión de edición, tiempos y estado. Autorizar la reanudación por titular o delegado. La zona aproximada puede quedar sin resolver. |
| Evidencias | Subida directa al portal protegido, con autorización por objeto, límites de tamaño, verificación de tipo y permisos de lectura auditados. Guardar referencia, procedencia, fecha, estado y revisor. Documentos y fotografías no pasan por Telegram ni ClickHouse. Sin reconocimiento facial. |
| Confirmación del caso | Presentar un resumen corregible. La transacción valida consentimiento, titular, versión e idempotencia, crea o reutiliza el caso y registra el evento y la notificación pendiente. Un reintento con la misma clave y carga debe devolver la misma referencia. |
| Evaluación | Conservar `assessment_id`, `case_id`, versión de formulario y cálculo, entradas, fuentes, periodos, versiones territoriales, razones, campos faltantes, fecha, revisor y decisión revisable. Separar necesidad, evidencia, contexto, recomendación, monto aprobado y entrega conciliada. |
| Seguimiento | Acceso del titular o de personal habilitado. Registrar estado, correcciones, reclamaciones, notificaciones y entrega conciliada con referencia del proveedor. Publicar solo agregados desidentificados revisados. |

### Datos personales y validación

El contrato de campos se encuentra en [portal_contract.py](../services/telegram_bot/portal_contract.py). No forma parte del contenedor del bot. El portal debe usar HTTPS y validar también en el servidor. Para cada número usar dos entradas independientes `type="text"` con `inputmode="numeric"` y `pattern` de dígitos ASCII. Conservar ceros iniciales, validar pegado y rechazar espacios, signos, exponentes y separadores. Mostrar solo los últimos dígitos en el resumen. Los campos opcionales ausentes se representan con null. El formato por sí solo no demuestra identidad.

| Campo | Captura y confirmación propuestas |
| --- | --- |
| Teléfono colombiano | Diez dígitos nacionales sin prefijo, confirmación independiente y verificación del canal si procede. No condicionar atención a tener teléfono. |
| CC o TI | Selección del tipo y número de solo dígitos, con segunda captura idéntica. El límite técnico provisional de 20 dígitos no sustituye la validación documental. Aplicar el flujo autorizado para menores y representantes antes de admitir TI reales. |
| NIT | Número base separado del dígito de verificación. Validar registro, representación y autorización. No pedir NIT a una persona que busca ayuda para su hogar. |
| Cuenta o llave Bre-B | Abrir el flujo de un proveedor autorizado dentro del portal. Validar formato según el tipo de llave, titularidad, consentimiento y confirmación enmascarada. Las llaves pueden ser alfanuméricas. Guardar únicamente la referencia del proveedor en el caso. No pedir claves de acceso ni códigos bancarios por chat. |

Para negocios con soportes, la verificación de NIT y titularidad puede ahorrar pasos de revisión. Si existe autorización específica para consultar movimientos históricos, limitar la consulta a la finalidad aprobada, registrar fuente y periodo y revisar discrepancias con una persona. Una cuenta compartida o falta de historial no prueba desvío. Hogares y personas individuales pueden usar testimonio, verificación asistida o visita. Falta de documentos, formalidad, conectividad o medio de pago no excluye a nadie. Ofrecer alternativas como entrega en especie o atención presencial según el programa.

El modo actual solo conserva ejercicios locales. No activar recepción real hasta validar persistencia durable compartida, control por titular, roles, revocación, consentimiento, seguridad de evidencias, retención y seguimiento. Los comandos de actualización del bot se mantienen en [su README](../services/telegram_bot/README.md).
