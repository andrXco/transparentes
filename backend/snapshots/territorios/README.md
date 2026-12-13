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
| Consulta | Croma `dane_municipal_ipm` con `territory_code` |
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

## Cómo leer estas cifras

- Las matrículas activas cuentan comerciantes **formales** registrados. No miden el comercio informal ni sirven como denominador de cobertura de los apoyos.
- La privación por trabajo informal del IPM es un porcentaje de hogares en 2018. No es la tasa de informalidad laboral actual.
- Las cifras de distintos niveles o periodos se muestran juntas como contexto, pero no se combinan en un mismo cálculo.

## Actualizar

Los snapshots se usan sin conexión. Para renovarlos, repite las consultas anteriores, reemplaza `value`, `source_as_of` y `fetched_at`, y ejecuta las pruebas de `tests/test_territory_snapshots.py`. La actualización automática desde los proveedores no está configurada y requiere que el equipo la habilite.
