# Requisitos y evaluación

[Índice de documentación](../README.md) · [Recorrido visual](../mapas/recorrido-apoyo.svg)

## Criterios oficiales

| Criterio | Peso | Evidencia esperada |
| --- | ---: | --- |
| Impacto público | 30 % | Identificar a un comerciante informal antes excluido y seguir su caso de principio a fin. |
| Solución técnica | 25 % | Cruzar fuentes de Pereira, Cali y Manizales, detectar duplicidades, publicar de forma agregada o anonimizada y usar datos.gov.co y cifras del DANE. |
| Innovación | 20 % | Llegar a comerciantes por canales que puedan usar y abrir información a la ciudadanía. WhatsApp es un ejemplo del reto. |
| Viabilidad | 15 % | Usar un celular de gama baja con conectividad limitada, ofrecer una experiencia sencilla y trabajar sin datos personales reales. |
| Pitch | 10 % | Mostrar la historia de un comerciante y el recorrido completo del apoyo. |

Cada criterio se califica de 1 a 5. El enunciado propone medir comerciantes identificados y caracterizados en el registro interoperable y apoyos entregados consultables públicamente. Las metas numéricas quedan por acordar con la entidad. [Markdown oficial](https://hack.usecroma.com/retos/apoyos-que-se-pueden-seguir/md)

## Criterios de aceptación del equipo

| ID | Capacidad de la demo | Verificación prevista |
| --- | --- | --- |
| RF01 | Registro accesible | Un comerciante ficticio inicia un caso sin registro mercantil ni cuenta bancaria. |
| RF02 | Registro interoperable | Tres ciudades usan el mismo esquema y cada fila aceptada conserva organización, sistema, referencia externa y municipio. |
| RF03 | Duplicidad | Un duplicado sembrado entre dos fuentes genera una alerta previa a la entrega. Un apoyo compatible sigue su curso después de revisión. |
| RF04–05 | Seguimiento de solicitudes, entregas y correcciones | El historial permite seguir fechas, tipo de apoyo, monto cuando corresponda, procedencia, ciudad y resultado o estado pendiente. Una corrección se agrega al historial. |
| RF06 | Consulta privada | El titular autorizado ve el estado de su caso. Una credencial ajena o un código sin autorización quedan rechazados. |
| RF07 | Tablero público | Totales por ciudad, tipo y periodo reconciliables con el registro, sin casos individuales. Una solicitud o aprobación aún pendiente queda por fuera del total entregado. |
| RF08 | Reporte ciudadano | Una persona puede reportar una irregularidad y recibe un acuse privado. El contenido del reporte queda para revisión autorizada. |
| RF09 | Datos abiertos | La demo identifica un dataset de datos.gov.co y una cifra DANE con fuente, unidad, nivel geográfico, periodo y fecha de corte. |

Controles transversales del prototipo: datos operativos ficticios, rutas aisladas por rol y entidad, etiquetas de procedencia, protección contra reidentificación, lenguaje sencillo y prueba con pantalla pequeña y red limitada. Las referencias normativas de privacidad y transparencia corresponden al enunciado del reto. [Restricciones oficiales](https://hack.usecroma.com/retos/apoyos-que-se-pueden-seguir/md)

## Métricas que puede mostrar el equipo

- **Registro consolidado.** Comerciantes distintos en los datos de la demo, con desglose territorial donde las reglas de privacidad lo permitan.
- **Apoyos consultables.** Número de apoyos entregados incluidos en agregados públicos, con periodo de corte y reglas de contabilización.
- **Calidad de la demo.** Proporción de casos con historial completo, coincidencias sembradas detectadas y tiempo y pasos de consulta privada.

Una demo con datos sintéticos mide el funcionamiento del flujo. Las líneas base y metas de impacto real corresponden a una futura validación con las entidades. El orden de implementación y el pitch están en [MVP y demo](../entrega/MVP.md).
