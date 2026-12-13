# Publicación y despliegue

La imagen integra FastAPI y el bundle de Vite en el mismo origen. Las PR ejecutan
`Backend CI / validate`, `Frontend CI / build` (incluido `pnpm gen:api` sin
diferencias) y el smoke de la imagen. El smoke arranca con SQLite vacío e
inicializa la proyección pública mediante `analytics refresh`. Verifica
`/health`, el HTML y un asset de `/` con CSP y el JSON de `/v1/public/summary`.

## GHCR y GitHub Releases

- Cada push a `main` que pasa el smoke publica
  `ghcr.io/andrxco/transparentes:edge` y `:sha-<commit completo>`.
- Una etiqueta SemVer `v*` sobre un commit de `main` también publica la versión
  sin el prefijo `v`. Los metadatos de compilación usan `_` en lugar de `+` en
  la etiqueta de Docker. GitHub conserva la etiqueta Git original y marca las
  versiones preliminares como prereleases.
- El Release incluye notas generadas, la referencia inmutable de la imagen por
  digest y los enlaces al seguimiento del hito D12. Cuando se firme el hito de
  entrega, registra el identificador de custodia y los SHA-256 del manifiesto y
  su firma en [#14](https://github.com/andrXco/transparentes/issues/14) y en las
  notas del Release. Sigue [CHECKPOINT.md](CHECKPOINT.md) para firmar y custodiar.

La publicación usa `GITHUB_TOKEN`. Si GHCR ya tiene un paquete con este nombre,
la cuenta administradora debe vincularlo a este repositorio y concederle acceso
de escritura desde Actions.

## Staging y production

El host y la publicación por HTTPS se coordinan en
[#14](https://github.com/andrXco/transparentes/issues/14). En GitHub configura
`staging` y `production` como entornos con acceso desde `main`. Define la
variable de repositorio `PRODUCTION_PROMOTERS` con el valor `andrXco`.

1. Ejecuta **Verify staging image** desde `main` con el `image_digest` del
   Release. El runner descarga el digest exacto y ejecuta el smoke en el
   entorno `staging` de GitHub.
2. Tras una ejecución exitosa, ejecuta **promote-production** desde `main`
   con el mismo digest en `image_digest` y `confirm`. El workflow exige un
   actor autorizado, comprueba la ejecución de staging y registra quién
   promovió, cuándo y qué digest en el resumen y en las notas del Release.
3. Tras la aprobación, el operador ejecuta Compose en el host acordado en #14.

> Este mecanismo NO equivale a Required reviewers de GitHub Environments. Cualquier colaborador con permiso de escritura podría modificar el workflow o la variable en una rama; la protección real depende de la protección de `main` y de la revisión de PR. Es una medida temporal del piloto.

Usa Docker Compose 2.24.4 o posterior. Crea `.env.staging` y
`.env.production` en la raíz, con acceso restringido al operador del entorno.
En cada archivo define lo siguiente.

| Variable | Valor |
| --- | --- |
| `TRANSPARENTES_ENVIRONMENT` | `staging` o `production`, según el archivo |
| `TRANSPARENTES_IMAGE` | Referencia completa `ghcr.io/andrxco/transparentes@sha256:…` |
| `TRANSPARENTES_PORT` | Puerto local distinto por entorno, por ejemplo 8001 y 8002 |
| `TRANSPARENTES_IDENTITY_KEY` | Clave aleatoria privada de al menos 32 caracteres, propia del entorno |
| `TRANSPARENTES_INSTITUTION_CREDENTIALS` | Credenciales propias del entorno, con tokens aleatorios distintos |
| `TRANSPARENTES_CHECKPOINT_PUBLIC_KEY` | Clave pública de custodia en hexadecimal, cuando proceda |

Si el paquete es privado, inicia sesión en GHCR con una credencial de lectura
del operador antes de descargarlo. Usa primero staging.

```bash
docker compose --env-file .env.staging -f compose.deploy.yaml pull
docker compose --env-file .env.staging -f compose.deploy.yaml up -d --no-build --wait
docker compose --env-file .env.staging -f compose.deploy.yaml exec -T api python -m app.cli analytics refresh
bash scripts/smoke-container.sh http://127.0.0.1:8001
```

Tras validar staging y obtener la aprobación de producción para el mismo digest,
repite con `.env.production` y su puerto. Cada entorno monta su propio volumen
SQLite (`transparentes-staging-sqlite` y `transparentes-production-sqlite`).
Antes de actualizar producción, respalda SQLite y conserva el digest anterior.
Si hay que volver a ese digest, revisa la compatibilidad con la migración
aplicada y restaura el respaldo cuando corresponda. Para detener un entorno
conservando sus datos, ejecuta `docker compose down` con sus mismos archivos.
