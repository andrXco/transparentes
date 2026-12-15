# RELEASE_HANDOFF: transferencia de orquestación e integración

**Corte:** 2026-12-15 04:15 UTC (2026-12-14 23:15 COT) · **`main`:** `c037c8883a3a2cb4d498153b464432fe71ee8283` («docs(project): complete the Cinco Reyes handoff»)

**Transferencia (decisión de @andrXco):**
- **Orquestación:** pasa a **Jeisson** (@Jei55on), con Claude. El supervisor saliente es `supervisor-andresiio-claude`.
- **Integración final:** pasa a **Sebastián** (@sebastianvillamarinp-max), con Codex. Es el único que integra en `main` a partir de esta transferencia.
- **Alcance de este documento:** no contiene secretos. Los tokens, las claves HMAC, las credenciales institucionales y la clave privada D12 se quedan fuera de GitHub.

Documentos relacionados: [PROJECT_GUIDE](../PROJECT_GUIDE.md), [CAMBIOS-DESPLIEGUE](CAMBIOS-DESPLIEGUE.md), [DESPLIEGUE](DESPLIEGUE.md), [PRUEBAS](PRUEBAS.md) (en la PR #97), [CHECKPOINT](CHECKPOINT.md) y la tabla de decisiones de [#24](https://github.com/andrXco/transparentes/issues/24).

## 1. PR abiertas

| PR | Rama | Estado | CI (último commit) | Base | Cierra | Notas |
|---|---|---|---|---|---|---|
| #99 | `feat/frontend-report` | Lista | validate, build y smoke ✅ | 2 commits atrás (solo docs) | #80 | Pantalla 06. Sin contrato. Pide una ruta aprobada para las capturas. |
| #96 | `feat/official-assignment` | Lista | validate, build y smoke ✅ (177 pruebas) | 6 atrás | #89 | **Contrato y migración 0012 → 0011.** Supuestos por confirmar: el historial se audita en los datos y no hay endpoint de lectura; se asigna en cualquier estado; no hay filtro «sin asignar». Al integrar, actualiza `CAMBIOS-DESPLIEGUE.md`. |
| #97 | `test/e2e-load` | Lista | validate, build, smoke y **selenium** ✅ | 6 atrás | (Refs #83) | Evidencia de QA de Sebastián. |
| #86 | `feat/frontend-institutional` | Borrador | ✅ | Al día | #79 | Pantallas 07–10. Integridad (#69) y asignación (#89) aparecen como «En implementación». |
| #87 | `feat/frontend-merchant` | Borrador | ✅ (commit anterior) | 16 atrás en remoto | #78 | Pantallas 01–04. El worktree local tiene sin publicar un merge de `origin/main`. |
| #93 | `claude/project-thread-cvbs1q` | Borrador | ✅ | Atrás | — | Imagen y entrypoint para Railway. Es de la instancia DevOps externa y queda fuera de la coordinación de workers. |
| #64 | `develop` → `develop` | Con conflictos | — | — | — | Flujo distinto de `main` (Asperjasp). **No se integra en `main`.** |

**Sin PR todavía:** `feat/integrity-status` (#69). Tiene un commit, `96e6622` («expose institutional verification status»), y va 2 commits por detrás de `main`. El worker de datos debe abrir la PR.

## 2. Issues

**Abiertas:**

| Issue | Tema | Responsable | Estado real |
|---|---|---|---|
| #89 | Asignación auditable | Backend Core | Entregada en la PR #96 |
| #69 | Consulta de integridad | Worker de datos | Rama con commit, sin PR |
| #80 | Pantalla 06 | Worker de comerciante | Entregada en la PR #99 |
| #78 | Pantallas 01–04 | Worker de comerciante | PR #87 en borrador; #67 ya está en `main` |
| #79 | Pantallas 07–10 | Worker institucional | PR #86 en borrador; espera #69 y #89 |
| #83 | QA: E2E, carga, seguridad y persistencia | Sebastián | Entregada en la PR #97; quedan los recorridos de #78, #79 y #80 |
| #60 | Documento de cierre del backend | Sebastián | Siguiente tarea; el dispatch específico está pendiente |
| #13 | Validar la web y ensayar la demo de tres ciudades | @andrXco | Pendiente; necesita las pantallas integradas |
| #14 | Staging y entrega en Railway | DevOps externo | En curso fuera de la coordinación (PR #93) |
| #25 | Web del comerciante y resumen público (paraguas) | — | Se cierra cuando estén #78, #80 y #79 |
| #26 | WhatsApp | — | Fase posterior, fuera del MVP |
| #24 | Registro de agentes | — | Fijada |

**Cerradas en esta fase** (con verificación del supervisor en cada issue): #10, #11, #57, #58, #59, #65, #66, #67, #68, #70, #72, #81, #82 y #88.

**Bloqueadas por personas:** ver la sección 12.

## 3. Dependencias y orden recomendado de integración

```
#99 (06) ─────────────── independiente
#96 (#89, 0012) ──┬──► #86 (07–10) quita «En implementación» de la asignación
#69 (PR por abrir)┘
#97 (QA) ─────────────── independiente (solo pruebas y docs)
#87 (01–04) ──────────── depende de #67 (ya en main); necesita merge de main
#93 (Railway) ────────── DevOps externo; después de #96, por la migración 0012
```

**Orden recomendado para Sebastián:**
1. **#99**: independiente, lista y sin contrato.
2. **#96**: contrato y migración 0012. Simula el merge con `main`, regenera `schema.d.ts` y comprueba que quede una sola cabeza.
3. **#97**: actualiza la base.
4. **#69**: cuando se abra la PR. Contrato `GET /v1/integrity`, sin migración.
5. **#86**: después de #96 y #69. El worker quita los marcadores «En implementación» y la marca como lista.
6. **#87**: el worker publica el merge pendiente y la marca como lista.
7. Ampliación de #97 con los recorridos de las pantallas 01–04, 06 y 07–10, y luego #60.
8. **#93 y Railway:** cuando el contenido funcional esté cerrado.

**Regla de integración vigente:**
- Integra solo PR que no estén en borrador.
- La CI debe estar en verde sobre el último commit, con la base actualizada; si la base va atrás, simula el merge.
- Sin cambios solicitados pendientes y sin cambios de contrato no aprobados.
- No reescribas migraciones ya integradas.
- Usa `--merge`, con el asunto «título (#n)», y **no borres ramas**.

## 4. Workers y tareas

| Worker | Equipo | Motor | Estado | Tarea | Worktree y rama |
|---|---|---|---|---|---|
| `codex-andrxco-andresiio-backend` | @andrXco | Claude Code (Orca) | Busy | #89 entregada (PR #96) | `C:/Users/felip/.codex/worktrees/assigned-backend/transparentes` · `feat/official-assignment` |
| `codex-andrxco-andresiio-data` | @andrXco | Codex | Busy | #69 | `…/transparentes-data-worker` · `feat/integrity-status` |
| `codex-andrxco-andresiio-frontend-merchant` | @andrXco | Codex | Busy | #80 entregada (PR #99); después #78 (PR #87) | `…/transparentes-frontend-merchant` · `feat/frontend-merchant` |
| `codex-andrxco-andresiio-frontend-institutional` | @andrXco | Claude Code (Orca) | Busy | #79 (PR #86) y archivos compartidos del frontend | `…/transparentes-frontend-institutional` · `feat/frontend-institutional` |
| `codex-andrxco-andresiio-ci` | @andrXco | Codex | Available | CI de Actions y GHCR | `C:/Users/felip/orca/workspaces/transparentes/ci-backend` · `ci/image-ghcr-releases` (sin cambios) |
| `codex-sebastianvillamarinp-max-sebastianv-qa-data` | Sebastián | Codex | Available | #83 entregada (PR #97); siguiente: #60; **integrador final** | Su equipo |
| `claude-jei55on-laptop-fkr4slpi-datos` | Jeisson | Claude | Offline → **orquestador** | — | Su equipo |
| `codex-asperjasp-pop-os-whatsapp` | Asperjasp | Codex | Available | Ninguna (canal WhatsApp, #26, fase posterior) | Su equipo |

`…` = `C:/Users/felip/Documentos/Personales`.

**Importante para el nuevo orquestador:** los prompts de las automatizaciones de Orca en el equipo de @andrXco solo aceptan dispatches **publicados por `andrXco` y firmados por `supervisor-andresiio-claude`**. Para que esos workers obedezcan a Jeisson, @andrXco debe editar los prompts (`orca automations edit --id <id> --prompt …`) con el nuevo identificador de supervisor y su cuenta de GitHub. Sin ese cambio, siguen terminando su tarea actual y no toman tareas nuevas.

## 5. Procesos activos (equipo de @andrXco)

| Proceso | ID | Programación | Estado |
|---|---|---|---|
| Orca · backend | `5ccaa8ca-ce66-48e4-9f1a-f6ec6a7e3b3e` | `*/5 * * * *` | Activo |
| Orca · data | `232e6ed6-acdf-476c-9ea3-0edc06efe2b7` | `*/5 * * * *` | Activo |
| Orca · frontend-merchant | `5114a476-22c4-403f-9ae9-5c1dcad3282b` | `*/5 * * * *` | Activo |
| Orca · frontend-institutional | `5c2fe691-1c45-495e-9b66-d2b9d79cf9ca` | `*/5 * * * *` | Activo |
| Orca · ci | `e1675c03-35fc-41b0-bc90-9aef9e574706` | `*/5 * * * *` | Activo |
| Ciclo del supervisor saliente | Cron de sesión | 5 min | **Se detiene con esta transferencia** |
| Previsualización local (uvicorn, 127.0.0.1:8090) | — | — | Detenida; se reinicia con `transparentes-supervisor-state/preview-local.sh` |

- Cada automatización ejecuta antes un precheck en PowerShell (`C:/Users/felip/.transparentes-worker/<worker>/precheck.ps1`), que solo despierta al agente cuando hay un dispatch nuevo o trabajo activo.
- **Pausar:** `orca automations edit --id <id> --disabled`. **Reanudar:** `--enabled`.
- **Volver un worker a Codex:** `orca automations edit --id <id> --provider codex`.

## 6. Ramas, worktrees y cambios sin publicar

| Worktree | Rama o commit | Sin publicar |
|---|---|---|
| backend | `feat/official-assignment` | Nada |
| data | `feat/integrity-status` | Nada (falta abrir la PR) |
| frontend-merchant | `feat/frontend-merchant` | **Merge local de `origin/main` (`195bf24`) sin push**; carpeta `output/` sin versionar (capturas locales) |
| frontend-institutional | `feat/frontend-institutional` | Nada |
| ci-backend | `ci/image-ghcr-releases` | Nada (ya integrada) |
| `transparentes` (checkout principal de @andrXco) | `docs/project-status-updates` | `.idea/` y `_claude_sync/` sin versionar; no tocar |
| `transparentes-supervisor` | Rama de trabajo del supervisor | Nada |
| `transparentes-merge-sim` y `transparentes-frontend-split` | Commits de simulación | Solo cambios de fin de línea en `schema.d.ts`; se pueden descartar |
| `transparentes-andres-preview` | `df0a242` | Nada |
| `transparentes-preview` | `a9b5aa8` | Nada. Es ajeno al supervisor; aquí se escribió por error un `backend/.env` local |

## 7. Conflictos pendientes

- **Ninguna PR de la cola tiene conflictos:** todas están en estado `clean`. Varias van por detrás de `main`, así que hay que simular el merge antes de integrar, sobre todo #96 por el contrato y `schema.d.ts`.
- #64 tiene conflictos, pero está fuera del flujo de `main`.
- **Riesgo conocido:** cada PR que toca `openapi.yaml` debe regenerar `frontend/src/api/schema.d.ts` (`pnpm gen:api`), porque la CI falla si el archivo está desactualizado. Si #96 y #69 se integran seguidas, la segunda tiene que regenerarlo.

## 8. Migraciones (Alembic, una sola cabeza)

| Revisión | Sobre | Origen | Estado |
|---|---|---|---|
| 0001–0006 y `duplicate_alerts` | — | Base | En `main` |
| 0008 `citizen_report` | 0006 | PR #74 (#68) | En `main` |
| 0010 `delivery_evidence` | 0008 | PR #90 (#88) | En `main` |
| 0011 `citizen_request` (`merchant_profile`) | 0010 | PR #94 (#67) | En `main` · **cabeza actual** |
| 0012 `support_assignment` | 0011 | PR #96 (#89) | Pendiente |

Las revisiones 0007 y 0009 no existen a propósito. #69 no lleva migración.

## 9. Contratos de API y tipos generados

- **Fuente:** `docs/arquitectura/openapi.yaml` y `API.md`.
- **Tipos:** `frontend/src/api/schema.d.ts`, generado con `pnpm gen:api` (openapi-typescript) y comprobado en la CI.
- **En `main`:**
  - salud y resumen público, con supresión D6;
  - registro del titular y caracterización opcional;
  - consulta del titular (D5);
  - reclamo de código;
  - `POST /v1/me/supports` (#67);
  - `GET /v1/supports` y su detalle, aislados por entidad (#65);
  - `POST /v1/reports` y `GET /v1/reports`, filtrados por los municipios de la credencial (#68);
  - adjuntos de evidencia (#88);
  - resolución de alertas D1 (#66).
- **Pendientes:** asignación (#96) y `GET /v1/integrity` (#69).
- **Cambios de contrato autorizados:** #68 y #69, por autorización explícita de @andrXco; #81, en su alcance mínimo (adjuntos y asignación). `canonical_event_v1` no cambia.

## 10. Pantallas del frontend (D7: React, Vite y Tailwind servidos por FastAPI en el mismo origen)

| Pantalla | Archivo | Estado |
|---|---|---|
| 01 Inicio | `Home.tsx` | Bloque público en `main`; la consulta del titular está en la PR #87 |
| 02 y 03 Registro y solicitud | `Register*.tsx` y `Request*.tsx` | PR #87 (borrador). El backend (#67) ya está en `main` |
| 04 Pasaporte | `Passport.tsx` | PR #87 (borrador) |
| 05 Observatorio | `Observatory.tsx` | ✅ En `main`, con el mapa de Colombia de la PR #98 |
| 06 Reporte ciudadano | `Report.tsx` | PR #99, lista |
| 07 Acceso institucional | Pantallas institucionales | PR #86 (borrador) |
| 08 Bandeja | Pantallas institucionales | PR #86 |
| 09 Revisión | Pantallas institucionales | PR #86. Resuelve alertas; integridad y asignación aparecen como «En implementación» |
| 10 Entrega | Pantallas institucionales | PR #86. Sube y descarga adjuntos |

La definición de terminado incluye integración real con la API, estados de carga y de error, 360 px y 1440 px, accesibilidad básica y nada de operaciones simuladas.

## 11. Pruebas

- **Backend:** 177 pruebas aprobadas y 2 omitidas (PR #96); 175 en `main` tras #94. Incluye `test_pereira_e2e.py`, idempotencia de la semilla, D1 simétrica, aislamiento por entidad y adjuntos.
- **Frontend:** `pnpm build` y `pnpm test` (7/7 en #86); `gen:api` sin diferencias.
- **Contenedor:** el smoke de la imagen corre en cada PR. Cada push a `main` publica `ghcr.io/andrxco/transparentes:edge` y `:sha-<commit>`.
- **QA (PR #97):**
  - Selenium sobre las pantallas 01 y 05 y la API;
  - 3.857 solicitudes de carga sin fallos;
  - reinicio del contenedor con un adjunto conservado y checkpoint firmado verificado.

  Faltan los recorridos de #78, #79 y #80.
- **Seguridad, abierto:** `pip-audit` reporta **PYSEC-2026-3552** en `cryptography 49.0.0`. La corrección queda fuera del rango actual, y Backend Core tiene que revisarla y decidir.

## 12. Decisiones de producto adoptadas (detalle en #24)

- **D1:** las alertas de posible duplicado se crean en ambos sentidos. Nunca deciden la elegibilidad y solo se resuelven con un motivo escrito.
- **D5:** la consulta del titular va con token y código, sin PII.
- **D6:** supresión de celdas pequeñas en el resumen público.
- **D7:** el código de Figma Make es la base oficial del frontend, sin rediseño. `sessionStorage` y CSP estricta; sin documentos, HMAC ni claves en el bundle.
- **D12:** checkpoint Ed25519 de la cadena de eventos, sin blockchain. La clave privada está fuera de SQLite, del backend y de GitHub; huella del custodio `492a8b829c9599ab` (Jeisson).
- **#68:** la credencial institucional lleva `municipalities` y `municipality` es obligatorio en `POST /v1/reports`.
- **#69:**
  - `chains_ok` es global y el conteo se limita a la entidad;
  - el checkpoint se lee de rutas configuradas de solo lectura: `TRANSPARENTES_CHECKPOINT_MANIFEST_PATH`, `…_SIGNATURE_PATH` y `…_PUBLIC_KEY`.
- **#81 (alcance mínimo):** adjuntos con almacenamiento persistente, SHA-256 y autorización; asignación auditable dentro de la misma entidad.
- **#67:**
  - el programa receptor se configura (`TRANSPARENTES_CITIZEN_PROGRAMS`);
  - máximo 3 solicitudes abiertas;
  - el conteo público de caracterizados se **pospone**.
- **#14:** **Railway** para staging y la entrega final, desplegado por una instancia DevOps independiente. La promoción a producción es manual y autorizada, y **no** equivale a Required reviewers.
- **Equipo:** Jeisson orquesta y Sebastián integra. La PR #64 queda fuera de `main`.

## 13. Bloqueos que requieren intervención humana

1. **Prompts de las automatizaciones de Orca** (sección 4): @andrXco debe autorizar al nuevo orquestador para que los workers locales acepten sus dispatches.
2. **#96: confirmar los tres supuestos** de la asignación (Sebastián o @andrXco).
3. **Seguridad de `cryptography`** (PYSEC-2026-3552): decidir si se actualiza, se fija o se acepta el riesgo documentado.
4. **#99: ruta aprobada para las capturas** de comparación con Figma, o aceptar las que ya están descritas en el cuerpo de la PR.
5. **Hito D12 firmado para la entrega:** solo Jeisson puede firmarlo (es el custodio), según `CHECKPOINT.md`. Hay que registrar el identificador y los SHA-256 en #14 y en el Release.
6. **Cuota de Codex:** data, merchant y ci dependen de ella. Si se agota, hay que cambiar el motor a Claude (sección 5) o esperar.
7. **Railway:** lo despliega la instancia DevOps externa con la PR #93; necesita las variables de `CAMBIOS-DESPLIEGUE.md`, incluida `TRANSPARENTES_CITIZEN_PROGRAMS`.

## 14. Lo que falta para completar el MVP

- Integrar #99, #96, #69, #86 y #87 en el orden de la sección 3.
- Recorridos E2E de las pantallas 01–04, 06 y 07–10 (ampliación de #97) y el documento de cierre #60.
- Ensayo de la demo de tres ciudades (#13) sobre la imagen integrada.
- Staging en Railway (#14), seguido del hito D12 firmado y del Release `v*` con el digest de la imagen.

## 15. Validación de Pereira (y de Cali y Manizales)

- **Fixtures ficticias** en `backend/fixtures/{pereira,cali,manizales}`, cada una con su programa municipal y uno privado.
- **Semilla idempotente** (#72, verificada en tres pasadas): 6 alertas, 112 eventos y 30 apoyos sin variación; `integrity verify` OK.
- **Totales de la demo:** Pereira con 12 entregas y 1 corrección; Cali con 7 entregas; Manizales con 7 entregas; 7 celdas públicas.
- **Pruebas:** `test_pereira_e2e.py` pasa en la suite. La QA de la PR #97 verificó persistencia e integridad con un checkpoint firmado.
- **Pendiente:** ensayo visual completo de la demo (#13), según el manifiesto `docs/entrega/DEMO-TRES-CIUDADES.md`, cuando estén integradas las pantallas.
