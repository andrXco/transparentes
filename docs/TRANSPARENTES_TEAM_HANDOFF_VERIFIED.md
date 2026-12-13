# Transparentes | Guía de integración territorial
**Handoff técnico y de producto · 12 de diciembre de 2026 · Pereira (piloto)**

## 1. Objetivo y alcance
Transparentes conecta evidencia territorial previa al sismo, afectaciones observadas, registro institucional y seguimiento operativo de ayudas. El propósito no es crear otra aplicación ni reemplazar el trabajo de los equipos de registro, casos, verificación, pagos o contabilidad. Es integrar la capa de datos geoespaciales al producto existente y permitir decisiones explicables.

La pregunta central es: ¿qué territorios requieren atención, qué necesidades han sido verificadas, qué ayuda se asignó y cómo evoluciona la recuperación? Una observación satelital no constituye una solicitud, una persona damnificada verificada ni una autorización de pago.

## 2. Arquitectura y estado real
- ClickHouse Cloud: almacén analítico `territorial_recovery`, hospedado en GCP. Los datos fuente ya están cargados. El frontend no debe conectarse directamente a ClickHouse.
- Cloud Run: servicio privado `transparentes-api`, proyecto `archivo-nacion`, región `us-east1`, revisión desplegada `transparentes-api-00001-vj8`. URL `https://transparentes-api-839598043152.us-east1.run.app`. Despliegue exitoso y 11/11 pruebas de aceptación superadas el 12 dic 2026 a las 23:27 hora de Colombia (13 dic, 04:27 UTC), según salida de terminal y logs compartidos por el propietario. 
- `services/map_api/`: API geográfica canónica según el árbol reorganizado. La implementación de referencia previa tiene caché acotada, STRtree, GZIP y paginación. Se verificaron autenticación IAM, conectividad SQL, catálogo, paginación de muestra, métricas de una manzana y respuestas de error. Consultar OpenAPI para los campos y parámetros no cubiertos por las pruebas.
- `app/`, `web/`, `hosting/`: componentes existentes. Inspeccionar contratos y modelo de datos real antes de integrar. No asumir que todas las funciones de registro, validación o pagos estén implementadas. Mantener su base transaccional y sus reglas de autorización.
- Cloud Storage: archivo de fuentes originales previsto, no requisito de ejecución; no se ha confirmado su carga. `data/raw/`, `data/processed/`, `scripts/ingestion/`, `sql/` contienen fuentes y procesamiento local. No enviar datos crudos ni secretos al navegador.

## 3. Inventario y escalas
| Fuente | Registros | Resolución / periodo | Uso |
|---|---:|---|---|
| DANE MGN + CNPV | 4.787 | Manzana, 2018, Pereira | Población, viviendas, hogares, internet, usos mixtos |
| Barrios Pereira ArcGIS | 486 | Barrio, versión de fuente | Límites y navegación |
| CRC | 11.061 | Centro poblado, 2023–2026 Q2 | Cobertura móvil por operador, tecnología y señal |
| CNPV municipal | 56 | Municipio, 2018 | Contexto demográfico |
| IPM | 48 | Municipio, 2018 | Privaciones y pobreza multidimensional |
| GEIH | 130 | Área metropolitana, 2026 | Contexto laboral |
| EMICRON | 10 | Departamento, 2025 | Contexto de micronegocios y registro |
| CENU | 3 | Municipio, 2024 | Unidades económicas |
| RUD histórico (archivo público) | 552 | Municipio, ago–sep 2026 | Serie de registros acumulados, tres ciudades |
| RUD consolidado | 18 | Municipio, 12 dic 2026 | Último reporte local disponible, tres ciudades |
| Copernicus EMSR916 AOI02 v1 | 3.061 | Punto/línea/polígono, 11 ago 2026 | Daños, vías, barreras y área de interés |

