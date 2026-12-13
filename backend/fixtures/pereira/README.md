# Fixtures ficticios de Pereira (`66001`)

[Fuentes y procedencia](../../../docs/datos/FUENTES.md) · [Modelo de datos](../../../docs/datos/MODELO.md) · [Contrato de importación](../../../docs/arquitectura/openapi.yaml)

Dos fuentes independientes de Pereira para probar la importación (#6), la detección de posibles duplicidades (#7) y el guion de aceptación (#4). Todos los datos son inventados: las identidades usan el prefijo `DEMO-`, y las organizaciones, programas e identificadores externos no corresponden a registros reales.

| Archivo | Contenido |
| --- | --- |
| `programas.csv` | Organizaciones y programas que deben existir antes de importar. |
| `municipal.csv` | Fuente municipal: `alcaldia-pereira`, sistema `piloto-municipal`, 6 filas. |
| `privada.csv` | Fuente privada: `fondo-comercio-demo`, sistema `crm-fondo`, 10 filas. |
| `resultados-esperados.csv` | Importación inicial, reintento, comprobación de duplicidad y entrega por fila. |
| `entregas.csv` | Trece entregas sintéticas para `demo seed --city 66001`. |
| `celdas-esperadas.csv` | Conteos, montos y decisión de publicación por celda para noviembre de 2026. |

## Formato de las fuentes

Cada fila corresponde a un `ImportRow` de `POST /v1/imports`, con los objetos anidados aplanados en columnas. UTF-8, separador coma, con encabezado.

| Columna | Campo del contrato | Regla |
| --- | --- | --- |
| `country` | `identity.country` | Dos letras. Se normaliza a mayúsculas. |
| `document_type` | `identity.document_type` | Hasta 12 caracteres alfanuméricos. Se normaliza a mayúsculas. |
| `document_number` | `identity.document_number` | `DEMO-` seguido de letras, números o guiones. Se recortan espacios y se normaliza a mayúsculas. |
| `program_id` | `program_id` | Debe existir en `programas.csv` y pertenecer a la organización de la fila. |
| `municipality` | `municipality` | Código DIVIPOLA de 5 dígitos. |
| `support_type` | `support_type` | `bono`, `capacitacion` o `insumos` en estos fixtures. |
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
| 1. Importar `municipal.csv` | 6 `created` | 5 | 6 | 6 | 6 |
| 2. Importar `privada.csv` | 9 `created`, 1 `rejected` | 10 | 15 | 15 | 15 |
| 3. Repetir `municipal.csv` | 6 `unchanged` | 10 | 15 | 15 | 15 |
| 4. Repetir `privada.csv` | 9 `unchanged`, 1 `rejected` | 10 | 15 | 15 | 15 |

Los conteos son acumulados y corresponden a la importación por lotes. Cada apoyo creado tiene un evento `registered`. La fila rechazada no crea comerciante.

## Duplicidad esperada

La regla D1 revisa coincidencias del mismo comerciante y tipo de apoyo dentro de la ventana inicial de 30 días, incluso dentro de una entidad. Los pares de prueba son `MUN-PEI-0001` / `FCD-2026-101` entre entidades y `MUN-PEI-0005` / `MUN-PEI-0006` dentro de la alcaldía. El archivo de entregas documenta las resoluciones para los dos apoyos municipales que se entregan.

## Entregas y observatorio

`entregas.csv` usa la clave `organization_id`, `system`, `external_id`. Cada fila incluye `delivered_at` en RFC 3339 con zona horaria y `amount_cop` en pesos enteros. `duplicate_resolution` registra el motivo de la resolución cuando corresponde. Una corrección incluye `corrected_at`, `corrected_amount_cop` y `correction_reason`; el monto corregido reemplaza al original en la proyección.

El segundo `demo seed` conserva las trece entregas y sus eventos. El [guion de aceptación](../../../docs/entrega/ACEPTACION.md) reproduce la carga y compara la proyección interna y el resumen público con `celdas-esperadas.csv`.
