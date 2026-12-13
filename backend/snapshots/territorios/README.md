# Snapshots de contexto territorial (datos oficiales)

[Fuentes y procedencia](../../../docs/datos/FUENTES.md) · [Contrato `TerritoryIndicator`](../../../docs/arquitectura/openapi.yaml)

Cifras públicas verificadas para dar contexto a las tres ciudades del piloto (RF09). Son **datos reales y agregados**: no contienen registros de personas y se mantienen separados de los fixtures sintéticos de [`backend/fixtures`](../../fixtures). Todas las filas tienen `simulated=false`.

`indicadores.csv` tiene una fila por cifra. Las columnas del contrato `TerritoryIndicator` (`geography_code`, `geography_level`, `provider`, `dataset`, `indicator`, `period`, `unit`, `value`, `fetched_at`, `simulated`) van acompañadas de la procedencia necesaria para repetir la consulta (`dataset_url`, `query`, `period_type`, `source_as_of`) y de `city_divipola`, la ciudad del piloto junto a la que se muestra la cifra.

## Nivel geográfico

Cada cifra conserva el nivel en que la publica su fuente. `city_divipola` solo indica junto a qué ciudad se muestra: **no convierte la cifra en municipal**.

| `geography_level` | Fuente | Qué cubre |
| --- | --- | --- |
| `municipality` | IPM 2018 | El municipio del código DIVIPOLA. |
| `metropolitan_area` | GEIH | El área metropolitana (Pereira A.M. incluye Dosquebradas y La Virginia; Manizales A.M. incluye Villamaría; Cali A.M. incluye Yumbo). |
| `chamber_jurisdiction` | RUES | Todos los municipios de la jurisdicción de la cámara de comercio. El dataset no publica municipio. |

## Fuentes

### DANE · GEIH, mercado laboral

