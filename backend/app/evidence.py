"""Evidence files for delivery events (#88).

Files are stored on the persistent volume under their SHA-256 and linked to an event in
`delivery_evidence`. Nothing here touches support_event, canonical_event_v1 or the hash
chain: evidence is supporting material, not part of the event history.
"""

import os
from collections.abc import Mapping
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import BinaryIO, Literal
from uuid import UUID, uuid4

from pydantic import AwareDatetime, BaseModel, Field
from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.errors import ApiError

MAX_EVIDENCE_BYTES = 5 * 1024 * 1024
# Only events that record a delivery can carry evidence of it.
EVIDENCE_EVENT_TYPES = ("delivered", "corrected")
MediaType = Literal["application/pdf", "image/jpeg", "image/png"]
EXTENSIONS: dict[str, str] = {"application/pdf": "pdf", "image/jpeg": "jpg", "image/png": "png"}
SIGNATURES: tuple[tuple[bytes, MediaType], ...] = (
    (b"%PDF-", "application/pdf"),
    (b"\xff\xd8\xff", "image/jpeg"),
    (b"\x89PNG\r\n\x1a\n", "image/png"),
)
CHUNK = 64 * 1024


class Evidence(BaseModel):
    evidence_id: UUID
    sha256: str = Field(pattern="^[0-9a-f]{64}$")
    media_type: MediaType
    size_bytes: int = Field(ge=1, le=MAX_EVIDENCE_BYTES)
    uploaded_at: AwareDatetime


def detect_media_type(head: bytes) -> MediaType:
    """Trust the file signature, never the declared Content-Type or file name."""
    for signature, media_type in SIGNATURES:
        if head.startswith(signature):
            return media_type
    raise ApiError(422, "invalid_request")


def read_limited(stream: BinaryIO) -> bytes:
    data = bytearray()
    while chunk := stream.read(CHUNK):
        data += chunk
        if len(data) > MAX_EVIDENCE_BYTES:
            raise ApiError(413, "invalid_request")
    if not data:
        raise ApiError(422, "invalid_request")
    return bytes(data)


def store_file(directory: Path, digest: str, data: bytes) -> Path:
    """Write once, atomically, under the content hash. Re-uploading the same bytes is a no-op.

    An unwritable evidence directory (for example a volume created before #88) is reported
    as unavailable instead of an internal error; LOCAL.md has the one-time fix.
    """
    target = directory / digest
    try:
        directory.mkdir(parents=True, exist_ok=True)
        if target.is_file():
            return target
        with NamedTemporaryFile(dir=directory, prefix=".upload-", delete=False) as temporary:
            temporary.write(data)
            temporary.flush()
            os.fsync(temporary.fileno())
        os.replace(temporary.name, target)
    except OSError as error:
        raise ApiError(503, "unavailable") from error
    return target


def event_for_support(connection: Connection, support: Mapping, event_id: str) -> Mapping:
    event = connection.execute(
        text("SELECT id, type FROM support_event WHERE id = :event_id AND support_id = :support_id"),
        {"event_id": event_id, "support_id": support["id"]},
    ).mappings().one_or_none()
    if event is None:
        raise ApiError(404, "not_found")
    return event


def attach_evidence(
    connection: Connection, directory: Path, event: Mapping, actor_id: str, data: bytes,
) -> Evidence:
    if event["type"] not in EVIDENCE_EVENT_TYPES:
        raise ApiError(409, "invalid_transition")
    media_type = detect_media_type(data[:16])
    digest = sha256(data).hexdigest()
    existing = connection.execute(
        text("""
            SELECT id AS evidence_id, sha256, media_type, size_bytes, uploaded_at
            FROM delivery_evidence WHERE event_id = :event_id AND sha256 = :sha256
        """),
        {"event_id": event["id"], "sha256": digest},
    ).mappings().one_or_none()
    store_file(directory, digest, data)
    if existing is not None:
        return Evidence.model_validate(existing)
    record = {
        "evidence_id": str(uuid4()), "event_id": event["id"], "sha256": digest,
        "media_type": media_type, "size_bytes": len(data), "uploaded_by": actor_id,
        "uploaded_at": datetime.now(UTC).isoformat(timespec="microseconds"),
    }
    connection.execute(
        text("""
            INSERT INTO delivery_evidence
                (id, event_id, sha256, media_type, size_bytes, uploaded_by, uploaded_at)
            VALUES (:evidence_id, :event_id, :sha256, :media_type, :size_bytes, :uploaded_by, :uploaded_at)
        """),
        record,
    )
    return Evidence.model_validate(record)


def evidence_for_event(connection: Connection, event: Mapping, evidence_id: str) -> Mapping:
    evidence = connection.execute(
        text("""
            SELECT id, sha256, media_type, size_bytes FROM delivery_evidence
            WHERE id = :evidence_id AND event_id = :event_id
        """),
        {"evidence_id": evidence_id, "event_id": event["id"]},
    ).mappings().one_or_none()
    if evidence is None:
        raise ApiError(404, "not_found")
    return evidence


def verified_file(directory: Path, evidence: Mapping) -> Path:
    """Serve a file only if its bytes still match the recorded SHA-256."""
    path = directory / evidence["sha256"]
    if not path.is_file():
        raise ApiError(503, "unavailable")
    digest = sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(CHUNK):
            digest.update(chunk)
    if digest.hexdigest() != evidence["sha256"]:
        raise ApiError(503, "unavailable")
    return path


def evidence_hashes(connection: Connection, support_id: str) -> list[str]:
    """What the holder may see: the fingerprints of the evidence, never the files."""
    return list(connection.execute(
        text("""
            SELECT e.sha256 FROM delivery_evidence AS e
            JOIN support_event AS ev ON ev.id = e.event_id
            WHERE ev.support_id = :support_id
            ORDER BY ev.sequence, e.uploaded_at, e.id
        """),
        {"support_id": support_id},
    ).scalars())
