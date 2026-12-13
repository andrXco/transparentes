# Requisitos de producto y evaluación

[Índice de documentación](../README.md) · [Contexto del proyecto](../CONTEXTO.md)

**Estado** · El equipo definió el primer y el último paso de implementación. El mapa guía las prioridades de producto y el enunciado del reto fija las condiciones y la evaluación. [Mapa de ideación](../mapas/ideacion/mapa-conceptual.puml) · [Enunciado oficial](https://hack.usecroma.com/retos/apoyos-que-se-pueden-seguir)

## Problema y población

¿Cómo hacer más transparente y verificable la entrega de apoyos para reactivar la economía informal en Manizales, Pereira y Cali tras el sismo? El mapa identifica registros fragmentados, ayudas mal repartidas, poca trazabilidad, barreras digitales e instrumentos pensados para negocios formales. La solución debe permitir saber qué apoyo se entregó, cuánto, cuándo, dónde y qué resultado se conoce, con protección de la identidad de quienes lo recibieron.

La población principal son vendedores ambulantes y estacionarios, tenderos, microcomerciantes y otros emprendedores informales afectados. El diseño debe considerar a mujeres, jóvenes, comunidades étnicas, personas con discapacidad, población rural y personas con menos acceso a tecnología. Las familias también se benefician del seguimiento y la ciudadanía necesita información para fiscalizar y reportar irregularidades.

## Capacidades y evidencia esperada

| ID | Requisito | Cómo comprobarlo en una propuesta o demo |
| --- | --- | --- |
| RF01 | Registro accesible del comerciante informal | Una persona ficticia afectada que estaba fuera de los registros formales puede iniciar su solicitud desde un celular de gama baja. |
| RF02 | Registro único con trazabilidad | Se pueden cruzar registros de Manizales, Pereira y Cali y de distintas fuentes de ayuda, conservando la procedencia de cada apoyo. |
| RF03 | Detección previa de posibles duplicidades | Una misma ayuda registrada en dos fuentes puede identificarse como posible duplicado antes de entregarla. Se puede distinguir de apoyos diferentes que correspondan a la misma persona. |
| RF04 | Seguimiento del apoyo de principio a fin | Un caso de prueba muestra qué ha ocurrido desde la inscripción hasta la entrega y permite distinguir una solicitud en trámite, una aprobada y una entrega registrada. |
| RF05 | Evidencia de entrega y resultado del apoyo | En el historial se puede comprobar qué se entregó, el monto cuando aplique, la fecha, el lugar, la fuente y la evidencia disponible. Se puede consultar el resultado cuando se conozca y reconocer cuándo sigue pendiente. |
| RF06 | Consulta del estado por el comerciante | El titular puede saber en qué va su propia solicitud mediante un canal sencillo, con acceso protegido a su caso. |
| RF07 | Tablero público de seguimiento | La ciudadanía puede consultar qué se entregó, cuánto, cuándo y dónde, por ciudad y periodo, mediante datos agregados o anonimizados. Las solicitudes pendientes quedan fuera de las cifras de entrega. |
| RF08 | Reporte ciudadano de irregularidades | Una persona puede informar una posible inconsistencia mediante un canal sencillo que protege sus datos y el contenido del reporte. |
| RF09 | Uso de datos abiertos con procedencia | La propuesta usa datos de datos.gov.co y cifras del DANE, indicando qué información aporta cada fuente y a qué periodo y territorio corresponde. |

## Acceso, privacidad y disponibilidad de datos

| ID | Requisito | Cómo comprobarlo en la demo |
| --- | --- | --- |
| RNF01 | Acceso desde equipos de gama baja y con conectividad limitada | Probar el registro, la consulta privada y el acceso a la información pública con un celular de gama baja y una conexión limitada. |
| RNF02 | Facilidad de uso para personas con pocas habilidades digitales | Probar que se entienden las instrucciones, cómo consultar una solicitud y qué significa su estado. Incluir las barreras del enfoque diferencial al evaluar el canal. |
| RNF03 | Protección de la identidad de beneficiarios y afectados | Usar datos operativos ficticios o muestras anonimizadas provistas para el reto. Verificar que la información pública agregada o anonimizada protege la identidad de las personas. |

Para el evento, las fuentes de las alcaldías, el Gobierno nacional y el sector privado son referencias. El escenario puede representarlas con datos simulados de procedencia identificada. Datos.gov.co y DANE aportan datos abiertos que deben identificarse como tales. Las Leyes 1581 de 2012 y 1712 de 2014 figuran en el enunciado como referencias de privacidad y transparencia. [Datos e integraciones](https://hack.usecroma.com/retos/apoyos-que-se-pueden-seguir#tecnica) · [Restricciones del reto](https://hack.usecroma.com/retos/apoyos-que-se-pueden-seguir#viabilidad)

## Priorización propuesta en el mapa

| Prioridad | Qué mostrar |
| --- | --- |
| P0 | Registro único de las tres ciudades y detección de posibles duplicidades antes de la entrega (RF01–RF03). |
| P0 | Historial trazable del apoyo, evidencia de entrega y consulta del estado (RF04–RF06). |
| P0 | Tablero público agregado y un canal accesible para el comerciante (RF06–RF07, RNF01–RNF03). |
| P1 | Reporte de irregularidades (RF08). Forma parte del recorrido oficial. El mapa propone incluirlo en la demo si el tiempo alcanza. |
| P1 | Evaluar hashes si aportan una forma comprobable de verificar la integridad del historial. |

El uso de datos.gov.co y DANE se evalúa en la solución técnica del reto (RF09). La priorización final del MVP queda por acordar al comparar las propuestas. [Mapa comparado](../mapas/ideacion/mapa-comparado.puml) · [Recorrido y evaluación técnica](https://hack.usecroma.com/retos/apoyos-que-se-pueden-seguir#tecnica)

## Orden de implementación

La primera fase prepara Docker Compose y una base relacional SQLite para el piloto de Pereira con registros ficticios. Las fases siguientes validan el flujo de apoyos en Pereira, amplían el registro a Cali y Manizales y preparan el tablero público. WhatsApp se integra en la última fase, cuando el flujo de consulta de estado ya esté validado. [Plan de implementación](../entrega/MVP.md#secuencia-de-implementación)

## Decisiones pendientes

- **Cruce de fuentes y duplicidades.** Cómo reconocer un caso entre ciudades y fuentes, qué constituye un duplicado y cómo revisar apoyos compatibles.
- **Entrega y resultado.** Qué evidencia permite verificar la entrega, quién la puede aportar y cómo se define y comprueba el resultado de reactivación.
- **Canal y acceso.** Definir el canal inicial de consulta, cómo se protege el acceso al caso y cómo se recibe un reporte. Precisar el alcance del canal de WhatsApp para la última fase.
- **Publicación y datos.** Elegir las fuentes y conjuntos de datos concretos, los niveles de agregación y la información que se puede publicar con seguridad.
- **Diseño y alcance.** Precisar el modelo de Pereira, el alcance de las fases intermedias, los mecanismos de integridad y la plataforma de despliegue después de validar la demo.

## Evaluación del reto

| Criterio | Peso | Evidencia esperada |
| --- | ---: | --- |
| Impacto público | 30 % | Un comerciante informal antes excluido queda registrado y puede seguir su apoyo de principio a fin. |
| Solución técnica | 25 % | Cruce de fuentes de las tres ciudades, detección de duplicidades, publicación protegida y uso de datos.gov.co y DANE. |
| Innovación | 20 % | Acceso por canales que los comerciantes ya pueden usar e información abierta a la ciudadanía. |
| Viabilidad | 15 % | Uso sencillo en celulares de gama baja con conectividad limitada y con datos de prueba que protegen la identidad. |
| Pitch | 10 % | La historia de un comerciante conecta el registro, la entrega, la consulta de estado y su reflejo en el tablero. |

Cada criterio se califica de 1 a 5. Las métricas oficiales son los comerciantes informales identificados y caracterizados en un registro único y los apoyos entregados que pueden consultarse públicamente. Las metas numéricas quedan por acordar con la entidad. En la demo se pueden medir la cobertura del historial, las coincidencias de prueba detectadas y el tiempo y los pasos de consulta. Son medidas del prototipo con datos de prueba. [Rúbrica y métricas oficiales](https://hack.usecroma.com/retos/apoyos-que-se-pueden-seguir#impacto)

La entrega del evento incluye un video con pitch y demo, idealmente de 1 a 1,5 minutos, y una publicación en LinkedIn o X. El repositorio y los documentos de apoyo son opcionales. [Entregables oficiales](https://hack.usecroma.com/retos/apoyos-que-se-pueden-seguir#pitch)
