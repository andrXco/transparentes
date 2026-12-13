# Frontend Traza

Código base exportado de Figma Make (React 19, TypeScript, Vite 8 y Tailwind v4), con las diez pantallas del prototipo. Se quitaron los plugins y la configuración propios de Figma Make, sin cambiar las pantallas ni los estilos.

```bash
pnpm install --frozen-lockfile
pnpm dev     # http://localhost:5173, con proxy a la API en :8000
pnpm build   # tsc + vite build -> dist/, que FastAPI sirve en el mismo origen (#70)
```

Matriz de integración por pantalla: [`docs/frontend/INTEGRACION.md`](../docs/frontend/INTEGRACION.md).