Total: **20.212 registros fuente** (5.273 geometrías base + 3.061 geometrías de desastre + 817 métricas + 11.061 registros CRC); no son personas únicas. Las tablas `source_geometries_v1`, `source_disaster_geometries_v1`, `source_metrics_v1`, `source_raw_records_v1` están en `territorial_recovery`. No volver a ingerir datos existentes.

### Datos clave para la demostración
- CENU: Pereira 22.778; Manizales 18.194; Cali 99.147 unidades económicas en 2024. No son negocios damnificados ni clasificación individual de informalidad.
- RUD consolidado 12 dic: Pereira 110.931 personas y 47.259 familias registradas; 4.342 viviendas destruidas. Manizales 14.263 personas y 9.054 familias; Cali 97.413 personas y 45.215 familias. No son beneficiarios verificados por Transparentes.
- Copernicus: 76 observaciones de edificios residenciales destruidos, 85 dañados, 21 posiblemente dañados (182 total); 2.867 segmentos de transporte, 24 con daño observado, 2.843 sin daño visible; 11 puntos de barrera vial; 1 AOI. Fuente de imagen post-evento Pléiades-1A/1B, 11 ago 2026 15:31 UTC, 0,5 m. No sumar barreras a segmentos como daños independientes sin verificar.
- Cruce DANE–CRC: 76/76 centros poblados y 4.787/4.787 manzanas vinculadas por identificador. El dato CRC no tiene resolución de manzana.
- Cruce espacial preliminar ejecutado en ClickHouse: 176/182 observaciones de edificios en manzanas, 163/182 en barrios; 114 manzanas distintas, 46 con observaciones de destrucción; 8.482 personas censadas en 2018 en las 114 manzanas, 3.101 en las 46. Entre viviendas con respuesta conocida de internet en las 114 manzanas: 984 sin internet de 3.144 (31,3%). 10/11 barreras vinculadas a barrios; 1/11 a manzanas. No hay cruces múltiples devueltos por el predicado utilizado. Los cruces se calcularon pero NO están persistidos ni expuestos por API. No inferir damnificados, conectividad actual ni cobertura completa de evaluación. Seis puntos no vinculados a manzana y 19 no vinculados a barrio deben conservarse.

## 4. Contrato existente y verificación de producción
Base: `/api/v1`. El mapa base sólo soporta Pereira (`66001`); las tres ciudades tienen algunos datos municipales, no geometría equivalente.

| GET | Uso / estructura de referencia (consultar OpenAPI) |
|---|---|
| `/health/live` | `{ "status": "ok" }`, sin consulta a BD |
| `/health` | Estado de conexión SQL; no usar como polling |
| `/api/v1/territories` | Array con `municipality_code`, `name`, `department` |
| `/api/v1/layers?municipality=66001` | `geographic_layers`: `layer`, `snapshot_id`, `reference_period`, `source_url`, `records`; `pending_layers` |
| `/api/v1/map/features?municipality=66001&layer=census_block&limit=500` | GeoJSON FeatureCollection; `snapshot_id`, `total_matching`, `next_offset`; `features[].id`, `geometry`, `properties.zone_id`, `name`, `layer`, `comuna_code`, `comuna_name`, `reference_period`, `source_url`; manzana: `internet_exclusion_pct`, `internet_known_responses` |
| `/api/v1/zones/{zone_id}/metrics?municipality=66001` | `zone_id`, `snapshot_id`, `reference_period`, `source_url`, `evidence_type`, `metrics[]` con `metric`, `value`, `unit` y numerador/denominador cuando aplica |

`layer`: `census_block` o `barrio`. `bbox=west,south,east,north` en lon/lat WGS84, `offset>=0`, `1<=limit<=1000`. Usar `snapshot_id` del catálogo, no asumir que siempre existe una única versión. El endpoint de métricas actual sólo acepta identificadores de manzana; no usarlo con el ID de barrio. `next_offset=null` termina paginación. No convertir códigos DANE a números. Tratar `null` como sin dato. Errores 404/409/422/502/503 deben tener estados UI distintos. `pending_layers` puede estar desactualizado frente al almacén; verificar capacidades reales.

