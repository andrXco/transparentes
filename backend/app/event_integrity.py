from collections.abc import Mapping

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.adapters.outbound.event_hasher import Sha256EventHasher
from app.application.event_hasher import HASH_VERSION, EventHasher, canonical_event_v1

HASHER: EventHasher = Sha256EventHasher()


def event_hash(event: Mapping, previous_hash: str | None) -> str:
    return HASHER.digest(canonical_event_v1(event, previous_hash))


def save_head(connection: Connection, support_id: str, sequence: int, digest: str) -> None:
    connection.execute(text("""
        INSERT INTO support_event_head (support_id, sequence, event_hash)
        VALUES (:support_id, :sequence, :event_hash)
        ON CONFLICT (support_id) DO UPDATE SET
            sequence = excluded.sequence, event_hash = excluded.event_hash
    """), {"support_id": support_id, "sequence": sequence, "event_hash": digest})


def verify_event_chains(connection: Connection) -> str | None:
    """Return the first failure without exposing event contents or identifiers."""
    rows = connection.execute(text("""
        SELECT s.id AS chain_id, h.sequence AS head_sequence, h.event_hash AS head_hash, e.*
        FROM support AS s
        LEFT JOIN support_event_head AS h ON h.support_id = s.id
        LEFT JOIN support_event AS e ON e.support_id = s.id
        ORDER BY s.id, e.sequence
    """)).mappings()
    chain_id, sequence, previous_hash = None, 0, None
    head_sequence, head_hash = None, None
    for event in rows:
        if chain_id != event["chain_id"]:
            if chain_id is not None and (sequence, previous_hash) != (head_sequence, head_hash):
                return "La cabeza no coincide con el último evento."
            chain_id, sequence, previous_hash = event["chain_id"], 0, None
            head_sequence, head_hash = event["head_sequence"], event["head_hash"]
        if event["sequence"] != sequence + 1:
            return f"Falta un evento o la secuencia es inválida en la posición {sequence + 1}."
        sequence += 1
        if event["hash_version"] != HASH_VERSION:
            return f"Versión de hash inválida en la posición {sequence}."
        if event["previous_hash"] != previous_hash or event["event_hash"] != event_hash(event, previous_hash):
            return f"Hash inválido en la posición {sequence}."
        previous_hash = event["event_hash"]
    if chain_id is not None and (sequence, previous_hash) != (head_sequence, head_hash):
        return "La cabeza no coincide con el último evento."
    return None
