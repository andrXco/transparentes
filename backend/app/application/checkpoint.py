import json
from datetime import datetime
from typing import Annotated, Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.application.event_hasher import EventHasher

Digest = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
Cutoff = Annotated[str, Field(pattern=r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$")]
SUPPORT_REF_DOMAIN = b"transparentes.checkpoint.support.v1\x00"


class CheckpointStore(Protocol):
    def save(self, destination: str, manifest: bytes) -> None: ...

    def read(self, source: str) -> bytes: ...


class ChainAnchor(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    support_ref: Digest
    sequence: Annotated[int, Field(ge=1)]
    head: Digest


class CheckpointManifest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    version: Literal[1]
    cutoff_at: Cutoff
    chain_count: Annotated[int, Field(ge=0)]
    chains: list[ChainAnchor]
    root: Digest

    @field_validator("cutoff_at")
    @classmethod
    def valid_date(cls, value: str) -> str:
        datetime.fromisoformat(value)
        return value

    def canonical_bytes(self) -> bytes:
        return canonical_json(self.model_dump())


def canonical_json(value: object) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False,
    ).encode("utf-8")


def support_ref(hasher: EventHasher, support_id: str) -> str:
    return hasher.digest(SUPPORT_REF_DOMAIN + support_id.encode("utf-8"))


def checkpoint_root(hasher: EventHasher, chains: list[ChainAnchor]) -> str:
    return hasher.digest(canonical_json([chain.model_dump() for chain in chains]))


def read_manifest(hasher: EventHasher, payload: bytes) -> CheckpointManifest:
    manifest = CheckpointManifest.model_validate_json(payload)
    ids = [chain.support_ref for chain in manifest.chains]
    if manifest.canonical_bytes() != payload or ids != sorted(set(ids)):
        raise ValueError("El manifiesto no está en el formato canónico.")
    if manifest.chain_count != len(ids) or manifest.root != checkpoint_root(hasher, manifest.chains):
        raise ValueError("El conteo o la raíz del manifiesto no coincide.")
    return manifest