Ejemplo de manzana `6600110000000011510341`: población 824, unidades mixtas 1, 55 sin internet / 260 respuestas sí/no = 21,15%. Valores históricos, no actuales. La verificación remota confirmó esta muestra.

### Resultado de aceptación de producción

| Prueba | HTTP | Tiempo observado |
|---|---:|---:|
| Acceso anónimo denegado | 403 | 0,766 s |
| Liveness | 200 | 2,609 s |
| Conexión SQL | 200 | 0,299 s |
| Catálogo territorial | 200 | 0,220 s |
| Catálogo de capas y conteos | 200 | 0,311 s |
| Primera página de manzanas | 200 | 1,995 s |
| Segunda página de manzanas sin IDs repetidos | 200 | 0,290 s |
| Primera página de barrios | 200 | 0,344 s |
| Métricas de manzana de referencia | 200 | 0,283 s |
| Bbox inválido rechazado | 422 | 0,227 s |
| Cali sin capa geográfica rechazada | 404 | 0,231 s |

**11/11 pruebas aprobadas.** Las páginas de muestra contenían dos geometrías cada una. Los tiempos corresponden a una sola ejecución, no a una prueba de carga. No se verificaron todos los polígonos, filtros espaciales válidos, concurrencia, memoria, compresión ni acceso de cada colaborador. Conservar `production-verification.json` generado por `scripts/verify_production.py` como evidencia reproducible.

### Arranque en frío y errores transitorios
El primer ensayo de conexión SQL devolvió HTTP 502 tras aproximadamente 60,59 s. El ensayo posterior pasó sin cambios de revisión ni credenciales reportados. ClickHouse tiene escalado a inactividad de 15 minutos y se observó en estado idle; el arranque en frío es una explicación probable, no una causa raíz demostrada. Cloud Run también mostró cierre e inicio de procesos. Mostrar una indicación de carga/reintento manual ante 502/503, utilizar reintentos acotados con espera y cancelar peticiones obsoletas. No realizar polling de `/health` ni mantener ClickHouse activo artificialmente. No cambiar recursos, permisos ni tiempos de espera sin coordinación.

Snapshots confirmados en los logs de prueba:
- Manzanas: `2f25e51df78d707cb6b656187d6b30239d8ee97a1975fe48b06f4f075c9ff2bd`.
- Barrios: `70545a5eae285d76523cfd26456b4b58afc803fdba6db18a0dfc7f9d464e713f`.

El catálogo sigue siendo la fuente de selección de snapshots para el cliente.

## 5. Acceso de desarrolladores y producción
El servicio requiere IAM. El propietario debe dar `roles/run.invoker` a cada colaborador autorizado, limitado al servicio, no permisos de administrador. Sustituir el correo por el real:
```bash
gcloud run services add-iam-policy-binding transparentes-api \
  --project=archivo-nacion --region=us-east1 \
  --member='user:CORREO_REAL_DEL_COLABORADOR' --role=roles/run.invoker
```
El colaborador inicia sesión (`gcloud auth login`) y utiliza:
```bash
gcloud run services proxy transparentes-api --project=archivo-nacion --region=us-east1 --port=8080
```
Documentación: http://localhost:8080/docs ; contrato: http://localhost:8080/openapi.json.
Para prueba directa:
```bash
curl --fail-with-body -H "Authorization: Bearer $(gcloud auth print-identity-token)" \
  'https://transparentes-api-839598043152.us-east1.run.app/api/v1/layers'
```
No guardar tokens en Git, no usar credenciales de administrador ni de ClickHouse en JS. El proxy local sirve para desarrollo, no para publicar el frontend. Para integración web real, preferir una ruta same-origin en el backend existente (BFF), con sesión/roles del usuario y una identidad de servicio autorizada que obtenga ID tokens de Google con audiencia del servicio receptor. Si hosting está fuera de GCP, evaluar federación de identidad o un gateway autorizado; no asumir que un Worker ya dispone de identidad GCP. Configurar CORS exacto sólo si es necesario; CORS no autentica. No volver pública la API para evitar resolver IAM. Referencias: https://docs.cloud.google.com/run/docs/authenticating/developers y https://docs.cloud.google.com/run/docs/authenticating/service-to-service.

