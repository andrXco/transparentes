# Contexto del proyecto

[Índice de documentación](README.md) · [Mapa conceptual del equipo](mapas/ideacion/mapa-conceptual.svg)

## El problema

Tras el sismo del 10 de agosto de 2026, comerciantes informales de Pereira, Cali y Manizales perdieron puntos de venta, inventario, clientela e ingresos. El enunciado describe registros municipales dispersos, barreras para acceder a instrumentos orientados a negocios formales y dificultades para saber qué se entregó, cuánto, cuándo, dónde y con qué resultado. La cifra de 7.263 unidades productivas afectadas en Cali incluye negocios formales e informales y corresponde al escenario del reto. [Enunciado oficial](https://hack.usecroma.com/retos/apoyos-que-se-pueden-seguir/md)

**Pregunta del proyecto.** ¿Cómo hacer verificable el recorrido de un apoyo, desde la inscripción hasta su entrega y consulta, protegiendo los datos personales?

**Propuesta.** Conectar registros institucionales mediante importaciones y captura autorizada, conservar la historia del apoyo, advertir coincidencias antes de la entrega y ofrecer dos vistas: seguimiento privado del caso y transparencia pública agregada. Las entidades conservan la responsabilidad de definir elegibilidad, prioridades, montos y pagos.

## Personas y necesidades

| Actor | Necesidad | Interacción prevista |
| --- | --- | --- |
| Comerciante informal afectado | Registrarse desde el celular, consultar el estado y confirmar una entrega declarada. | Web liviana con acceso privado al caso. WhatsApp queda como extensión. |
| Entidad pública o privada que apoya | Cargar registros, consultar alertas y dejar constancia de decisiones, entregas y correcciones. | CSV y captura autorizada con un contrato reutilizable. |
| Ciudadanía, veedurías y familias | Conocer las entregas por territorio y reportar inconsistencias. | Tablero agregado y formulario de reporte con acuse. |
| Operador autorizado | Revisar coincidencias y reportes con trazabilidad y controles de acceso. | Flujos administrativos del prototipo según rol y entidad. |

El beneficiario directo es el comerciante informal afectado, como vendedores ambulantes y estacionarios, tenderos, microcomerciantes y emprendedores informales. El enfoque diferencial considera a mujeres, jóvenes, comunidades étnicas, personas con discapacidad, población rural y personas con menos oportunidades digitales. El prototipo prioriza lenguaje sencillo y baja conectividad. La caracterización se limita a lo necesario y puede publicarse únicamente cuando el agregado protege la identidad.

## Alcance acordado

- **Primer incremento local.** Pereira, código DIVIPOLA `66001`, con dos fuentes institucionales ficticias independientes. El backend opera con fixtures y almacenamiento local.
- **Demo integral.** Añade Cali `76001` y Manizales `17001`, demuestra una coincidencia entre fuentes y ciudades y presenta datos abiertos de datos.gov.co y cifras del DANE claramente atribuidas.
- **Alcance funcional.** Registro, procedencia, alertas de duplicidad, historial, consulta privada, reportes y tablero público. La región y el periodo sirven para contextualizar los agregados.
- **Límite de producto.** El alcance termina en seguimiento y transparencia. Pagos, asignación presupuestal, priorización automática, verificación real de identidad e integraciones institucionales productivas quedan fuera del prototipo.

## Decisiones y pendientes

| Estado | Decisión |
| --- | --- |
| Acordada | Enfoque híbrido, con captura institucional y consolidación sin sustituir los sistemas de origen. |
| Acordada | Monolito modular, arquitectura hexagonal e inyección de dependencias. SQLite para el registro operativo y DuckDB para analítica local. |
| Acordada | HMAC-SHA256 para coincidencias de identidad, SQLite para deduplicidad operativa e historial de eventos desde la versión local. |
| Acordada | Croma y Socrata aportan contexto territorial. MotherDuck puede recibir proyecciones analíticas cuando haya acceso y configuración. |
| Segunda fase | SHA-256 encadenado y checkpoint con custodia independiente. Motor avanzado de anomalías y WhatsApp real quedan como extensiones. |
| Descartada | Blockchain como dependencia del producto y motor de decisión por puntajes para asignar apoyos. |
| Por definir | Nombre del producto, reglas de compatibilidad por programa, autenticación institucional, datasets e indicadores, política de retención, umbral de publicación y custodia del checkpoint. |

El diseño detallado de privacidad, deduplicación y trazabilidad está en la [arquitectura](arquitectura/README.md) y el [modelo de datos](datos/MODELO.md). Los indicadores de contexto y las cifras del escenario cumplen funciones distintas. [Catálogo de fuentes](datos/FUENTES.md)
