# Matriz de integración del frontend (D7)

Base: código de Figma Make importado en `frontend/` (React 19, TypeScript, Vite y Tailwind v4). Se conservan las diez pantallas, sus estilos y sus recursos. Las capturas de referencia de cada vista (escritorio, móvil y compuesta) están en [`vistas/`](vistas/) y sirven para las pruebas responsive de #13.

**Reglas (D7, aprobada por @andrXco el 2026-12-13):**
- FastAPI sirve el bundle compilado en el mismo origen que la API.
- La credencial del titular y la institucional van en `sessionStorage`, con CSP estricta, y se borran al cerrar sesión.
- El bundle no contiene documentos, HMAC ni claves.
- Las reglas de negocio, identidad, criptografía, conciliación y privacidad son solo del backend.
- Ninguna operación sin implementar se simula: hasta que su issue esté integrada, la vista muestra que no está disponible.

Columna **Estado:** ✅ implementada en `main` (verificada en el código, no solo en `openapi.yaml`) · 🔧 brecha con issue.

| # | Pantalla | Operación | Endpoint | Permiso | Requisitos | Estado |
|---|---|---|---|---|---|---|
| 01 | Inicio | Consultar el estado con caso, documento y credencial | `POST /v1/me/supports/{case_id}/lookup` | Titular (D5) | RF06 | ✅ |
| 01 | Inicio | Resumen público | `GET /v1/public/summary` | Público | RF07 | ✅ |
| 02 | Solicitud | Registro con caracterización mínima | `POST /v1/merchants` | Público, sin sesión | RF01, RF02 | ✅ registro · 🔧 caracterización #67 |
| 02 | Solicitud | Crear la solicitud de apoyo | `POST /v1/me/supports` | Titular | RF01, RF04 | 🔧 #67 |
| 03 | Solicitud recibida | Mostrar el `case_id` y los siguientes pasos | Respuesta de la pantalla 02 | Titular | RF04, RNF02 | 🔧 #67 |
| 04 | Pasaporte | Canjear el código de registro asistido | `POST /v1/merchants/claim` | Titular con código (D5) | RF06 | ✅ |
| 04 | Pasaporte | Historial del caso | `GET /v1/me/supports/{case_id}` | Titular | RF04, RF05 | ✅ |
| 04 | Pasaporte | Confirmar la recepción | `POST /v1/me/supports/{case_id}/confirmation` | Titular | RF05 | ✅ |
| 04 | Pasaporte | Acta de entrega | Se genera en el cliente con el historial de la fila anterior | Titular | RF05 | ✅ (sin endpoint nuevo) |
| 05 | Observatorio | Cifras por ciudad, periodo y tipo | `GET /v1/public/summary` | Público | RF07, RNF03 | ✅ |
| 05 | Observatorio | Contexto territorial oficial | `GET /v1/public/territories` | Público | RF09 | ✅ (tres ciudades, #59) |
| 06 | Reporte ciudadano | Enviar el reporte y recibir acuse | `POST /v1/reports` | Público | RF08 | 🔧 #68 (está en el contrato, pero no implementado) |
| 07 | Acceso institucional | Validar la credencial institucional | `GET /v1/supports?limit=1` | Entidad | RNF03 | 🔧 #65 |
| 08 | Registro institucional | Bandeja con filtros (ciudad, estado, alerta) | `GET /v1/supports` | Entidad dueña | RF02, RF03 | 🔧 #65 |
| 08 | Registro institucional | Carga de registros | `POST /v1/imports` | Entidad | RF02 | ✅ |
| 09 | Revisión de caso | Detalle con eventos y alertas | `GET /v1/supports/{id}` | Entidad dueña | RF03, RF04 | 🔧 #65 |
| 09 | Revisión de caso | Comprobar duplicidades | `POST /v1/supports/{id}/duplicate-check` | Entidad dueña | RF03 | ✅ |
| 09 | Revisión de caso | Resolver una alerta (D1) | `POST /v1/supports/{id}/duplicate-alerts/{alert_id}/resolution` | Entidad dueña | RF03 | 🔧 #66 |
| 09 | Revisión de caso | Revisión, aprobación o rechazo | `POST /v1/supports/{id}/events` | Entidad dueña | RF04 | ✅ |
| 09 | Revisión de caso | Emitir el código de registro asistido | `POST /v1/supports/{case_id}/merchant-claim` | Entidad dueña (D5) | RF06 | ✅ |
| 09, 10 | Revisión y entrega | Estado de integridad | `GET /v1/integrity` | Entidad | RF05 | 🔧 #69 |
| 10 | Registro de entrega | Entrega, corrección o resultado | `POST /v1/supports/{id}/events` | Entidad dueña | RF05 | ✅ |

**Infraestructura común:** el servicio estático de FastAPI, la CSP, el API Client tipado generado desde `openapi.yaml` y la sesión en `sessionStorage` son la issue #70. Estado: el montaje en el mismo origen, la CSP, el cliente tipado (`frontend/src/api/`) y la sesión en `sessionStorage` están implementados. La pantalla 07 guarda la credencial sin valor precargado, y su validación contra la API queda en #65.

**Observatorio (#25):** las pantallas 05 y el bloque «Tres ciudades, un avance visible» de 01 usan `GET /v1/public/summary` y `GET /v1/public/territories?municipality=` (una consulta por ciudad publicada, porque las jurisdicciones de cámara tienen su propio código). Los filtros de ciudad, tipo y periodo se construyen con las celdas publicadas y se aplican sobre ellas, lo que equivale a filtrar en la API, porque sus filtros solo seleccionan celdas visibles. Se muestran la marca de datos ficticios, el corte, la fuente y, para cada indicador, el nivel geográfico, el periodo de su tipo, el proveedor con enlace al conjunto y el corte de la fuente. Las celdas suprimidas por D6 no llegan al cliente: la pantalla lo explica sin estimarlas, y los totales suman solo lo publicado. El bloque de 01 reemplaza «solicitudes», «asignados» y el porcentaje de avance por entregas, ciudades y monto publicados, porque la API pública no expone asignaciones.

## Elementos del prototipo sin respaldo en el backend

No se simulan. Se retiran o se muestran como no disponibles:

- **Archivo de evidencia en la pantalla 10:** el backend registra la entrega con fecha, monto, fuente y corrección, pero no almacena archivos. Agregarlo exigiría almacenamiento y cambiar `canonical_event_v1`, que es inmutable. Es una limitación conocida del piloto.
- **Filtro «asignado a» por funcionario en la pantalla 08:** no existe el concepto de asignación individual en el modelo, así que el filtro se retira.
- **Datos fijos del prototipo** (lista `cases`, nombres de funcionarios, cifras del observatorio, `defaultValue="traza-demo"` y la marca `traza-identity-verified`): se sustituyen por llamadas reales al integrar cada módulo.

## Estructura y propiedad de archivos (trabajo en paralelo)

Cada pantalla vive en su propio archivo, para que varios workers trabajen a la vez sin editar `App.tsx`, que solo contiene el enrutador.

| Archivo | Responsable | Pantallas |
|---|---|---|
| `src/screens/Home.tsx`, `Request.tsx`, `Received.tsx`, `Passport.tsx` | Frontend Merchant | 01–04 |
| `src/screens/Observatory.tsx` (más el bloque público de `Home.tsx`, coordinado con Merchant) | Jeisson | 05 |
| `src/screens/Report.tsx` | Data Engineering (después de #68) | 06 |
| `src/screens/Login.tsx`, `Registry.tsx`, `Review.tsx`, `Delivery.tsx` | Frontend Institutional | 07–10 |
| `src/api/`, `src/components/ui.tsx`, `src/navigation.ts`, `src/App.tsx`, `index.css` | Jeisson (infraestructura compartida) | Todas |

**Reglas:**
- Un worker solo edita sus archivos.
- Los cambios en archivos compartidos van en una PR pequeña de Jeisson, o se piden en su PR.
- Un componente propio de una pantalla se crea junto a ella (`src/screens/<pantalla>/...`), no en `ui.tsx`.
- Los tipos de la API se regeneran con `pnpm gen:api`. No se editan a mano.