## 6. UI geoespacial: integración dentro de la web existente
Preservar navegación, identidad visual, componentes, autenticación y formularios actuales. Usar MapLibre GL JS si no hay un motor equivalente ya funcionando. Si existe Leaflet u otro motor capaz de polígonos/GeoJSON, no migrarlo sólo por preferencia. Separar adaptador de datos del renderer. 

### Vista de territorio
- Selector municipal (Pereira disponible; Cali/Manizales sólo resumen municipal hasta contar con geometría). Centro de mapa derivado de geometrías. Zoom y capas persistentes en la sesión.
- Barrios como límites de contexto; manzanas como polígonos interactivos a escala de detalle. Filtros por comuna si existen. No renderizar un SVG ficticio como evidencia real.
- Selector de indicador: empezar por exclusión de internet histórica, disponible en propiedades de manzanas; población y unidades mixtas están en detalle de manzana, no en todas las propiedades actuales. No hacer 4.787 solicitudes individuales para colorear un indicador. Pedir un endpoint agregado o propiedad precalculada.
- Leyenda con unidad, año, fuente y categorías; gris tramado o estilo diferenciado para sin dato, no confundir con cero. Selección de manzana abre panel con métricas y provenance. La selección de barrio sólo muestra datos disponibles, no inventar agregados.

### Vista de impacto (extensión pendiente)
| Capa | Visualización recomendada | Evidencia |
|---|---|---|
| Edificios observados | Puntos: destruido rojo, dañado naranja, posible amarillo; icono/forma además de color | Copernicus 11 ago |
| Transporte | Líneas dañadas destacadas; resto gris fino, opcional | Segmentos observados, no longitud afectada |
| Barreras | Puntos con símbolo de interrupción | 11 observaciones, no cierres actuales verificados |
| Área de interés | Contorno discontinuo | Alcance del producto, no cobertura de evaluación confirmada |
| Daño por manzana | Relleno por conteo de observaciones, etiqueta de evidencia | Cruce espacial versionado pendiente de persistir |
| RUD | Tarjetas/serie temporal municipal | No asignar cifras municipales a manzanas |

La UI debe poder mostrar capas simultáneas, inspeccionar una observación y seleccionar un territorio. No clasificar zonas sin observaciones como indemnes; indicar que la cobertura real de evaluación es desconocida. No calcular tasas de daño sin denominador de edificios evaluados. En el futuro separar la huella de imágenes y el área efectivamente evaluada si se valida su significado. 

### Vista de contexto económico
Mostrar cifras CENU municipales, indicadores GEIH en su área metropolitana, EMICRON departamental e IPM municipal con etiquetas geográficas explícitas. Las unidades de uso mixto de CNPV son un proxy histórico, no negocios informales identificados. No inventar un mapa de informalidad por manzana. CRC sólo por centro poblado y periodo; mientras no haya polígonos de centro poblado, presentar información contextual vinculada al bloque, no una superficie de intensidad a nivel calle.

### Vista operativa de ayudas / casos
Reutilizar el registro de personas y negocios ya construido por el equipo. Al abrir un caso, permitir relacionarlo con un territorio a través de la ubicación autorizada que ya recogen, no obligar a volver a registrar personas. El backend operativo resuelve/valida `municipality_code`, `zone_id` y `zone_snapshot_id` (si hay ubicación suficiente), conserva estado de precisión y fuente; si no hay coordenada, guardar sólo municipio o barrio verificado, nunca inventar un bloque. Conservar evidencia de ubicación y derecho a corrección. No realizar geocodificación externa de direcciones sensibles sin autorización y protección adecuadas.

