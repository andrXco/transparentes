# Frontend Traza

Código base exportado de Figma Make (React 19, TypeScript, Vite 8 y Tailwind v4), con las diez pantallas del prototipo. Se quitaron los plugins y la configuración propios de Figma Make, sin cambiar las pantallas ni los estilos.

```bash
pnpm install --frozen-lockfile
pnpm dev     # http://localhost:5173, con proxy a la API en :8000
pnpm build   # tsc + vite build -> dist/, que FastAPI sirve en el mismo origen (#70)
```

Matriz de integración por pantalla: [`docs/frontend/INTEGRACION.md`](../docs/frontend/INTEGRACION.md).

## Integración con la API (#70)

- `pnpm gen:api` regenera `src/api/schema.d.ts` desde `docs/arquitectura/openapi.yaml`. Haz commit del resultado: la CI comprueba que esté al día.
- `src/api/client.ts` exporta `api.get` y `api.post`, tipados por ruta, y `ApiError`, con el `status` y el `code` del contrato. Con `auth: "institution"` o `auth: "merchant"`, el cliente agrega la credencial guardada en `sessionStorage`.
- `src/api/session.ts` guarda y borra las credenciales. "Cerrar sesión" llama a `clearSession()`.
- Las fuentes Figtree y Fredoka (OFL) se empaquetan con `@fontsource`, sin solicitudes a terceros, para cumplir la CSP `'self'`.
- pnpm está fijado en `packageManager`. Actívalo con `corepack enable`.
- `pnpm test` ejecuta las pruebas `src/**/*.test.ts` con el runner integrado de Node 22 (`node --test`), sin framework adicional. Las funciones puras de cada pantalla (por ejemplo `src/screens/observatory/model.ts`) se prueban así.
