import json
from collections.abc import Mapping
from typing import Protocol

HASH_VERSION = 1
PROTECTED_FIELDS = (
    "id", "support_id", "sequence", "type", "actor_id", "channel", "municipality",
    "source_record_id", "occurred_at", "recorded_at", "amount_cop",
    "corrects_event_id", "reason", "recovery_result",
)


class EventHasher(Protocol):
    def digest(self, payload: bytes) -> str: ...


def canonical_event_v1(event: Mapping, previous_hash: str | None) -> bytes:
    payload = {field: event[field] for field in PROTECTED_FIELDS}
    payload.update(version=1, previous_hash=previous_hash)
    return json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False,
    ).encode("utf-8")
