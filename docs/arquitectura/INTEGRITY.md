# Cryptographic integrity

Transparentes keeps a verifiable history for each aid case. The backend records a new event whenever a case changes. Each event carries a SHA-256 digest linked to the preceding event for that case. A separately signed checkpoint gives reviewers an independent reference for comparing the current history with the history certified at a known cutoff. [Project guide](../PROJECT_GUIDE.md) · [Independent validation record](https://github.com/andrXco/transparentes/issues/58)

## Where we use hashes and signatures

| Mechanism | Input | Purpose and boundary |
| --- | --- | --- |
| SHA-256 event chain | Canonical event bytes, including the sequence and preceding event digest. | Detects inconsistent ordering, changes to protected event fields, and a mismatch with the recorded chain head. One chain belongs to one support case. |
| SHA-256 checkpoint digests | The canonical ordered list of chain heads and an opaque, domain-separated reference for each support UUID. | Summarizes the checked chain prefixes at a cutoff and gives the verifier a stable way to match each reference to the database. |
| Ed25519 detached signature | The complete canonical checkpoint manifest. | Authenticates the manifest against the custodian's public key. The private key is held separately from SQLite and the backend. |
| HMAC-SHA-256 merchant fingerprint | The normalized country, document type, and synthetic document number, using a versioned secret configuration. | Pseudonymizes the identity and lets imports and private lookups match the same merchant. The identity table stores the fingerprint and key version. |
| SHA-256 evidence digest | The original bytes of an uploaded delivery evidence file. | Names the file on the persistent volume and checks the bytes again before an authorized download. Evidence links and fingerprints are stored separately from event hashes. |
| SHA-256 credential digest | A random merchant bearer token or assisted-registration code. | Stores a digest for comparison during case access or claim redemption. Assisted claim codes have an expiry and a single-use lifecycle. |

[SHA-256 specification](https://csrc.nist.gov/pubs/fips/180-4/upd1/final) · [HMAC specification](https://www.rfc-editor.org/info/rfc2104/) · [Ed25519 specification](https://www.rfc-editor.org/info/rfc8032/)

## Event chain and canonical format

1. The write transaction obtains the current sequence and head for the support case. Its first event has sequence `1` and a null `previous_hash`.
2. The backend constructs the version 1 payload with event and support IDs, sequence, type, actor, channel, municipality, source record ID, occurrence and recording timestamps, amount in COP, correction reference, reason, and recovery result. It adds `version` and `previous_hash`.
3. The payload is serialized as UTF-8 JSON with sorted keys and compact separators. Nullable fields retain their null value. SHA-256 yields the lowercase hexadecimal `event_hash`.
4. The event row is appended and `support_event_head` is updated in the same SQLite transaction as the case transition. A correction gets its own sequence and references the preceding delivery or correction. The earlier events remain available.
5. The local verifier reads events in sequence order and checks contiguous numbering, supported hash version, each previous digest, each recomputed digest, and the final head. [Canonical payload](../../backend/app/application/event_hasher.py) · [Write path](../../backend/app/supports.py) · [Local verifier](../../backend/app/event_integrity.py)

```mermaid
flowchart LR
    E1["Event 1 · registered"] --> H1["SHA-256 · digest 1"]
    H1 --> E2["Event 2 · review started"]
    E2 --> H2["SHA-256 · digest 2"]
    H2 --> E3["Event 3 · approved"]
    E3 --> H3["SHA-256 · digest 3"]
    H3 --> Head["Stored case head · sequence 3"]
    Head --> Manifest["Checkpoint manifest"]
    Manifest --> Signature["Independent Ed25519 signature"]
```

The migration backfills version 1 hashes and heads for existing event rows. Later attachments are associated with delivery or correction events through `delivery_evidence`. The attachment API checks file type and size, stores the content by SHA-256, and verifies the stored bytes before a download. [Hash-chain migration](../../backend/migrations/versions/0006_event_hash_chain.py) · [Evidence implementation](../../backend/app/evidence.py)

## Signed checkpoint and independent verification

The export first verifies all local chains. It writes a version 1 manifest with a UTC cutoff, a chain count, and an ordered list of entries containing `support_ref`, `sequence`, and `head`. The `root` is the SHA-256 digest of the canonical UTF-8 JSON bytes of that list. A support reference hashes a domain label, a NUL separator, and the support UUID. The manifest contains opaque case references and chain metadata.

An independent custodian signs the exact manifest bytes with Ed25519 and archives the manifest, signature, and checksums in a versioned milestone. The backend verifies the raw 64-byte detached signature using the public key, checks the manifest format and root, rechecks the local chains, and looks up each certified digest at its recorded sequence. A case can have additional valid events after the certified position. A case created after the cutoff can be certified at a later checkpoint. [Manifest format](../../backend/INTEGRITY_CHECKPOINT.md) · [Checkpoint implementation](../../backend/app/checkpoint.py) · [Custody and signing](../entrega/CHECKPOINT.md)

The local chain check establishes consistency within the current database. The signed checkpoint adds an independent record of what existed at the cutoff, so it can detect that a certified support is missing or that its certified prefix has changed even when the remaining database is internally consistent. Both checks cover the recorded data and its order. Delivery in the real world depends on source records, authorized staff, and the quality of the supporting evidence. The checkpoint certifies event prefixes, while file integrity is checked independently against the stored evidence digest.

## Run the verifiers

Run these commands from `backend/` with the database path set to an already migrated pilot database. Run the export with a new destination, as the command preserves existing manifests.

```sh
uv run --locked python -m app.cli integrity verify
uv run --locked python -m app.cli integrity checkpoint export --output manifest.json
```

After the custodian signs the manifest, configure `TRANSPARENTES_CHECKPOINT_PUBLIC_KEY` with the trusted 32-byte Ed25519 public key encoded as 64 hexadecimal characters. Verify against the same database or a later snapshot that preserves its certified prefixes.

```sh
uv run --locked python -m app.cli integrity checkpoint verify \
  --manifest manifest.json --signature manifest.json.sig
```

[Local database setup](../entrega/LOCAL.md) · [Signing and custody commands](../entrega/CHECKPOINT.md#5-verificación)

## Verification evidence

The independent custody exercise recorded in issue #58 used data seeded twice across all three cities. Its checkpoint covered 30 case chains and 112 events. The results below report that exercise. The separate delivery milestone is tracked in issue #14. [Independent validation record](https://github.com/andrXco/transparentes/issues/58) · [Delivery milestone](https://github.com/andrXco/transparentes/issues/14)

| Scenario | Local chain check | Signed checkpoint check |
| --- | --- | --- |
| Original seeded history | Pass | Pass |
| Protected event change or event deletion | Reject | Reject |
| Entire certified support absent, or certified prefix replaced by another internally consistent chain | Can pass | Reject |
| Changed manifest, changed signature, or signature made with another key | Checks the database only | Reject |
| Valid event appended after the cutoff | Pass | Pass |

Automated checks also cover migration backfill, rollback of event and head writes, invalid signatures and roots, and attachment integrity. The attachment tests cover case-scoped access, identical uploads, restart persistence, and a mismatch between the stored digest and file contents. [Event tests](../../backend/tests/test_event_integrity.py) · [Checkpoint tests](../../backend/tests/test_checkpoint.py) · [Evidence tests](../../backend/tests/test_evidence.py)
