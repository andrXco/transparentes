# Transparentes — avance y pruebas del equipo
**Corte:** 13 de diciembre de 2026 (Colombia). Piloto: Pereira, código DANE `66001`.

## Qué ya funciona
El API geoespacial privado está desplegado en Cloud Run, conectado a ClickHouse. Pasó 11/11 pruebas de producción (liveness, base de datos, catálogo, polígonos, paginación, métricas y validación de errores). Se verificaron 20.212 registros fuente: 5.273 geometrías territoriales, 3.061 geometrías Copernicus, 817 métricas y 11.061 registros CRC. Fuentes: DANE CNPV/MGN 2018, IPM, GEIH, EMICRON, CENU 2024, barrios de Pereira, CRC, RUD histórico/consolidado y Copernicus EMSR916.

El cruce espacial en vivo identificó 350 relaciones únicas de 386 posibles (36 sin correspondencia, ninguna ambigua). 176 de 182 observaciones de edificios tienen manzana; 163 tienen barrio. Son 114 manzanas con observaciones, con 8.482 habitantes históricos (2018), no 8.482 víctimas. El 31,3% de viviendas con respuesta sí/no sobre internet en esas manzanas no tenía acceso en 2018. Se incluyen 76 observaciones de edificios destruidos, 85 dañados y 21 posiblemente dañados. El RUD consolidado del 12/12 registra 110.931 personas en Pereira; CENU 2024 registra 22.778 unidades económicas. No inferir pobreza individual ni formalidad empresarial con esos agregados.

## Qué probar ahora
API base: `https://transparentes-api-839598043152.us-east1.run.app` (privada; Google IAM). Con cuenta autorizada:
```bash
gcloud auth login
gcloud run services proxy transparentes-api --project=archivo-nacion --region=us-east1 --port=8080
```
Abrir http://localhost:8080/docs. Probar catálogo `/api/v1/layers?municipality=66001`, GeoJSON `/api/v1/map/features?municipality=66001&layer=census_block&limit=2` (también `barrio`) y `/api/v1/zones/6600110000000011510341/metrics`. Si hay arranque en frío, reintentar de forma acotada; no asumir caída definitiva. Para la web desplegada, usar BFF autenticado, no enviar credenciales al navegador. La aplicación web del equipo no se ha inspeccionado ni probado aquí.

En la web existente: validar navegación y mapa real, filtros/bbox, paginación sin duplicados, selección de manzana, leyendas con año/fuente, estados sin dato y errores. Probar registro de persona/negocio, edición, permisos, asignación de caso y relación territorial sin duplicar los flujos existentes. Usar datos sintéticos en pruebas. Enviar URL de la web, ruta/pasos, resultado esperado/real y captura sin datos personales.

## Próximos cambios
Persistir `spatial_crosswalk_v1` y vista `zone_observed_impact_v1` (script preparado, escritura pendiente). Exponer capas Copernicus, impacto por zona y agregados municipales; validar una nueva revisión antes de sustituir la actual. No mostrar ausencia de observación como ausencia de daño. Mapas de pobreza: respetar resolución real; IPM municipal no es IPM de cada manzana.

En paralelo: bot de Telegram para reportes voluntarios, encuestas de hogares y negocios, estado de caso y consultas agregadas de operadores autorizados. Reutilizar backend operacional y sesión/roles existentes. No recopilar fotos de cédula o claves de pago por chat. Registro asistido para personas sin conectividad. Evidencia y revisión humana antes de decidir elegibilidad. No crear una base paralela de beneficiarios en ClickHouse.

**Responsables sugeridos:** equipo UI: mapa/pruebas web; equipo operacional: formularios y roles; datos: crosswalk/API/indicadores; bot: adaptador y pruebas. Handoff completo: `docs/FRONTEND_INTEGRATION.md`; resultados: `docs/production-verification.json`. El bot y los endpoints nuevos son pendientes, no servicios ya desplegados.
