# Arquitectura del backend

[Cryptographic integrity and verification](INTEGRITY.md)

[Índice de documentación](../README.md) · [Componentes](../mapas/arquitectura-backend.puml) · [Clases](../mapas/clases-dominio.puml) · [API](API.md)

**Estado** · El piloto local empieza con FastAPI y SQLite en Docker Compose. Las capas y módulos describen cómo se incorporarán el registro operativo y la proyección. [Arranque local](../entrega/LOCAL.md)

## Capas y dependencias

El backend se diseña como un monolito modular con puertos y adaptadores. Los casos de uso coordinan el flujo y las transacciones. El punto de composición inyecta adaptadores al iniciar la aplicación. Las dependencias del código apuntan al dominio y a los contratos de aplicación.

| Capa | Responsabilidad | Componentes previstos |
| --- | --- | --- |
| Adaptadores de entrada | Autenticar, traducir HTTP, formularios y CSV a comandos, y devolver respuestas. | Routers FastAPI, esquemas Pydantic, lector CSV, comandos de sincronización. |
| Aplicación | Coordinar permisos, reglas, repositorios, transacciones y respuestas. | Casos de uso y puertos con `Protocol`. Inyección por constructor. |
| Dominio | Representar apoyos, identidad, eventos y reglas de transición y coincidencia. | Python, independiente de frameworks y proveedores. |
| Adaptadores de salida | Implementar persistencia, criptografía, proveedores de datos y proyecciones. | SQLite/SQLAlchemy, HTTP Croma/Socrata, DuckDB/MotherDuck, HMAC/SHA-256. |
| Composición | Cargar configuración y ensamblar clientes, repositorios y casos de uso. | `bootstrap.py`, `config.py` y dependencias HTTP de FastAPI. |

## Módulos

| Módulo | Primera entrega | Responsabilidad |
| --- | --- | --- |
| Identity | Pereira local | Normalizar el identificador ficticio, producir HMAC y resolver una identidad estable. |
| Ingestion | Pereira local | Validar, adaptar y deduplicar por registro de origen, conservando procedencia. |
| Supports | Pereira local | Registrar solicitudes, declaraciones, entregas, correcciones y confirmaciones. |
| Duplicates | Pereira local | Buscar coincidencias en el registro operativo y derivar a revisión. |
| Transparency | Pereira local y demo | Consulta privada, reportes y vistas públicas agregadas. |
| Territory | Datos abiertos en la demo | Consultar y normalizar indicadores con metadatos y snapshots. |
| Analytics | DuckDB local primero | Consolidar proyecciones; habilitar MotherDuck por configuración. |
| Integrity | Historial desde el piloto; cadena después | Eventos append-only, hash encadenado y futuro checkpoint independiente. |
| Anomalies | Posterior al MVP | Analítica de patrones y señales explicables para revisión. |

## Puertos y consistencia

- `MerchantRepository`, `SupportRepository`, `EventRepository` y `ReportRepository` abstraen la persistencia operativa. `UnitOfWork` delimita el commit y el rollback de las escrituras relacionadas.
- `IdentityHasher` recibe el identificador normalizado y devuelve un HMAC versionado. `EventHasher` y `CheckpointStore` corresponden a la etapa de integridad.
- `TerritoryProvider` obtiene indicadores por municipio y periodo. `OpenDataProvider` obtiene datasets de datos.gov.co. Ambos admiten fixtures para desarrollo local.
- `AnalyticsGateway` actualiza y consulta proyecciones reconstruibles. Un fallo analítico deja pendiente la sincronización y permite conservar la última fecha de corte visible. La escritura operativa sigue usando SQLite.

Usar una sesión SQLite por unidad de trabajo y clientes HTTP gestionados por el ciclo de vida de la aplicación. Para la confirmación de una entrega, la revisión de duplicidad y la escritura de la transición tienen que observar un estado operativo coherente. Un reintento de importación no debe crear eventos adicionales.

## Ingestión y publicación

1. **Operación.** La entidad autorizada envía un CSV, un formulario o un comando HTTP. El adaptador traduce la entrada, aplicación valida el contrato y la identidad se normaliza para calcular el HMAC en memoria. Se identifica el registro de origen, se evalúa la política de coincidencias y se guardan apoyo, historial y alerta en SQLite según corresponda.
2. **Contexto territorial.** Un comando periódico consulta Croma y Socrata mediante puertos, valida el esquema y registra un snapshot trazable. Cada indicador lleva fuente, serie, periodo, unidad, nivel geográfico y fecha de consulta.
3. **Transparencia.** Un proceso por lotes proyecta entregas y contexto compatible hacia DuckDB. MotherDuck puede servir la proyección agregada en la nube. El cruce territorial usa DIVIPOLA y periodos compatibles. El tablero lee la proyección con fecha de corte y la consulta privada lee el registro operativo autorizado.

[Flujos de datos](../mapas/flujos-de-datos.puml) · [Secuencia de ingestión y duplicidad](../mapas/secuencia-ingesta.puml)

## Identidad, evidencia e integridad

- **Coincidencia de identidad.** Normalizar el identificador ficticio con país y tipo de documento, aplicar HMAC-SHA256 con una clave aleatoria común a las fuentes que deban cruzarse y guardar la versión. Conservar el identificador de entrada solo durante el procesamiento. Mantener clave y digest fuera de las vistas públicas, de los logs y de MotherDuck. La rotación exige plan de migración.
- **Posible duplicidad de apoyo.** El HMAC ayuda a encontrar a la misma persona en distintas fuentes. El programa, tipo y ventana temporal determinan qué apoyos requieren revisión humana. La alerta registra el motivo y la resolución. La comprobación previa a una entrega usa todas las fuentes operativas incorporadas.
- **Evidencia de entrega.** Una declaración de la entidad y una confirmación del comerciante son eventos distintos. La validación criptográfica se muestra como evidencia de consistencia de la bitácora. El resultado de reactivación se registra por separado cuando esté disponible.
- **Integridad por fases.** Desde la primera versión, las correcciones crean eventos con actor, motivo y referencia. La fase de cadena calcula SHA-256 sobre representación canónica y versionada, secuencia, contenido protegido y hash anterior. Se escribe evento y cabeza de cadena en la misma transacción que la transición. Para verificar frente a una reescritura del historial se compara con un checkpoint autenticado y custodiado con permisos independientes. La frecuencia, custodia y eventual publicación de snapshots son decisiones pendientes.
- **Privacidad.** Un HMAC produce un identificador seudónimo. El acceso privado requiere autenticación o código de caso más secreto de consulta. El tablero publica agregados con umbral de grupos y filtros revisados contra reidentificación. Los reportes se mantienen bajo acceso autorizado.

## Estructura prevista

```text
backend/
  app/
    domain/
    application/
      ports.py
      use_cases/
    adapters/
      inbound/
        http/
        csv_import.py
      outbound/
        persistence/
        providers/
        analytics/
        crypto/
        anchoring/
    bootstrap.py
    config.py
    main.py
  migrations/
  fixtures/
    pereira/
    cali/
    manizales/
  tests/
    unit/
    integration/
    contract/
  .env.example
  pyproject.toml
```

El stack de esta propuesta incluía FastAPI, Pydantic, SQLAlchemy, Alembic, httpx, DuckDB y pytest, con criptografía estándar de Python. El [despliegue del diseño previo](../mapas/despliegue-local.puml) muestra el proceso, el almacenamiento en disco y los fixtures.
