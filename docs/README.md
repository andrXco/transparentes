# Documentación de Transparentes

[Volver al inicio](../README.md)

[Project guide and requirements matrix](PROJECT_GUIDE.md) · [Cryptographic integrity and verification](arquitectura/INTEGRITY.md)

| Tema | Documento de referencia | Actualizar cuando cambie… |
| --- | --- | --- |
| Producto | [Contexto](CONTEXTO.md) y [requisitos](producto/REQUISITOS.md) | El alcance, los perfiles o la evidencia necesaria para cumplir el reto. |
| Backend | [Arquitectura](arquitectura/README.md) y [API](arquitectura/API.md) | Un límite de módulo, puerto, integración o contrato HTTP. |
| Datos | [Modelo](datos/MODELO.md) y [fuentes](datos/FUENTES.md) | Una entidad, relación, regla de identidad, origen o criterio de publicación. |
| Entrega | [Fase inicial de Pereira](entrega/LOCAL.md), [guion de aceptación](entrega/ACEPTACION.md), [proyección pública](entrega/ANALITICA.md) y [MVP y demo](entrega/MVP.md) | El entorno, la secuencia de implementación, una prueba o la preparación del pitch. |
| Visuales | [Fuentes PlantUML](mapas/README.md) | El texto de referencia del diagrama. Cada fuente se enlaza con su documento. |

## Cómo mantenerla

1. Actualiza el documento de referencia en el mismo cambio que modifica el alcance, el contrato o el modelo.
2. Actualiza las fuentes `.puml` que enlaza el documento y comprueba su renderizado en local.
3. Cambia el estado de una decisión cuando se acuerde e indica en la documentación dónde puede comprobarse una capacidad ya implementada.

Los [requisitos de producto](producto/REQUISITOS.md) recogen las prioridades del mapa y el [plan de entrega](entrega/MVP.md) organiza la implementación por fases. La arquitectura y el modelo de datos conservan el diseño técnico previo como referencia. [Enunciado oficial](https://hack.usecroma.com/retos/apoyos-que-se-pueden-seguir) · [Índice de mapas](mapas/README.md)
