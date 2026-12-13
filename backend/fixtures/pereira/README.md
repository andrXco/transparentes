# Fixtures ficticios de Pereira (`66001`)

[Fuentes y procedencia](../../../docs/datos/FUENTES.md) · [Modelo de datos](../../../docs/datos/MODELO.md) · [Contrato de importación](../../../docs/arquitectura/openapi.yaml)

Dos fuentes independientes de Pereira para probar la importación (#6), la detección de posibles duplicidades (#7) y el guion de aceptación (#4). Todos los datos son inventados: las identidades usan el prefijo `DEMO-`, y las organizaciones, programas e identificadores externos no corresponden a registros reales.

| Archivo | Contenido |
| --- | --- |
| `programas.csv` | Organizaciones y programas que deben existir antes de importar. |
| `municipal.csv` | Fuente municipal: `alcaldia-pereira`, sistema `piloto-municipal`, 4 filas. |
| `privada.csv` | Fuente privada: `fondo-comercio-demo`, sistema `crm-fondo`, 4 filas. |
| `resultados-esperados.csv` | Resultado esperado por fila al importar y al repetir el lote, y resultado esperado de la comprobación de duplicidad. |

## Formato de las fuentes

Cada fila corresponde a un `ImportRow` de `POST /v1/imports`, con los objetos anidados aplanados en columnas. UTF-8, separador coma, con encabezado.

| Columna | Campo del contrato | Regla |
| --- | --- | --- |
| `country` | `identity.country` | Dos letras. Se normaliza a mayúsculas. |
| `document_type` | `identity.document_type` | Hasta 12 caracteres alfanuméricos. Se normaliza a mayúsculas. |
| `document_number` | `identity.document_number` | `DEMO-` seguido de letras, números o guiones. Se recortan espacios y se normaliza a mayúsculas. |
| `program_id` | `program_id` | Debe existir en `programas.csv` y pertenecer a la organización de la fila. |
| `municipality` | `municipality` | Código DIVIPOLA de 5 dígitos. |
| `support_type` | `support_type` | `bono` o `capacitacion` en este piloto. |
| `organization_id`, `system`, `external_id` | `source.*` | Clave de idempotencia de origen. |
| `occurred_at` | `occurred_at` | RFC 3339 con zona horaria. |

## Casos cubiertos

| Caso | Filas | Qué demuestra |
| --- | --- | --- |
| Coincidencia plausible de la misma ayuda | `municipal.csv` fila 1 y `privada.csv` fila 1 | `DEMO-PEREIRA-01` recibe un `bono` en cada fuente con 3 días de diferencia. La fila privada escribe la identidad en minúsculas y con espacios, así que la normalización debe resolver el mismo comerciante. |
| Dos apoyos compatibles para una identidad | `municipal.csv` fila 2 y `privada.csv` fila 2 | `DEMO-PEREIRA-02` recibe un `bono` municipal y una `capacitacion` privada. Son apoyos distintos y no deben generar alerta. |
| Rechazo aislado | `privada.csv` fila 4 | `occurred_at` no tiene zona horaria. Se rechaza con `invalid_request` y las demás filas del lote se procesan igual. |
| Control | `municipal.csv` filas 3 y 4, `privada.csv` fila 3 | Identidades que aparecen en una sola fuente. |

## Conteos esperados

Partiendo de una base migrada con los registros de `programas.csv` y sin comerciantes ni apoyos:

| Paso | Resultado por fila | `merchant` | `support` | `source_record` | `support_event` |
| --- | --- | --- | --- | --- | --- |
| 1. Importar `municipal.csv` | 4 `created` | 4 | 4 | 4 | 4 |
| 2. Importar `privada.csv` | 3 `created`, 1 `rejected` | 5 | 7 | 7 | 7 |
| 3. Repetir `municipal.csv` | 4 `unchanged` | 5 | 7 | 7 | 7 |
| 4. Repetir `privada.csv` | 3 `unchanged`, 1 `rejected` | 5 | 7 | 7 | 7 |

Los conteos son totales acumulados. Cada apoyo creado tiene un único evento `registered`. El paso 2 crea solo un comerciante nuevo (`DEMO-PEREIRA-05`), porque `DEMO-PEREIRA-01` y `DEMO-PEREIRA-02` ya existen desde el paso 1. La fila rechazada no crea comerciante. Si se importa primero `privada.csv`, los totales finales son los mismos.

## Duplicidad esperada

`POST /v1/supports/{id}/duplicate-check` debe devolver `review_required` para los dos apoyos de `DEMO-PEREIRA-01` y `clear` para los demás.

La regla está **pendiente de acordar en #7**. Estos fixtures asumen esta propuesta: es posible duplicidad cuando un mismo comerciante tiene dos apoyos del mismo `support_type`, de organizaciones distintas, con `occurred_at` separados por 30 días o menos. Un tipo distinto se considera compatible. Si el equipo acuerda otra ventana o una compatibilidad por programa, hay que revisar las fechas y los casos de este directorio.

## Supuestos pendientes de confirmar

- El importador (#6) crea el comerciante cuando la identidad normalizada aún no existe y lo reutiliza en caso contrario.
- La carga de `programas.csv` forma parte del `demo seed` de #6. Las migraciones solo registran el municipio.
- El formato CSV aplanado se acordará con Andrés. El contrato JSON de `POST /v1/imports` no cambia.