| Campo | Valor |
| --- | --- |
| Documento oficial | [`anex-GEIH-oct2026.xlsx`](https://www.dane.gov.co/files/operaciones/GEIH/anex-GEIH-oct2026.xlsx), publicación de octubre de 2026 |
| Consulta | Croma `POST /co/dane/labour-market/v1` con `territory_code`, `territory_level=metropolitan_area`, `indicator_code=unemployment_rate`, `period_type=rolling_quarter` |
| Indicador | Tasa de Desocupación (TD), porcentaje |
| Periodo | `2026-10` como trimestre móvil: agosto a octubre de 2026 |
| Cobertura | 23 ciudades y áreas metropolitanas, incluidas las tres del piloto |
| Corte de Croma | 2026-12-07T12:41:37Z |

### DANE · Índice de Pobreza Multidimensional municipal

| Campo | Valor |
| --- | --- |
| Documento oficial | [`anexo-censal-pobreza-municipal-2018.xlsx`](https://www.dane.gov.co/files/investigaciones/condiciones_vida/pobreza/2018/informacion-censal/anexo-censal-pobreza-municipal-2018.xlsx) |
| Consulta | Croma `POST /co/dane/municipal-ipm/v1` con `territory_code` |
| Indicadores | IPM total y privación por trabajo informal, porcentaje de hogares |
| Periodo | Censo Nacional de Población y Vivienda 2018. Es la cifra municipal más reciente, no una medición actual. |
| Cobertura | Los 1.122 municipios |
| Corte de Croma | 2026-12-04T12:16:18Z |

### datos.gov.co · RUES (Confecámaras)

| Campo | Valor |
| --- | --- |
| Dataset | [Personas Naturales, Personas Jurídicas y Entidades Sin Animo de Lucro](https://www.datos.gov.co/Comercio-Industria-y-Turismo/Personas-Naturales-Personas-Jur-dicas-y-Entidades-/c82u-588k), ID `c82u-588k`, licencia CC BY-SA 4.0 |
| Endpoint | `https://www.datos.gov.co/resource/c82u-588k.json` (Socrata SODA) |
| Consulta | `$select=count(*)&$where=codigo_camara='<código>' AND estado_matricula='ACTIVA' AND organizacion_juridica='PERSONA NATURAL'`, con `27` Pereira, `08` Cali y `20` Manizales |
| Columnas usadas | `codigo_camara`, `estado_matricula`, `organizacion_juridica`. La consulta solo devuelve un conteo; los nombres y documentos del dataset no se descargan ni se guardan. |
| Indicador | Matrículas mercantiles activas de personas naturales |
| Periodo | Extracto del registro actualizado el 2026-12-11T19:35:51Z |
| Cobertura | Las 57 cámaras de comercio del país, por jurisdicción de cámara |

## Verificación de Cali y Manizales (#59)

El `source_as_of` de Croma conserva el valor que registró @Jei55on en la [captura original del 13 de diciembre de 2026](https://github.com/andrXco/transparentes/pull/29). La verificación de #59 se hizo directamente con los anexos oficiales del DANE y con consultas de conteo al RUES. No se volvió a consultar Croma en vivo.

| Indicador | Cali | Manizales | Evidencia |
| --- | ---: | ---: | --- |
| TD (%) | 9,7829 | 8,0976 | Anexo GEIH de octubre de 2026, hoja `Total 23 ciudades A.M. Trim`, columna 237 (agosto a octubre), filas 74 y 131 |
| IPM municipal (%) | 11,9 | 13,9 | Anexo censal 2018, hoja `2_IPM Mpio y Dpt`, celdas C1007 y C320 |
| Privación por trabajo informal (%) | 75,3 | 70,4 | Anexo censal 2018, hoja `6_Privaciones IPM Dpt-Mpio`, celdas Q1008 y Q321 |
| Matrículas activas | 107.322 | 27.252 | RUES, cámaras 08 y 20. El corte fue `2026-12-11T19:35:51Z` antes y después de ambos conteos |

## Integración con los proveedores

Estado al 2026-12-13. Los snapshots de Croma se tomaron con el conector de Croma de Claude, no con un cliente HTTP del backend; el adaptador HTTP queda para #30. Las consultas del RUES se hicieron por HTTP anónimo.

### Autenticación

| Proveedor | Credencial | Variable de entorno propuesta |
| --- | --- | --- |
| Croma (`https://api.croma.run`) | API key de organización en `Authorization: Bearer <llave>`. Las llaves personales se rechazan con 401. Se crean en la plataforma de Croma y se muestran una sola vez. | `TRANSPARENTES_CROMA_API_KEY` |
| Socrata / datos.gov.co | Ninguna para consultas simples con `/resource/<id>.json` (SODA 2.x): las consultas de este README funcionaron sin token. Un app token opcional en `X-App-Token` sube el límite de tasa. La documentación de SODA 3.0 (`/api/v3/views/<id>/query.json`) exige token o usuario. | `TRANSPARENTES_SOCRATA_APP_TOKEN` (opcional) |

Los nombres de las variables son una propuesta para #30. Todavía no están en `.env.example` ni en `app/config.py`, y ningún valor se guarda en el repositorio.

### Cuotas, límites y costo

| Proveedor | Qué dice la documentación |
| --- | --- |
| Croma | Cupo por organización, no por llave. Cada consulta a un dataset del DANE cuesta 1 crédito; un acierto de caché (`X-Cache: HIT`) y una petición fallida no cuestan. Sin créditos responde 402 `billing_error`, y al exceder la tasa responde 429 con `Retry-After`. Los encabezados `X-RateLimit-*` pueden faltar. Los datasets del DANE responden de inmediato y nunca pasan a trabajo asíncrono. El cupo mensual depende del plan y no está verificado. [Autenticación](https://docs.usecroma.com/es/authentication.md) · [Límites](https://docs.usecroma.com/es/rate-limits.md) · [Créditos](https://docs.usecroma.com/es/credits.md) |
| Socrata | Sin token, las consultas comparten un cupo por IP; con token no se limitan salvo abuso. No publica cifras. Una petición limitada responde 429. [App tokens](https://dev.socrata.com/docs/app-tokens.html) |

Los snapshots de este directorio usaron 5 consultas a datasets de Croma (2 de mercado laboral y 3 de IPM) y 4 consultas de conteo al RUES (1 agrupada y 3 por cámara), más 3 lecturas de metadatos de datos.gov.co. No se hizo ninguna consulta masiva.

### Peticiones exactas de Pereira

```http
POST https://api.croma.run/co/dane/labour-market/v1
Authorization: Bearer $TRANSPARENTES_CROMA_API_KEY
Content-Type: application/json

{"territory_code": "66001", "territory_level": "metropolitan_area", "indicator_code": "unemployment_rate", "period_type": "rolling_quarter"}
```

```http
POST https://api.croma.run/co/dane/municipal-ipm/v1
Authorization: Bearer $TRANSPARENTES_CROMA_API_KEY
Content-Type: application/json

{"territory_code": "66001"}
```

```http
GET https://www.datos.gov.co/resource/c82u-588k.json?$select=count(*)&$where=codigo_camara='27' AND estado_matricula='ACTIVA' AND organizacion_juridica='PERSONA NATURAL'
```

Respuestas de ejemplo, recortadas a los campos usados. No contienen datos personales.

```json
{"as_of": "2026-12-07T12:41:37.312Z", "total": 1, "page": 1, "per_page": 100,
 "results": [{"territory_code": "66001", "territory_name": "Pereira A.M.", "territory_level": "metropolitan_area",
              "domain": "total", "indicator_code": "unemployment_rate", "indicator": "Tasa de Desocupación (TD)",
              "unit": "percent", "period_type": "rolling_quarter", "period": "2026-10", "value": 9.627673375565163,
              "release": "2026-10", "source_document_url": "https://www.dane.gov.co/files/operaciones/GEIH/anex-GEIH-oct2026.xlsx"}]}
```

```json
{"as_of": "2026-12-04T12:16:18.240Z", "total": 1,
 "results": [{"territory_code": "66001", "territory_name": "PEREIRA", "year": 2018, "ipm": 15.1,
              "deprivations": [{"indicator_code": "informal_work", "total": 75.4, "urban": 74.7, "rural": 79.1}],
              "source_document_url": "https://www.dane.gov.co/files/investigaciones/condiciones_vida/pobreza/2018/informacion-censal/anexo-censal-pobreza-municipal-2018.xlsx"}]}
```

```json
[{"count": "29118"}]
```

### Contrato propuesto de cada respuesta

| Proveedor | Campo | Tipo | Notas |
| --- | --- | --- | --- |
| Croma GEIH | `territory_code` | texto, 5 dígitos | Código DIVIPOLA del municipio núcleo del área. |
| Croma GEIH | `territory_level` | texto | `metropolitan_area` para las tres ciudades. |
| Croma GEIH | `indicator_code`, `unit` | texto | `unemployment_rate` en `percent`. |
| Croma GEIH | `period_type`, `period` | texto, `YYYY-MM` | `rolling_quarter`: los tres meses que terminan en `period`. |
| Croma GEIH | `value` | número | Porcentaje sin redondear; el snapshot guarda 4 decimales. |
| Croma GEIH | `as_of`, `source_document_url` | fecha RFC 3339, URL | Corte de Croma y documento oficial del DANE. |
| Croma IPM | `territory_code`, `year` | texto, entero | Municipio y año censal (2018). |
| Croma IPM | `ipm`, `deprivations[].total` | número | Porcentaje de hogares; la privación `informal_work` también trae `urban` y `rural`. |
| RUES | `count` | texto con un entero | Socrata devuelve el conteo como texto; el adaptador lo convierte a entero. |

## Cómo leer estas cifras

- Las matrículas activas cuentan comerciantes **formales** registrados. No miden el comercio informal ni sirven como denominador de cobertura de los apoyos.
- La privación por trabajo informal del IPM es un porcentaje de hogares en 2018. No es la tasa de informalidad laboral actual.
- Las cifras de distintos niveles o periodos se muestran juntas como contexto, pero no se combinan en un mismo cálculo.

## Actualizar

Los snapshots se usan sin conexión. Para renovarlos, repite las consultas anteriores, reemplaza `value`, `source_as_of` y `fetched_at`, y ejecuta las pruebas de `tests/test_territory_snapshots.py`. La actualización automática desde los proveedores no está configurada y requiere que el equipo la habilite.

## Uso desde el backend

Los puertos `TerritoryProvider` (DANE vía Croma) y `OpenDataProvider` (datos.gov.co) están en `app/application/ports.py`, y el caso de uso `territory_context` en `app/application/territory.py`. `build_providers` (`app/adapters/outbound/providers`) elige el adaptador según la configuración:

| `TRANSPARENTES_TERRITORY_SOURCE` | Adaptador | Red | Credenciales |
| --- | --- | --- | --- |
| `snapshot` (predeterminado) | `SnapshotProvider` lee `TRANSPARENTES_TERRITORY_SNAPSHOT_PATH` | No | Ninguna |
| `http` | `CromaTerritoryProvider` y `SocrataOpenDataProvider` | Sí, solo HTTPS, sin reintentos | `TRANSPARENTES_CROMA_API_KEY` (obligatoria), `TRANSPARENTES_SOCRATA_APP_TOKEN` (opcional) |

Los adaptadores HTTP validan cada respuesta contra el contrato de la sección anterior y fallan con `ProviderError` si una respuesta no lo cumple o si el proveedor responde con un código distinto de 200. Las credenciales solo viajan en encabezados y no aparecen en los mensajes de error ni en los registros. Las pruebas comprueban que, con las respuestas de ejemplo, los adaptadores HTTP producen exactamente las filas de Pereira de este snapshot.

### Paginación de Croma

Croma pagina todas sus respuestas con `total`, `page`, `per_page` (1 a 500, 100 por defecto) y `total_pages`, y ordena GEIH de la más reciente a la más antigua. El 2026-12-13, la consulta de Pereira (`territory_code=66001`, `metropolitan_area`, `unemployment_rate`, `rolling_quarter`) devolvió `total=236`: con el tamaño por defecto serían 3 páginas. La respuesta grabada está en `tests/recorded/croma-labour-market-66001.json`.

`CromaTerritoryProvider` pide `per_page=500` y recorre `page=1, 2, …` hasta `total_pages`, con un máximo de `MAX_PAGES=5` peticiones (2.500 filas) por consulta. Hoy GEIH de Pereira cabe en una sola página, que cuesta 1 crédito, y el IPM municipal en otra. Falla con `ProviderError` en vez de truncar si se supera el máximo, si una página llega con otro número, si cambia el corte `as_of` entre páginas o si el total de filas no coincide con `total`. El modo snapshot no consulta a Croma, así que la suite normal no consume cuota.

## Publicación en la API

`GET /v1/public/territories` publica estas filas con su nivel geográfico y su periodo de origen (D11), sin reetiquetarlas como municipales. Cada indicador lleva `period_type`: `rolling_quarter` para GEIH, `census_year` para el IPM y `month` para el RUES, que aquí aparece como `register_extract` porque es un extracto mensual del registro. También incluye `geography_name`, `dataset_url`, `source_as_of` y `fetched_at`. La consulta (`query`) y el código interno del indicador no se publican.
