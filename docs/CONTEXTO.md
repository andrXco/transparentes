# Contexto del proyecto

[Índice de documentación](README.md) · [Mapa conceptual del equipo](mapas/ideacion/mapa-conceptual.puml)

## El problema

Tras el sismo del 10 de agosto de 2026, comerciantes informales de Pereira, Cali y Manizales perdieron puntos de venta, inventario, clientela e ingresos. El enunciado describe registros municipales dispersos, barreras para acceder a instrumentos orientados a negocios formales y dificultades para saber qué se entregó, cuánto, cuándo, dónde y con qué resultado. La cifra de 7.263 unidades productivas afectadas en Cali incluye negocios formales e informales y corresponde al escenario del reto. [Enunciado oficial](https://hack.usecroma.com/retos/apoyos-que-se-pueden-seguir/md)

**Pregunta del proyecto.** ¿Cómo hacer verificable el recorrido de un apoyo desde la inscripción hasta la entrega y dar a conocer su resultado, protegiendo los datos personales?

## Personas y necesidades

| Actor | Necesidad |
| --- | --- |
| Comerciante informal afectado | Registrarse desde el celular y consultar el estado de su propio caso. |
| Entidad pública o privada que apoya | Aportar registros con procedencia, revisar posibles duplicidades y documentar entregas. |
| Ciudadanía, veedurías y familias | Conocer las entregas por territorio y reportar inconsistencias. |

El beneficiario directo es el comerciante informal afectado, como vendedores ambulantes y estacionarios, tenderos, microcomerciantes y emprendedores informales. El enfoque diferencial considera a mujeres, jóvenes, comunidades étnicas, personas con discapacidad, población rural y personas con menos oportunidades digitales. El prototipo prioriza lenguaje sencillo y baja conectividad. La caracterización se limita a lo necesario y puede publicarse únicamente cuando el agregado protege la identidad.

## Alcance y fases

El reto abarca Manizales, Pereira y Cali. Los [requisitos de producto](producto/REQUISITOS.md) recogen el recorrido, las prioridades propuestas y las preguntas sobre el canal, el cruce de las fuentes y la verificación de la entrega y del resultado. Las entidades conservan la responsabilidad de definir elegibilidad, prioridades, montos y pagos.

La primera fase prepara el entorno común en Docker y el registro operativo de Pereira en una base relacional SQLite. El resto del flujo se desarrolla por fases y la integración de WhatsApp cierra el plan. [Fase inicial de Pereira](entrega/LOCAL.md) · [Plan por fases](entrega/MVP.md)
