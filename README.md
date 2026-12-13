# Transparentes

Transparentes es una propuesta de trazabilidad para los apoyos de reactivación de comerciantes informales afectados por el sismo en Pereira, Cali y Manizales. Permite que cada comerciante consulte su caso y que la ciudadanía vea qué apoyos se entregaron, cuándo, dónde y por qué monto mediante un tablero agregado.

El proyecto responde a **«Apoyos que se pueden seguir»**, del track Transparencia del GovTech Hackathon 2026. «Cuentas Claras» es el nombre de producto propuesto. [Enunciado oficial del reto](https://hack.usecroma.com/retos/apoyos-que-se-pueden-seguir/md)

## Punto de partida

Este repositorio comienza con la documentación del producto y el diseño técnico. El primer incremento previsto es un backend local para Pereira con dos fuentes institucionales simuladas. La demo del reto incorpora Cali y Manizales con el mismo contrato de ingestión, datos operativos ficticios y contexto estadístico de fuentes abiertas.

![Recorrido de un apoyo desde el registro hasta la consulta y el tablero público](docs/mapas/recorrido-apoyo.svg)

## Documentación

| Si necesitas… | Abre |
| --- | --- |
| Entender el problema, el alcance, los actores y los acuerdos | [Contexto del proyecto](docs/CONTEXTO.md) |
| Ver las prioridades y los criterios de aceptación | [Requisitos y evaluación del reto](docs/producto/REQUISITOS.md) |
| Entender el backend y sus integraciones | [Arquitectura](docs/arquitectura/README.md) y [API propuesta](docs/arquitectura/API.md) |
| Ver las entidades, sus relaciones y las fuentes | [Modelo de datos](docs/datos/MODELO.md) y [catálogo de fuentes](docs/datos/FUENTES.md) |
| Preparar el piloto, las verificaciones y la demo | [Implementación y demo](docs/entrega/MVP.md) |
| Abrir los SVG y los tableros editables | [Mapas y diagramas](docs/mapas/README.md) |

El [índice de documentación](docs/README.md) indica dónde actualizar cada tema cuando cambie el diseño.
