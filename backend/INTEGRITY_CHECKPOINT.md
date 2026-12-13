# Checkpoint de integridad

Desde `backend/`, exporta un manifiesto con
`uv run --locked python -m app.cli integrity checkpoint export --output manifest.json`.
El comando valida la cadena local antes de exportar. Si omites el destino,
genera un archivo con nombre único en el directorio `checkpoints` junto a
SQLite. Cada exportación conserva los archivos existentes.

Después de la firma externa, configura
`TRANSPARENTES_CHECKPOINT_PUBLIC_KEY` con la clave pública Ed25519 de
32 bytes codificada como 64 caracteres hexadecimales. Verifica con
`uv run --locked python -m app.cli integrity checkpoint verify --manifest manifest.json --signature manifest.json.sig`.
La firma desprendida contiene los 64 bytes originales de Ed25519 sobre el
archivo completo. Verificar comprueba cada prefijo certificado y admite
eventos posteriores válidos.

El manifiesto v1 usa JSON UTF-8 con claves ordenadas y separadores compactos,
sin BOM ni salto final. `cutoff_at` usa UTC con precisión de segundos. El
arreglo `chains` se ordena por `support_ref` y contiene `support_ref`, `sequence` y `head`.
`root` es el SHA-256 hexadecimal de los bytes del arreglo canónico completo.
Cada `support_ref` es el SHA-256 del prefijo UTF-8
`transparentes.checkpoint.support.v1`, un byte NUL y el identificador
aleatorio del apoyo en UTF-8. Es estable entre checkpoints y excluye el
identificador del comerciante, el número de caso y el HMAC de identidad.
