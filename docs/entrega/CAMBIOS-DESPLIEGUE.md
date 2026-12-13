# Cambios que afectan al despliegue

Registro vivo para quien despliega en Railway (staging y entrega final; decisión de @andrXco del 2026-12-13). El supervisor lo actualiza en cada integración que cambie migraciones, variables de entorno, contratos de API, volúmenes o dependencias. Es complemento de [DESPLIEGUE.md](DESPLIEGUE.md) y no repite su contenido.

## Estado de `main` (corte: PR #94)

**Imagen:** `ghcr.io/andrxco/transparentes:edge` y `:sha-<commit>`. Es un único servicio: FastAPI más el bundle de Vite, en el mismo origen. Al arrancar ejecuta `alembic upgrade head` y luego `uvicorn` en el puerto 8000.

### Migraciones (Alembic, una sola cabeza)

| Revisión | Sobre | Origen | Efecto |
|---|---|---|---|
| 0001–0006 y `duplicate_alerts` | — | Base | Modelo operativo, eventos con hash encadenado y alertas D1 |
| `0008` | 0006 | PR #74 (#68) | Tabla `citizen_report` (reportes ciudadanos) |
| `0010` | 0008 | PR #90 (#88) | Tabla `delivery_evidence` (metadatos de adjuntos) |
| `0011` | 0010 | PR #94 (#67) | Tabla `merchant_profile` (caracterización opcional del comerciante) |
| *pendiente* | 0011 | #89 | Asignación auditable de funcionarios (`0012` reservada) |

Las revisiones 0007 y 0009 no existen; la numeración salta a propósito.

### Persistencia (volumen obligatorio)

Todo el estado vive en **un único volumen** montado en `/var/lib/transparentes`:
- `sqlite/transparentes.sqlite3`: base de datos (`TRANSPARENTES_DATABASE_PATH`).
- `evidence/`: archivos de evidencia guardados bajo su SHA-256 (`TRANSPARENTES_EVIDENCE_PATH`, desde la PR #90). El directorio lo crea la imagen con el usuario 10001; si el volumen se monta vacío, debe poder escribirse con ese usuario.

Sin volumen persistente se pierden la base y los adjuntos en cada despliegue.

### Variables de entorno

| Variable | Obligatoria | Nota |
|---|---|---|
| `TRANSPARENTES_IDENTITY_KEY` | Sí | Clave HMAC de al menos 32 caracteres. **Secreta.** Distinta por entorno, porque cambiarla impide reconocer identidades ya registradas. |
| `TRANSPARENTES_IDENTITY_KEY_VERSION` | No (1) | Súbela solo si rotas la clave. |
| `TRANSPARENTES_INSTITUTION_CREDENTIALS` | Sí, para el uso institucional | JSON con `actor_id`, `organization_id`, `token` (32 caracteres como mínimo, **secreto**) y `municipalities` (desde la PR #74: DIVIPOLA 66001, 76001 o 17001; sin municipios no se leen reportes). Las organizaciones de la demo son `alcaldia-pereira`, `alcaldia-cali` y `alcaldia-manizales`. |
| `TRANSPARENTES_CITIZEN_PROGRAMS` | Sí, para la solicitud ciudadana (desde la PR #94) | JSON que asigna a cada municipio su programa receptor. Demo: `{"66001":"reactivacion-pereira","76001":"reactivacion-cali","17001":"reactivacion-manizales"}`. La organización dueña del programa necesita una credencial institucional que cubra ese municipio. Sin este valor, `POST /v1/me/supports` responde `503`. No es secreta. |
| `TRANSPARENTES_CHECKPOINT_PUBLIC_KEY` | No | Clave pública Ed25519 en hexadecimal (D12). Nunca la privada. |
| `TRANSPARENTES_DATABASE_PATH` y `TRANSPARENTES_EVIDENCE_PATH` | Ya definidas en la imagen | Deben apuntar dentro del volumen. |
| `TRANSPARENTES_FRONTEND_DIST_PATH` | Ya definida en la imagen | Bundle compilado. |
| `TRANSPARENTES_TERRITORY_SOURCE` | No (`snapshot`) | `http` exige `TRANSPARENTES_CROMA_API_KEY` (secreta). |
| `TRANSPARENTES_DUPLICATE_WINDOW_DAYS`, `TRANSPARENTES_CLAIM_*` y `TRANSPARENTES_SUPPRESSION_*` | No | Tienen valores por defecto seguros (D1, D5, D6). |
| `PORT` | — | La imagen escucha en el **8000**. Si la plataforma inyecta otro puerto, configura el servicio para que dirija el tráfico al 8000. |

### Datos de demostración y proyección pública

Después del primer arranque, en cada entorno:

```bash
python -m app.cli demo seed --city 66001
python -m app.cli demo seed --city 76001
python -m app.cli demo seed --city 17001
python -m app.cli analytics refresh
```

La carga es idempotente: repetirla no crea efectos nuevos (#72). Sin `analytics refresh`, el observatorio queda vacío.

### Contratos de API añadidos en esta fase

- `GET /v1/supports` y `GET /v1/supports/{id}` (#65)
- `POST /v1/reports` y `GET /v1/reports` (#68)
- `POST /v1/supports/{id}/events/{event_id}/evidence` y su descarga (#88)
- `POST /v1/supports/{id}/duplicate-alerts/{alert_id}/resolution` (#66)
- `POST /v1/me/supports` y el registro con caracterización opcional (#67)
- Pendientes: `GET /v1/integrity` (#69) y la asignación (#89)

### Dependencias nuevas

`cryptography` (D12, verificación Ed25519) y `python-multipart` (subida de adjuntos). Las dos están bloqueadas en `uv.lock`. En el frontend se añadieron fuentes empaquetadas (`@fontsource`), para que la CSP no requiera orígenes externos.

### Seguridad del despliegue

- Nunca se versionan secretos. Van en las variables del entorno de la plataforma.
- La CSP es estricta y todo se sirve desde el mismo origen. No hace falta configurar CORS.
- La promoción a `production` sigue el mecanismo manual documentado en `DESPLIEGUE.md`, que no equivale a Required reviewers.
