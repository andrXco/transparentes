# Modelo de datos y relaciones

[Índice de documentación](../README.md) · [Fuentes y procedencia](FUENTES.md)

El diagrama es lógico. Los nombres, tipos y relaciones orientan el próximo diseño de migraciones.

[Entidad–relación del registro operativo](../mapas/entidad-relacion.puml) · [Clases del dominio](../mapas/clases-dominio.puml) · [Estados del apoyo](../mapas/estados-apoyo.puml)

## Entidades operativas

| Entidad | Campos mínimos propuestos |
| --- | --- |
| `municipality` | `divipola` (PK), nombre. |
| `organization` | ID (PK), nombre, tipo. Puede ser emisor del programa, fuente de un registro o ambos. |
| `program` | ID (PK), organización emisora (FK), nombre y política de compatibilidad por definir. |
| `merchant` | ID interno (PK), digest HMAC, versión de clave y caracterización mínima opcional. El digest y la versión se reservan para comparaciones internas. |
| `merchant_profile` | Comerciante (PK y FK), municipio del piloto opcional y actividad económica opcional de lista cerrada (#67). Solo existe si el titular declaró alguno de los dos campos. No admite datos sensibles. |
| `support` | ID (PK), código de caso, comerciante (FK), programa (FK), municipio del caso (FK), tipo, estado vigente y referencia a resultado cuando exista. |
| `source_record` | ID (PK), organización (FK), comerciante (FK), municipio de origen (FK), apoyo opcional (FK), sistema, ID externo y fecha de ingestión. |
| `support_event` | ID (PK), apoyo (FK), secuencia, tipo, actor y canal, monto COP opcional, fechas de ocurrencia y registro, fuente si aplica y referencia a corrección si existe. En fase de integridad se añaden versión de serialización, hash previo y hash del evento. |
| `duplicate_alert` | ID (PK), apoyo evaluado y apoyo candidato (dos FK a `support`), regla, motivo, estado y resolución. |
| `citizen_report` | ID (PK), apoyo opcional (FK), categoría, descripción, fecha, estado y referencia de acuse. |
| `delivery_evidence` | ID (PK), evento de entrega o corrección (FK a `support_event`), `sha256`, tipo real del archivo (PDF, JPEG o PNG), tamaño en bytes, actor que lo subió y fecha. El archivo vive en el volumen persistente con su `sha256` como nombre, fuera de SQLite. La evidencia no forma parte de `canonical_event_v1` ni de la cadena de hashes. |
| `support_assignment` | Secuencia (PK), apoyo (FK a `support`), funcionario asignado (`actor_id` de la misma organización, o NULL al desasignar), actor que asignó y fecha (#89). Solo inserción: triggers de SQLite rechazan `UPDATE` y `DELETE`. La asignación vigente es la última fila del apoyo. No forma parte de `canonical_event_v1` ni de la cadena de hashes. |

`support` identifica el caso trazable aunque la primera evidencia sea una solicitud o una declaración institucional importada. Solicitudes, aprobaciones y entregas se representan como eventos del caso. Como propuesta inicial, el estado puede avanzar de registrado a revisión, aprobado y entregado, con rechazo cuando lo declare la entidad. Una confirmación del comerciante y un resultado de recuperación se representan por separado. Si se incorporan entregas parciales, su contabilización y representación requieren acordar el contrato.

## Cardinalidades y restricciones

- Cada programa tiene una entidad emisora. Cada apoyo tiene un comerciante, un programa y un municipio del caso. Cada una de esas entidades puede participar en cero o más apoyos en su relación correspondiente.
- Cada registro de origen referencia un comerciante, una organización y un municipio de origen. Puede existir antes de asociarse a un apoyo. Un apoyo puede tener varios registros de procedencia.
- Cada evento pertenece a un apoyo. El alta de un apoyo conserva al menos un evento inicial. La secuencia es única por apoyo.
- Cada comerciante tiene cero o una caracterización mínima.
- Una solicitud ciudadana es un apoyo cuyo registro de origen usa `system = "canal-ciudadano"` y `external_id = case_id`, con la entidad receptora configurada como organización. Cada titular tiene como máximo tres solicitudes ciudadanas abiertas.
- Cada alerta apunta a un apoyo evaluado y un candidato distintos. Un apoyo puede aparecer en varias alertas y en cualquiera de los dos roles.
- Cada reporte puede referenciar un apoyo si se dispone del vínculo autorizado. Un apoyo puede recibir varios reportes.
- Cada evidencia pertenece a un evento `delivered` o `corrected`. Un evento puede tener varias evidencias, y un mismo archivo (`sha256`) se registra una sola vez por evento.
- La clave de idempotencia de origen es organización + sistema + ID externo. El alcance de la identidad por HMAC cruza municipios. Un mismo comerciante puede tener apoyos legítimos de distintos programas.
- La huella y la versión de clave forman una combinación única. La versión corresponde a la clave que produjo la huella.
- Las entregas contabilizadas se derivan de eventos de entrega vigentes, con correcciones aplicadas. La unidad monetaria inicial es COP entero. La fecha de ocurrencia y la de registro se conservan en UTC.

## Proyección analítica

La migración `0004` crea dos tablas reconstruibles en SQLite. Cada actualización publica las celdas y el corte en una sola transacción. Si falla, se conserva la última proyección válida.

| Tabla | Clave | Contenido |
| --- | --- | --- |
| `public_summary_cell` | `municipality`, `period` (mes de entrega), `support_type` | `count` entregas vigentes, `amount_cop` monto total corregido y `merchant_count` comerciantes distintos. Este último conteo es interno y nunca se publica. |
| `public_summary_metadata` | `singleton = 1` | `cutoff_at` en UTC, procedencia `source` y marca de simulación `simulated`. |

SQLite cuenta los comerciantes distintos por celda. DuckDB recibe ese conteo sin identificadores. Al consultar, D6 exige que cada celda alcance ambos mínimos configurados, inicialmente cinco entregas y cinco comerciantes distintos.

El modelo de lectura contiene agregados operativos por municipio, periodo y tipo, junto con snapshots de indicadores territoriales. Cada snapshot conserva código DIVIPOLA cuando corresponde, nivel geográfico (municipio, área metropolitana, jurisdicción de cámara, departamento o país), proveedor, dataset, indicador, periodo con su tipo (anual, censal, trimestral, trimestre móvil o mensual), unidad, corte del proveedor y fecha de consulta. Los datos sintéticos y oficiales conservan su etiqueta de procedencia. El contexto se cruza solo con claves y periodos compatibles. La publicación aplica supresión de celdas pequeñas y permite reconstruir los agregados desde el registro operativo.
