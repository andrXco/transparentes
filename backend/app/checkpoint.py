import re
from datetime import UTC, datetime

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.application.checkpoint import ChainAnchor, CheckpointManifest, checkpoint_root, read_manifest, support_ref
from app.event_integrity import HASHER, verify_event_chains


class CheckpointError(ValueError):
    pass


def check_local_chains(connection: Connection) -> None:
    failure = verify_event_chains(connection)
    if failure:
        raise CheckpointError(f"Fallo de integridad: {failure}")


def export_manifest(connection: Connection) -> bytes:
    check_local_chains(connection)
    cutoff = datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")
    rows = connection.execute(text("SELECT support_id, sequence, event_hash FROM support_event_head"))
    chains = sorted(
        (ChainAnchor(support_ref=support_ref(HASHER, row.support_id), sequence=row.sequence, head=row.event_hash)
         for row in rows),
        key=lambda chain: chain.support_ref,
    )
    return CheckpointManifest(
        version=1, cutoff_at=cutoff,
        chain_count=len(chains), chains=chains, root=checkpoint_root(HASHER, chains),
    ).canonical_bytes()


def authenticate_manifest(payload: bytes, signature: bytes, public_key: str | None) -> CheckpointManifest:
    try:
        if not re.fullmatch(r"[0-9a-fA-F]{64}", public_key or ""):
            raise ValueError
        key = Ed25519PublicKey.from_public_bytes(bytes.fromhex(public_key))
    except ValueError as exc:
        raise CheckpointError("Configura TRANSPARENTES_CHECKPOINT_PUBLIC_KEY con 64 caracteres hexadecimales.") from exc
    try:
        key.verify(signature, payload)
    except InvalidSignature as exc:
        raise CheckpointError("La firma Ed25519 no es válida.") from exc
    try:
        return read_manifest(HASHER, payload)
    except ValidationError as exc:
        raise CheckpointError("El esquema del manifiesto no es válido.") from exc
    except ValueError as exc:
        raise CheckpointError(str(exc)) from exc


def verify_checkpoint(connection: Connection, manifest: CheckpointManifest) -> None:
    check_local_chains(connection)
    # Resolve all opaque references against the same SQLite read snapshot.
    supports = {
        support_ref(HASHER, support_id): support_id
        for support_id in connection.execute(text("SELECT id FROM support")).scalars()
    }
    for anchor in manifest.chains:
        support_id = supports.get(anchor.support_ref)
        if support_id is None:
            raise CheckpointError("Falta un apoyo certificado.")
        current = connection.execute(text("""
            SELECT event_hash FROM support_event
            WHERE support_id = :support_id AND sequence = :sequence
        """), {"support_id": support_id, "sequence": anchor.sequence}).scalar_one_or_none()
        if current != anchor.head:
            raise CheckpointError("La cadena actual no conserva el prefijo certificado.")
