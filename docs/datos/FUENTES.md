# Fuentes, integraciones y procedencia

[Índice de documentación](../README.md) · [Mapa de flujos](../mapas/flujos-de-datos.puml)

## Catálogo inicial

| Fuente | Aporte al proyecto | Estado |
| --- | --- | --- |
| Pereira municipal y privada | Dos fuentes sintéticas independientes para probar ingestión y coincidencias. | [Fixtures y resultados esperados](../../backend/fixtures/pereira/README.md). |
| Cali y Manizales | Fuentes sintéticas adicionales para probar cruce intermunicipal. | Fixtures por crear con el mismo contrato. |
| Registros municipales, Gobierno nacional y sector privado | Referencias de origen institucional. El reto menciona el formulario, tablero y fondo de Cali y las rutas municipales de Pereira y Manizales. | El evento carece de integraciones institucionales habilitadas. [Reto oficial](https://hack.usecroma.com/retos/apoyos-que-se-pueden-seguir/md) |
| Datos.gov.co / Socrata | Datos abiertos en CSV o JSON para contexto y cruce territorial compatible. | Dataset, endpoint y campos por verificar. [Portal de Datos Abiertos](https://www.datos.gov.co/) |
| DANE / Croma | Contexto estadístico público; GEIH, EMICRON, IPM o censo son candidatos según cobertura y pertinencia. | Indicador, geografía, periodo y consulta por verificar. [DANE](https://www.dane.gov.co/) · [Croma Colombia](https://usecroma.com/es/co) |
| SQLite local | Registro operativo relacional de los apoyos del piloto. | Las migraciones preparan la base de Pereira. El importador incorporará los registros ficticios. [Arranque local](../entrega/LOCAL.md) |
| DuckDB / MotherDuck | Proyecciones agregadas para consultas estadísticas. | Herramientas consideradas en el diseño previo. La implementación del tablero queda para una fase posterior. |

## Contratos mínimos de procedencia

**Operativo.** Conservar organización, sistema de origen, ID externo, municipio y fecha de ingestión. El lote puede contener altas, declaraciones o correcciones autorizadas. Los registros del prototipo se inventan para la demo. Las muestras anonimizadas solo se incorporarían si están autorizadas y ofrecen una utilidad concreta.

**Estadístico.** Registrar proveedor, dataset, descripción del indicador, periodo, unidad, código territorial, nivel geográfico y fecha de consulta. Una cifra de informalidad describe contexto y requiere un denominador verificable para calcular cobertura. Una cifra departamental conserva su nivel aunque se visualice al lado de indicadores municipales.

**Analítico.** El snapshot incluye fecha de corte, origen y marca de simulación. Si un proveedor público está caído, usar el último snapshot disponible o un fixture claramente señalado. Las consultas del tablero se sirven desde la proyección y conservan la fecha de la actualización efectiva.

## Antes de activar un proveedor

1. Validar cobertura, granularidad, periodo, permisos de uso y esquema con una consulta reproducible.
2. Preparar un fixture desacoplado para el caso de uso y una prueba de contrato para la fuente elegida.
3. Activar credenciales desde configuración, verificar fallas y reintentos, y documentar el dataset o identificador de serie seleccionado.

Las cifras, normas adicionales y casos de referencia mencionados en las notas de investigación previas quedan como pistas de investigación. El contexto general y la evaluación proceden del [enunciado oficial](https://hack.usecroma.com/retos/apoyos-que-se-pueden-seguir/md).