Flujo propuesto (adaptar al existente): solicitud → verificación documental/territorial → decisión humana de elegibilidad → asignación → desembolso registrado/conciliado → seguimiento. El contexto geográfico puede sugerir preguntas de verificación o visitas de campo; no aprobar, rechazar ni pagar automáticamente por un score territorial. Un caso puede tener múltiples observaciones de necesidades y seguimiento. No duplicar tablas de personas, expedientes ni identidad si ya existen. 

Vista pública: sólo agregados con control de divulgación, suprimir o agrupar celdas pequeñas según política aprobada, sin nombres, documentos, teléfonos, llaves Bre-B, domicilios exactos ni coordenadas de beneficiarios. Vista autorizada: acceso mínimo necesario y registro de auditoría. No poner expedientes en mapas públicos ni en logs de URL. La cuenta `transparentes_reader` no escribe ni procesa pagos.

### Recuperación y transparencia financiera
El ledger operacional debe conservar identificadores idempotentes, estados, montos, evidencia de conciliación y trazabilidad; transferencia enviada no equivale a recibida o recuperación. Diferenciar solicitudes, casos verificados, asignaciones, pagos conciliados y seguimiento. Mostrar tasas con denominadores definidos y fechas de corte; no prometer impacto causal. Registro de reapertura, ingresos relativos a línea base (si existe y está autorizada) y necesidades pendientes como observaciones futuras, nunca rellenar con RUD.

## 7. Rendimiento y contrato de integración
- Cargar catálogo una vez; fijar snapshot por sesión. En mapas, usar bbox del viewport, debounce de 250–400 ms, AbortController para cancelar solicitudes obsoletas, paginar hasta `next_offset=null` con bbox/snapshot constantes. Evitar peticiones por frame y duplicados; no duplicar geometrías entre páginas. Cargar barrio y manzana según zoom/visibilidad.
- Cachear por municipio/capa/snapshot/bbox/offset/filtros. No cachear datos privados de casos en almacenamiento compartido. MapLibre: GeoJSON source + fill/line/symbol layers, no un marcador DOM por manzana. No simplificar de forma que cambie los límites analíticos; simplificación visual futura versionada.
- Sólo solicitar detalle de manzana al seleccionar; precomputar agregados para coropletas. El servidor tiene un cache por instancia; escala a cero, por lo que el primer request puede demorar. Evitar polling y reintentos sin límite. Mostrar carga, vacío, no autorizado, error y datos desactualizados.
- No cambiar las rutas existentes. Si la API no devuelve una capa, mostrar «pendiente de integración», no inventar datos reales. Mocks permitidos sólo marcados como demo y aislados de producción.

Ejemplo de adaptador browser (BFF autenticado por el sistema actual; `/territorial` es prefijo propuesto, no ruta desplegada):
```js
async function getMapPage({layer, snapshotId, bbox, offset=0, signal}) {
  const q = new URLSearchParams({municipality:'66001', layer,
    snapshot_id:snapshotId, bbox:bbox.join(','), offset:String(offset), limit:'500'});
  const r = await fetch(`/territorial/api/v1/map/features?${q}`, {signal, credentials:'same-origin'});
  if (!r.ok) throw new Error(`Territorial HTTP ${r.status}`);
  return r.json();
}
```
En desarrollo, el adaptador puede utilizar un proxy same-origin hacia localhost:8080. No poner el token de gcloud en este código. 

