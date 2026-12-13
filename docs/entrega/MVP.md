# Implementación, verificación y demo

[Índice de documentación](../README.md) · [Requisitos](../producto/REQUISITOS.md) · [Recorrido visual](../mapas/recorrido-apoyo.svg)

## Secuencia de implementación

| Etapa | Resultado verificable |
| --- | --- |
| 1. Base local | Contrato OpenAPI, configuración, inyección de dependencias, primera migración, endpoint de salud y fixtures. |
| 2. Pereira de extremo a extremo | Registro ficticio y dos fuentes independientes. Importación reintentable, alerta previa a entrega, historial, consulta privada, reporte y agregación inicial. El flujo se ejecuta sin servicios remotos. |
| 3. Contexto real | Un dataset de datos.gov.co y una cifra DANE identificados y verificados. Guardar snapshots con corte, geografía y procedencia. |
| 4. Transparencia | Tablero con agregados DuckDB, supresión de grupos pequeños, prueba en web liviana y adaptador MotherDuck si se habilita la cuenta. |
| 5. Demo de tres ciudades | Incorporar fixtures de Cali y Manizales, comprobar el cruce intermunicipal y mostrar un caso compatible que pasa la revisión. |
| 6. Integridad y extensiones | Implementar hash encadenado y verificación contra checkpoint independiente cuando esté definido. Evaluar luego detección avanzada de anomalías y WhatsApp real. |

## Configuración prevista

| Ajuste | Valor inicial o uso |
| --- | --- |
| `APP_ENV`, `DATABASE_URL` | `local`, `sqlite:///./data/app.db` |
| `ANALYTICS_BACKEND`, `DUCKDB_PATH` | `duckdb`, `./data/analytics.duckdb` |
| `TERRITORY_PROVIDER`, `OPEN_DATA_PROVIDER` | `fixture` para ejecutar el piloto local |
| `IDENTITY_HMAC_KEY` | Clave aleatoria local de 32 bytes, requerida para registrar identidades. |
| `CROMA_API_KEY`, `MOTHERDUCK_TOKEN`, `MOTHERDUCK_DATABASE` | Variables de integración opcional. Usar la base `cuentas_claras` como nombre de configuración inicial si se activa MotherDuck. |

El entorno local usa SQLite, DuckDB y fixtures para trabajar sin contratar servicios externos. Las condiciones de los beneficios, cuota y cuenta de Croma o MotherDuck se confirman al activar cada servicio. Para desplegar SQLite, usar almacenamiento persistente. Si se requieren varios escritores o réplicas, evaluar PostgreSQL y probar concurrencia. [Evento GovTech](https://hack.usecroma.com/) · [Precios de MotherDuck](https://motherduck.com/product/pricing/)

## Verificación pendiente

- [ ] Importar dos fuentes de Pereira y los registros de Cali y Manizales con el mismo esquema.
- [ ] Reintentar un lote y verificar que los eventos permanecen únicos. Provocar una falla transaccional y comprobar el rollback.
- [ ] Confirmar la coincidencia intermunicipal y revisar un apoyo legítimamente compatible.
- [ ] Registrar una entrega, corregir un dato con un evento y conservar el historial completo.
- [ ] Consultar el caso propio y rechazar acceso a un caso ajeno en las vistas privada e institucional.
- [ ] Confirmar recepción de un reporte ciudadano y comprobar que el contenido permanece bajo acceso autorizado.
- [ ] Reconciliar entregas y tablero. Verificar supresión de celdas pequeñas y combinaciones de filtros.
- [ ] Simular caída de un proveedor y comprobar la indicación de procedencia y fecha de corte.
- [ ] Probar pantalla pequeña, baja conectividad, lenguaje claro y navegación básica.
- [ ] Revisar fixtures, logs, vistas públicas y demo para comprobar la ausencia de datos personales reales y secretos.
- [ ] En fase de integridad, modificar un evento de prueba y verificar la detección contra una referencia independiente.

## Guion de 90 segundos

| Tiempo | Mostrar |
| --- | --- |
| 0–15 s | Una comerciante informal en Pereira y los registros dispersos que hacen difícil conocer su apoyo. |
| 15–30 s | Registro con datos ficticios y acceso al código del caso en un teléfono. |
| 30–45 s | Importación de fuentes de las tres ciudades y alerta revisable ante una coincidencia. |
| 45–60 s | La entidad declara la entrega y la comerciante consulta su estado. |
| 60–75 s | Tablero agregado con corte, contexto oficial identificado y acuse de un reporte ciudadano. |
| 75–90 s | Resultado del escenario de prueba, privacidad y cierre. |

El reto pide un video con pitch y demo, idealmente de 1 a 1,5 minutos, y una publicación en LinkedIn o X. El repositorio y los documentos de apoyo son opcionales para la entrega del evento. [Entregables oficiales](https://hack.usecroma.com/retos/apoyos-que-se-pueden-seguir/md)
