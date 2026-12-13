import re
from datetime import UTC, datetime
from hashlib import sha256
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, ValidationError
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.engine import Connection

from app.adapters.outbound.checkpoint_store import LocalCheckpointStore
from app.application.checkpoint import CheckpointManifest, read_manifest
from app.checkpoint import authenticate_manifest, verify_checkpoint
from app.config import InstitutionalCredential, Settings
from app.errors import ApiError, error_responses
from app.event_integrity import HASHER, verify_event_chains
from app.institution_auth import institution_actor
from app.unit_of_work import UnitOfWork

router = APIRouter()
Actor = Annotated[InstitutionalCredential, Depends(institution_actor)]
GENERIC_FAILURE = "verification_failed"


class CheckpointStatus(BaseModel):
    cutoff_at: str | None
    public_key_fingerprint: str | None
    verified: bool
    reason: Literal["verification_failed"] | None


class IntegrityStatus(BaseModel):
    chains_ok: bool
    checked_at: datetime
    chains: int
    reason: Literal["verification_failed"] | None
    checkpoint: CheckpointStatus | None


def _public_key_fingerprint(public_key: str) -> str | None:
    if re.fullmatch(r"[0-9a-fA-F]{64}", public_key) is None:
        return None
    decoded = bytes.fromhex(public_key)
    if len(decoded) != 32:
        return None
    return sha256(decoded).hexdigest()[:16]


def _checkpoint_status(connection: Connection, settings: Settings) -> CheckpointStatus | None:
    public_key = settings.checkpoint_public_key
    manifest_path = settings.checkpoint_manifest_file
    signature_path = settings.checkpoint_signature_file
    if not public_key or manifest_path is None or signature_path is None:
        return None

    store = LocalCheckpointStore()
    manifest: CheckpointManifest | None = None
    fingerprint = _public_key_fingerprint(public_key)
    try:
        payload = store.read(str(manifest_path))
        # Keep the signed cutoff available for display, even if signature verification fails.
        manifest = read_manifest(HASHER, payload)
        signature = store.read(str(signature_path))
        authenticated = authenticate_manifest(payload, signature, public_key)
        verify_checkpoint(connection, authenticated)
    except (OSError, ValueError, ValidationError):
        return CheckpointStatus(
            cutoff_at=manifest.cutoff_at if manifest else None,
            public_key_fingerprint=fingerprint,
            verified=False,
            reason=GENERIC_FAILURE,
        )

    return CheckpointStatus(
        cutoff_at=authenticated.cutoff_at,
        public_key_fingerprint=fingerprint,
        verified=True,
        reason=None,
    )


@router.get(
    "/v1/integrity",
    operation_id="getIntegrityStatus",
    responses=error_responses(401, 503),
)
def get_integrity_status(actor: Actor, request: Request) -> IntegrityStatus:
    checked_at = datetime.now(UTC)
    try:
        with UnitOfWork(request.app.state.engine).read() as connection:
            chains = connection.execute(text("SELECT COUNT(*) FROM support")).scalar_one()
            failure = verify_event_chains(connection)
            checkpoint = _checkpoint_status(connection, request.app.state.settings)
    except SQLAlchemyError as exc:
        raise ApiError(503, "unavailable") from exc

    return IntegrityStatus(
        chains_ok=failure is None,
        checked_at=checked_at,
        chains=chains,
        reason=None if failure is None else GENERIC_FAILURE,
        checkpoint=checkpoint,
    )
