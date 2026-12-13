# Implementación, verificación y demo

[Índice de documentación](../README.md) · [Requisitos](../producto/REQUISITOS.md) · [Recorrido visual](../mapas/recorrido-apoyo.puml) · [Fase inicial de Pereira](LOCAL.md)

El desarrollo comienza con un entorno común en Docker Compose y el piloto relacional de Pereira en SQLite. WhatsApp se integra en la última fase. Las fases intermedias proponen cómo completar el recorrido del apoyo y el alcance de tres ciudades que pide el reto.

## Secuencia de implementación

| Fase | Resultado verificable |
| --- | --- |
| 1. Entorno común y base relacional de Pereira | Docker Compose inicia la API y aplica las migraciones. El piloto carga registros ficticios de Pereira con procedencia identificada. [Arranque local](LOCAL.md) |
| 2. Flujo de apoyos en Pereira | Un caso de prueba pasa por registro, revisión de posibles duplicidades, entrega e historial. El comerciante puede consultar su estado por el canal inicial. |
| 3. Cruce entre tres ciudades | Se incorporan las fuentes simuladas de Cali y Manizales y se comprueba una posible duplicidad entre ciudades. |
| 4. Tablero público y demo | Se publican las entregas agregadas y se identifica el contexto de datos.gov.co y DANE. Se incluye el reporte ciudadano si hay tiempo. |
| 5. WhatsApp | Se integra WhatsApp como canal ciudadano sobre el flujo de consulta de estado ya validado. Queda por definir si el canal también recibirá reportes. |

## Verificación pendiente

- [ ] Arrancar desde una copia limpia con Docker Compose y comprobar que el volumen conserva los datos al recrear el contenedor.
- [ ] Cargar y consultar en SQLite datos ficticios de Pereira con municipio y fuente identificados.
- [ ] Importar dos fuentes de Pereira y los registros de Cali y Manizales con el mismo esquema.
- [ ] Reintentar un lote y verificar que los eventos permanecen únicos. Provocar una falla transaccional y comprobar el rollback.
- [ ] Confirmar la coincidencia intermunicipal y revisar un apoyo legítimamente compatible.
- [ ] Registrar una entrega, corregir un dato con un evento y conservar el historial completo.
- [ ] Consultar el caso propio y rechazar acceso a un caso ajeno en las vistas privada e institucional.
- [ ] Si se incluye el reporte ciudadano, confirmar la recepción y comprobar que el contenido permanece bajo acceso autorizado.
- [ ] Reconciliar entregas y tablero. Verificar supresión de celdas pequeñas y combinaciones de filtros.
- [ ] Simular caída de un proveedor y comprobar la indicación de procedencia y fecha de corte.
- [ ] Probar pantalla pequeña, baja conectividad, lenguaje claro y navegación básica.
- [ ] Revisar fixtures, logs, vistas públicas y demo para comprobar la ausencia de datos personales reales y secretos.
- [ ] Si se incluye verificación de integridad, modificar un evento de prueba y comprobar la detección contra una referencia independiente.
- [ ] En la última fase, comprobar que la consulta por WhatsApp devuelve el estado del caso autorizado.

## Guion de 90 segundos

| Tiempo | Mostrar |
| --- | --- |
| 0–15 s | Una comerciante informal en Pereira y los registros dispersos que hacen difícil conocer su apoyo. |
| 15–30 s | Registro con datos ficticios y acceso al código del caso en un teléfono. |
| 30–45 s | Importación de fuentes de las tres ciudades y alerta revisable ante una coincidencia. |
| 45–60 s | La comerciante consulta su estado. La demo muestra qué evidencia existe de la entrega. |
| 60–75 s | Tablero agregado con corte y contexto oficial identificado. Si se implementó el reporte ciudadano, mostrar cómo enviarlo. |
| 75–90 s | Mostrar qué se sabe del resultado del apoyo y cerrar la historia de la comerciante. |

El reto pide un video con pitch y demo, idealmente de 1 a 1,5 minutos, y una publicación en LinkedIn o X. El repositorio y los documentos de apoyo son opcionales para la entrega del evento. [Entregables oficiales](https://hack.usecroma.com/retos/apoyos-que-se-pueden-seguir/md)
