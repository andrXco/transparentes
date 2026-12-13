# Fuentes, integraciones y procedencia

[Índice de documentación](../README.md) · [Mapa de flujos](../mapas/flujos-de-datos.puml)

## Catálogo inicial

| Fuente | Aporte al proyecto | Estado |
| --- | --- | --- |
| Pereira municipal y privada | Dos fuentes sintéticas independientes para probar ingestión y coincidencias. | [Fixtures y resultados esperados](../../backend/fixtures/pereira/README.md). |
| Cali y Manizales | Fuentes sintéticas adicionales para probar cruce intermunicipal. | Fixtures por crear con el mismo contrato. |
| Registros municipales, Gobierno nacional y sector privado | Referencias de origen institucional. El reto menciona el formulario, tablero y fondo de Cali y las rutas municipales de Pereira y Manizales. | El evento carece de integraciones institucionales habilitadas. [Reto oficial](https://hack.usecroma.com/retos/apoyos-que-se-pueden-seguir/md) |
| Datos.gov.co / Socrata | Datos abiertos en CSV o JSON para contexto y cruce territorial compatible. | Verificado: RUES de Confecámaras (`c82u-588k`), matrículas activas de personas naturales por jurisdicción de cámara. [Snapshots y consulta](../../backend/snapshots/territorios/README.md) |
| DANE / Croma | Contexto estadístico público; GEIH, EMICRON, IPM o censo son candidatos según cobertura y pertinencia. | Verificado: TD de la GEIH por área metropolitana (trimestre móvil a octubre de 2026) e IPM municipal del censo 2018. [Snapshots y consulta](../../backend/snapshots/territorios/README.md) · [Croma Colombia](https://usecroma.com/es/co) |
| SQLite local | Registro operativo relacional de los apoyos del piloto. | Las migraciones preparan la base de Pereira. El importador incorporará los registros ficticios. [Arranque local](../entrega/LOCAL.md) |
| DuckDB / MotherDuck | Proyecciones agregadas para consultas estadísticas. | Herramientas consideradas en el diseño previo. La implementación del tablero queda para una fase posterior. |

## Contratos mínimos de procedencia

**Operativo.** Conservar organización, sistema de origen, ID externo, municipio y fecha de ingestión. El lote puede contener altas, declaraciones o correcciones autorizadas. Los registros del prototipo se inventan para la demo. Las muestras anonimizadas solo se incorporarían si están autorizadas y ofrecen una utilidad concreta.

**Estadístico.** Registrar proveedor, dataset, descripción del indicador, periodo, unidad, código territorial, nivel geográfico y fecha de consulta. Una cifra de informalidad describe contexto y requiere un denominador verificable para calcular cobertura. Una cifra departamental conserva su nivel aunque se visualice al lado de indicadores municipales.

`GET /v1/public/territories` sirve el snapshot local de Pereira (`66001`), Cali (`76001`) o Manizales (`17001`) según el parámetro `municipality`. Si se omite, devuelve Pereira. Cada indicador conserva el nivel geográfico de su fuente (D11).

| Indicador | Fuente | Nivel | Cobertura real | Periodo |
| --- | --- | --- | --- | --- |
| Tasa de desocupación (TD) | DANE GEIH vía Croma | `metropolitan_area` | Pereira A.M. (incluye Dosquebradas y La Virginia), Cali A.M. (incluye Yumbo), Manizales A.M. (incluye Villamaría) | `2026-10`, `rolling_quarter` (agosto a octubre) |
| IPM total | DANE vía Croma | `municipality` | Hogares del municipio seleccionado | `2018`, `census_year` |
| Privación por trabajo informal | DANE vía Croma | `municipality` | Hogares del municipio seleccionado en el censo de 2018 | `2018`, `census_year` |
| Matrículas activas de personas naturales | Confecámaras RUES vía datos.gov.co | `chamber_jurisdiction` | Cámaras de Comercio de Pereira (`27`), Cali (`08`) y Manizales (`20`), cada una con su jurisdicción | `2026-12`, `month` (extracto del registro) |

Para Cali y Manizales, el anexo oficial de GEIH de octubre de 2026 confirma una TD de **9,7829 %** y **8,0976 %**, respectivamente, al redondear a cuatro decimales. El anexo censal de 2018 confirma un IPM de **11,9 %** y **13,9 %**, y privación por trabajo informal de **75,3 %** y **70,4 %**. Los conteos del RUES son **107.322** y **27.252** al corte `2026-12-11T19:35:51Z`. El `source_as_of` de Croma conserva el corte registrado por @Jei55on en la consulta original del 13 de diciembre de 2026 (#29). La verificación de #59 usó los anexos del DANE y el RUES, sin consultar Croma en vivo. [Consultas, anexos y cortes](../../backend/snapshots/territorios/README.md)

**Analítico.** El snapshot incluye fecha de corte, origen y marca de simulación. Si un proveedor público está caído, usar el último snapshot disponible o un fixture claramente señalado. Las consultas del tablero se sirven desde la proyección y conservan la fecha de la actualización efectiva.

## Antes de activar un proveedor

1. Validar cobertura, granularidad, periodo, permisos de uso y esquema con una consulta reproducible.
2. Preparar un fixture desacoplado para el caso de uso y una prueba de contrato para la fuente elegida.
3. Activar credenciales desde configuración, verificar fallas y reintentos, y documentar el dataset o identificador de serie seleccionado.

Las cifras, normas adicionales y casos de referencia mencionados en las notas de investigación previas quedan como pistas de investigación. El contexto general y la evaluación proceden del [enunciado oficial](https://hack.usecroma.com/retos/apoyos-que-se-pueden-seguir/md).