## 8. Contratos futuros (propuesta; NO implementados)
Acordar antes de programar; la tabla fuente existe, pero el frontend aún no puede consultar estas rutas en producción:
- `GET /api/v1/map/damage` — GeoJSON paginado por municipio/producto/role/bbox; roles damage, transportation, road_barrier, area_of_interest. Propiedades mínimas: observation_id, product_id, snapshot_id, observed_at, damage_category, source_url, layer_role. No inventar category para barreras o AOI.
- `GET /api/v1/zones/{zone_id}/impact` — resultados precalculados del cruce; indicar versión de geometría, fuente de desastre, conteos por categoría, estado de evaluación desconocido, población histórica y denominadores explícitos.
- `GET /api/v1/municipalities/{code}/impact` — RUD por fecha y fuente, sin sumar snapshots; CENU/contexto en respuesta separada o campo claramente diferenciado.
- `GET /api/v1/population-centres/{id}/coverage` — CRC por trimestre, operador, tecnología y nivel de señal; no sumar áreas superpuestas.
- Catálogo de capacidades actualizado para nuevas capas. Conceder SELECT únicamente sobre tablas/vistas públicas requeridas después de revisar. Nuevos endpoints deben conservar el esquema y los límites del contrato actual.

## 9. División de responsabilidades y definición de terminado
**Equipo geoespacial/UI**: inspeccionar el frontend existente, implementar adaptador, mapa real de manzanas/barrios, selección, leyendas, filtros, indicadores históricos; preparar toggles de desastre y estados pendientes. Integrar ubicación con los formularios existentes a través del backend, no crear otro registro. Entregar capturas, pruebas y lista de endpoints faltantes.

**Equipo operacional/backend**: documentar modelos, rutas y estados reales de intake/casos/beneficiarios/ledger; identificar el punto de extensión para vínculo geográfico; proponer autenticación BFF; conservar permisos y reglas existentes. No ejecutar pagos reales en la demo. 

**Equipo de datos**: persistir cruces con snapshots, registrar observaciones no vinculadas, publicar vistas/contrato de impacto y permisos mínimos; contrastar resultados con fuentes. Extender API en un cambio pequeño tras verificación. 

Criterios de aceptación del MVP: mapa de Pereira con polígonos reales y fuente/fecha, manzana clicable con métricas verificadas, navegación sin ráfagas de solicitudes, manejo de fallos IAM/BD, no mostrar datos personales públicamente, conservar los flujos actuales y sus pruebas; capa Copernicus real y agregados de impacto cuando las rutas estén disponibles. Todos los cambios indican qué es fuente real, estimación, proxy, evidencia operativa o demo. No presentar como completado aquello que no ha sido probado.

## 10. Prompt breve para los agentes del equipo
Lee AGENTS.md y esta guía. Inspecciona primero el frontend, rutas, autenticación, modelos de personas/casos y hosting existentes; conserva su arquitectura. Implementa un adaptador geográfico con los endpoints verificados de Transparentes, mapa real de Pereira, capas y panel de manzana, paginación y manejo de errores. Prepara las capas de impacto pendientes según contrato propuesto, sin simular que ya funcionan. Relaciona ubicación con el registro existente de personas/negocios sólo mediante interfaces autorizadas; no dupliques el registro ni publiques información personal. No cambies IAM, no despliegues, no re-ingieras datos, no ejecutes pagos y no refactorices módulos no relacionados. Entrega diff acotado, pruebas ejecutadas, instrucciones de conexión y bloqueos concretos. Coordina con el equipo de datos los endpoints aún inexistentes.

## Fuentes públicas y trazabilidad
- Copernicus: https://mapping.emergency.copernicus.eu/activations/EMSR916/
- CENU: https://censoeconomiconacionalurbano.dane.gov.co/
- RUD: https://rud.gestiondelriesgo.gov.co/ ; archivo histórico: https://datosdelterremoto.org/data/public/rud.json
- DANE MGN/CNPV: https://geoportal.dane.gov.co/
- Los datos fuente, identificadores de snapshots y fechas deben consultarse en ClickHouse y catálogo. La guía utiliza los resultados verificados previamente y las salidas compartidas; no se han inspeccionado los contenidos actuales de app/ y hosting/. Las pruebas autenticadas fueron ejecutadas por el propietario y sus resultados y logs se compartieron en la conversación; no se ejecutaron directamente desde esta conversación.
