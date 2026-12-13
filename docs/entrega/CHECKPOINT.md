# Checkpoint de integridad: firma, custodia y validación independiente (D12)

[Arquitectura · Integrity](../arquitectura/README.md) · Implementación: #57 · Custodia y validación: #58

La cadena SHA-256 de eventos (#53) detecta una alteración aislada, pero no una reconstrucción completa: quien controle la base puede reescribir el historial y recalcular todos los hashes. El checkpoint lo impide. El backend exporta un manifiesto canónico con la cabeza de cada cadena. Ese manifiesto se firma fuera del entorno operativo, en el **computador de custodia**, con una clave privada que el backend nunca ve. Después, cualquier base cuya cadena no extienda las cabezas firmadas falla la verificación.

| Rol | Responsable | Qué tiene |
| --- | --- | --- |
| Backend Core | `codex-andrxco-andresiio-backend` | Exporta el manifiesto y verifica con la clave **pública**. |
| Custodia | @Jei55on, en su computador | Clave **privada**, firmas y archivo versionado de checkpoints. |
| Supervisor | @andrXco | Revisa este procedimiento y la evidencia de #58. |

Quien custodia no aprueba su propia implementación, y Backend Core no valida su propio checkpoint.

## Requisitos del computador de custodia

- OpenSSL 3.0 o posterior, con soporte de Ed25519 (`openssl version`). Se probó con OpenSSL 3.5 en Git Bash para Windows.
- Una carpeta de custodia fuera de cualquier repositorio Git y fuera del despliegue del backend, por ejemplo `~/transparentes-custodia/`. Hay que tener una copia de seguridad cifrada de la carpeta `clave/`.
- Los comandos de esta guía usan Bash (Git Bash en Windows). No usar Windows PowerShell 5 para generar ni manipular la clave.

## 1. Generar el par de claves (una sola vez)

```bash
CUSTODIA=~/transparentes-custodia
mkdir -p "$CUSTODIA/clave" "$CUSTODIA/checkpoints"
chmod 700 "$CUSTODIA/clave"
openssl genpkey -algorithm ed25519 -out "$CUSTODIA/clave/checkpoint-ed25519.pem"
chmod 600 "$CUSTODIA/clave/checkpoint-ed25519.pem"
openssl pkey -in "$CUSTODIA/clave/checkpoint-ed25519.pem" -pubout -out "$CUSTODIA/clave/checkpoint-ed25519.pub.pem"
```

Para entregar al backend **solo** la clave pública, en el formato que espera `TRANSPARENTES_CHECKPOINT_PUBLIC_KEY` (los 32 bytes crudos en hexadecimal, 64 caracteres):

```bash
openssl pkey -pubin -in "$CUSTODIA/clave/checkpoint-ed25519.pub.pem" -outform DER | tail -c 32 | od -An -v -tx1 | tr -d ' \n'
```

La huella de la clave identifica qué clave firmó cada hito. Se anota en `$CUSTODIA/clave/HUELLA` y en la issue del hito:

```bash
openssl pkey -pubin -in "$CUSTODIA/clave/checkpoint-ed25519.pub.pem" -outform DER | sha256sum | cut -c1-16
```

La clave privada (`checkpoint-ed25519.pem`) **nunca** se copia al repositorio, a SQLite, al `.env` del backend, a GitHub, a un chat ni a un ticket. Si se expone, se genera un par nuevo y se configura la nueva clave pública. Los checkpoints antiguos conservan la huella de la clave que los firmó.

## 2. Exportar y firmar un checkpoint

En el entorno del backend, Backend Core o la persona que opera la demo exporta el manifiesto:

```bash
uv run --locked python -m app.cli integrity checkpoint export
```

El manifiesto viaja al computador de custodia. No contiene secretos, así que puede ir por cualquier canal. Allí se guarda en una carpeta nueva por hito y se firma:

```bash
HITO="$(date -u +%Y%m%dT%H%M%SZ)-validacion"   # o -entrega
DESTINO="$CUSTODIA/checkpoints/$HITO"
mkdir "$DESTINO"                                # falla si ya existe: no se sobrescribe
cp manifest.json "$DESTINO/manifest.json"
openssl pkeyutl -sign -rawin -inkey "$CUSTODIA/clave/checkpoint-ed25519.pem" \
  -in "$DESTINO/manifest.json" -out "$DESTINO/manifest.json.sig"
openssl pkeyutl -verify -pubin -inkey "$CUSTODIA/clave/checkpoint-ed25519.pub.pem" -rawin \
  -in "$DESTINO/manifest.json" -sigfile "$DESTINO/manifest.json.sig"
(cd "$DESTINO" && sha256sum manifest.json manifest.json.sig > SHA256SUMS)
chmod -R a-w "$DESTINO"
```

La firma es Ed25519 pura (RFC 8032), desprendida y calculada sobre los bytes exactos del archivo. Se guarda como los 64 bytes crudos de `manifest.json.sig`. No hay que reformatear, reindentar ni volver a guardar el manifiesto: cualquier byte distinto invalida la firma.

## 3. Formato del manifiesto

Formato acordado con Backend Core en #57: JSON v1 en UTF-8 sin BOM ni salto de línea final, con claves ordenadas y separadores compactos (`json.dumps(..., sort_keys=True, separators=(",", ":"), ensure_ascii=False)`).

| Campo | Contenido |
| --- | --- |
| `version` | `1`. |
| `cutoff_at` | Corte en UTC, RFC 3339. |
| `chain_count` | Número de cadenas certificadas; igual a la longitud de `chains`. |
| `chains` | Lista ordenada por `support_ref`. Cada entrada tiene `support_ref`, `sequence` y `head` (hash de cabeza en esa secuencia). |
| `root` | SHA-256 hexadecimal del JSON canónico de `chains`, serializado con las mismas reglas. |

Como `root` depende solo de `chains`, desde custodia se puede recalcular sin el backend. El `support_ref` debe ser opaco, por ejemplo `sha256("transparentes.checkpoint.support.v1\0" + support.id)`; Backend Core documenta en #57 la derivación final. El manifiesto **no** contiene `merchant_id`, `case_id`, HMAC de identidad, documentos, montos, municipios ni conteos por ciudad. Si #57 cambia algún campo, esta tabla se actualiza en la misma PR que lo acuerde.

## 4. Custodia versionada y publicación

```
transparentes-custodia/
├── clave/                         # privado; nunca se publica
│   ├── checkpoint-ed25519.pem
│   ├── checkpoint-ed25519.pub.pem
│   └── HUELLA
└── checkpoints/                   # una carpeta por hito, de solo lectura
    ├── 20261213T180000Z-validacion/
    │   ├── manifest.json
    │   ├── manifest.json.sig
    │   └── SHA256SUMS
    └── 20261214T150000Z-entrega/
```

- Cada hito (validación y entrega) recibe una carpeta nueva. Ninguna se sobrescribe ni se edita. Un error se corrige con un hito nuevo que lo explique.
- Se publican, por ejemplo adjuntos a #58 o a la release de entrega, solo `manifest.json`, `manifest.json.sig`, `SHA256SUMS` y la huella de la clave. No contienen datos personales, HMAC ni información privada.
- El backend también conserva sus manifiestos en `CheckpointStore`, sin sobrescribirlos. La copia que vale como evidencia es la de custodia.

## 5. Verificación

Para verificar con la herramienta del backend, una vez integrada #57:

```bash
TRANSPARENTES_CHECKPOINT_PUBLIC_KEY="<64 caracteres hex>" \
uv run --locked python -m app.cli integrity checkpoint verify \
  --manifest manifest.json --signature manifest.json.sig
```

Para verificar de forma independiente, sin el backend, desde el computador de custodia:

```bash
(cd "$DESTINO" && sha256sum -c SHA256SUMS)
openssl pkeyutl -verify -pubin -inkey "$CUSTODIA/clave/checkpoint-ed25519.pub.pem" -rawin \
  -in "$DESTINO/manifest.json" -sigfile "$DESTINO/manifest.json.sig"
```

## 6. Validación independiente (#58)

Se hace desde el computador de custodia sobre una copia de una base con las tres ciudades, después de firmar su checkpoint. Cada caso se ejecuta en una copia nueva de la base y su resultado se deja como evidencia en #58.

| Caso | Manipulación | Resultado esperado |
| --- | --- | --- |
| Alteración | Cambiar un campo protegido de un evento certificado. | `verify` falla. |
| Eliminación de evento | Borrar un evento certificado. | `verify` falla. |
| Eliminación de apoyo | Borrar un apoyo certificado y sus eventos. | `verify` falla. |
| Reconstrucción completa | Alterar un evento y recalcular todos los hashes y cabezas de su cadena. | `verify` falla contra el checkpoint firmado, aunque la verificación local de la cadena pase. |
| Firma inválida | Cambiar un byte del manifiesto o de la firma, o firmar con otra clave. | `verify` y `openssl` fallan. |
| Eventos legítimos posteriores | Registrar eventos nuevos por el flujo autorizado después del corte. | `verify` pasa, porque la cadena actual extiende la certificada. |
