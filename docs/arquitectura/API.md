# Contrato HTTP inicial

[Arquitectura](README.md) · [Modelo de datos](../datos/MODELO.md)

Estas rutas describen la propuesta para acordar con frontend en OpenAPI. Los esquemas de entrada y salida, los errores y la autenticación de registro inicial están por concretar.

| Método | Ruta | Acceso y semántica |
| --- | --- | --- |
| GET | `/health` | Estado técnico básico, sin credenciales ni configuración. |
| POST | `/v1/merchants` | Registro de comerciante ficticio por el canal habilitado. |
| POST | `/v1/imports` | Entidad autorizada. Recibe un lote identificado por origen y devuelve el resultado por registro. |
| POST | `/v1/supports` | Entidad autorizada. Registra una solicitud o declaración según el origen. |
| POST | `/v1/supports/{id}/events` | Entidad autorizada por caso y transición. Registra una acción en el historial. |
| POST | `/v1/supports/{id}/duplicate-check` | Entidad autorizada. Devuelve el resultado mínimo de la comprobación y el motivo revisable, sin divulgar datos de otras entidades. |
| GET | `/v1/me/supports/{case_id}` | Comerciante autorizado. Estado, historial visible y datos de su caso. |
| POST | `/v1/me/supports/{case_id}/confirmation` | Comerciante autorizado. Registra confirmación como evento. |
| POST | `/v1/reports` | Canal ciudadano. Valida el reporte y entrega un acuse; contenido de acceso restringido. |
| GET | `/v1/public/summary` | Agregados por ciudad, tipo y periodo. Incluye procedencia y fecha de corte. |
| GET | `/v1/public/territories` | Indicadores territoriales públicos con fuente, nivel, unidad y periodo. |

## Reglas de frontera

- Revalidar rol, entidad y acceso al recurso en todas las operaciones privadas. El código de caso por sí solo identifica un caso.
- Exigir una referencia externa estable por fila institucional. Los reintentos reproducen el efecto y se distinguen de una corrección autorizada.
- En el piloto, procesar cada registro válido del lote en su propia transacción. Un fallo revierte el registro afectado y el resultado del lote permite identificar qué filas deben reintentarse.
- Validar montos COP como enteros y fechas con zona horaria. Conservar la fecha de ocurrencia y la fecha de registro.
- Aplicar límites de tamaño, frecuencia y filtros al publicar o recibir información. Responder sin devolver el identificador de entrada, el digest, claves ni datos de otros casos.
- Entregar totales agregados que distingan simulaciones de fuentes oficiales y que apliquen la política de supresión. La definición de ventanas, umbrales y códigos de error se acuerda antes de implementar el contrato público.
