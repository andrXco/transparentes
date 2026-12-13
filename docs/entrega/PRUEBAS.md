# Pruebas de integración y carga local · #83

Corte del 13 de diciembre de 2026 sobre `16baa34`. Estos resultados corresponden a la imagen compilada en local, con datos ficticios y un único Chrome. No miden capacidad de producción.

## Reproducción

Desde la raíz, con Bash, OpenSSL, Docker Compose con soporte de `!reset` y Docker en modo Linux:

~~~bash
bash qa/run.sh
~~~

La construcción y descarga inicial de imágenes requieren internet. El proyecto Compose temporal usa una red interna sin puertos publicados, ignora backend/.env y genera claves y tokens desechables. El script crea y elimina solo sus propios volúmenes y contenedores. No activar trazas de shell. La misma comprobación se puede lanzar desde Actions → Local integrated QA y se ejecuta en PR que toquen el conjunto de QA. Una aserción fallida, un fallo HTTP o un umbral incumplido devuelve código distinto de cero.

## Cobertura local

| Área | Resultado observado |
|---|---|
| Semilla | Migración al arrancar, carga de 66001, 76001 y 17001. Una fila privada de Pereira rechazada por diseño. El refresco produjo siete celdas internas. |
| Selenium 4.55.0 y Chrome 159.0.8154.58 sin interfaz | 01 mostró el agregado público de 2.480.000 COP. En 05 el filtro de Pereira mostró 980.000 COP. Ambos importes se contrastaron con la API, sin sumar grupos protegidos. |
| API HTTP | Registro ficticio, solicitud ciudadana, consulta propia y listado institucional. Alta asistida D5 de un titular importado, consulta con documento y credencial. Reporte con recibo comprobado en la lectura institucional. |
| Alertas y evidencia | Una segunda solicitud generó revisión previa. La entrega devolvió 409 hasta resolver la alerta. PDF sintético de 5 MiB aceptado y recuperado byte a byte. Un byte adicional dio 413. |
| Privacidad | CSP del HTML restringe scripts y conexiones al propio origen y bloquea marcos. DENY, nosniff y no-referrer presentes. Misma respuesta 401 sin credencial o con rol incorrecto, y 404 para caso ajeno e inexistente. Se comprobaron campos públicos y marcadores de documentos y secretos ficticios en respuestas y logs. La ruta de reportes se excluye de los logs de acceso. Es una muestra, no una certificación exhaustiva de ausencia de PII. |
| Persistencia | Tras reiniciar el mismo contenedor se leyó el caso entregado, se recuperó el recibo y coincidió el SHA-256 del adjunto. |
| Integridad | `integrity verify`, exportación del manifiesto, firma Ed25519 en el contenedor de pruebas y verificación de firma y prefijos. La clave temporal solo prueba el mecanismo local, sin sustituir la custodia oficial. |

Los casos Selenium #78 (comerciante), #79 (institución) y #80 (formulario de reporte) están omitidos explícitamente. Sustituir cada `skip` por su recorrido real cuando se integre la pantalla. Las pruebas HTTP anteriores no acreditan esas interfaces.

## Carga

Locust 2.48.0, 20 usuarios a razón de 5 por segundo durante 25 segundos en total. Cada usuario declara una entrega sobre un caso aprobado distinto y repite tres lecturas con pausa de 0,2 a 0,5 s entre recorridos. Chrome se cierra antes de la carga. Criterio local por operación: al menos 20 muestras, cero fallos y p95 inferior a 500 ms. Los percentiles de Locust son aproximados.

| Operación | Muestras | Fallos | p95 |
|---|---:|---:|---:|
| Resumen público | 1.279 | 0 | 5 ms |
| Listado institucional | 1.279 | 0 | 7 ms |
| Consulta del titular | 1.279 | 0 | 6 ms |
| Registro de entrega | 20 | 0 | 110 ms |
| Total | 3.857 | 0 | 6 ms |

Las cuatro operaciones cumplieron el umbral en este ensayo breve. La muestra de escritura es pequeña y no simula una carga sostenida.

## Auditorías de dependencias

En contenedores separados, fuera de la carga, se consultaron los índices de avisos. Para reproducir desde backend con uv y Python 3.14 y desde frontend con Node 22, respectivamente:

~~~bash
uv export --frozen --no-dev --no-emit-project --no-hashes -o /tmp/req.txt
uvx pip-audit -r /tmp/req.txt --disable-pip --no-deps --progress-spinner off
# En frontend
corepack pnpm audit
~~~

**Hallazgo pendiente de Backend Core.** pip-audit devolvió error y mostró dos veces el mismo aviso PYSEC-2026-3552 para cryptography 49.0.0. La versión correctora indicada, 50.0.0, queda fuera del rango actual (<50). Revisar compatibilidad y repetir la auditoría tras actualizar el bloqueo. pnpm audit no informó avisos conocidos en esta ejecución. La CI de integración no reemplaza estas auditorías.
