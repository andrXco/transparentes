from collections.abc import Mapping
from datetime import UTC, datetime
from hashlib import sha256
from secrets import token_urlsafe
from typing import Annotated
from uuid import UUID, uuid4

from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.config import Settings
from app.errors import ApiError
from app.evidence import evidence_hashes
from app.identity import SyntheticIdentity, identity_key, merchant_id_by_identity
from app.support_models import Municipality, Status, SupportType, VisibleEvent
from app.supports import insert_event


class MerchantRegistration(BaseModel):
    merchant_id: UUID
    access_token: str


class OwnSupport(BaseModel):
    case_id: UUID
    municipality: Municipality
    support_type: SupportType
    status: Status
    events: list[VisibleEvent]
    # Holders see how many files back their deliveries and their fingerprints, never the files.
    evidence_count: Annotated[int, Field(ge=0)] = 0
    evidence_sha256: list[str] = []


def token_digest(token: str) -> str:
    return sha256(token.encode("utf-8")).hexdigest()


def register_merchant(
    connection: Connection, identity: SyntheticIdentity, settings: Settings
) -> MerchantRegistration:
    key_version, fingerprint = identity_key(identity, settings)
    if merchant_id_by_identity(connection, key_version, fingerprint) is not None:
        raise ApiError(409, "already_registered")

    merchant_id = uuid4()
    connection.execute(
        text("INSERT INTO merchant (id, identity_digest, key_version) VALUES (:id, :digest, :version)"),
        {"id": str(merchant_id), "digest": fingerprint, "version": key_version},
    )
    return issue_merchant_access(connection, merchant_id)


def issue_merchant_access(connection: Connection, merchant_id: UUID) -> MerchantRegistration:
    access_token = token_urlsafe(32)
    connection.execute(
        text("INSERT INTO merchant_access (merchant_id, token_digest) VALUES (:id, :digest)"),
        {"id": str(merchant_id), "digest": token_digest(access_token)},
    )
    return MerchantRegistration(merchant_id=merchant_id, access_token=access_token)


def verify_support_identity(
    connection: Connection, support: Mapping, identity: SyntheticIdentity, settings: Settings,
) -> None:
    version, fingerprint = identity_key(identity, settings)
    match = connection.execute(
        text("""
            SELECT 1 FROM merchant
            WHERE id = :id AND key_version = :version AND identity_digest = :digest
        """),
        {"id": support["merchant_id"], "version": version, "digest": fingerprint},
    ).scalar_one_or_none()
    if match is None:
        raise ApiError(404, "not_found")


def own_support(connection: Connection, case_id: UUID, token: str) -> Mapping:
    merchant_id = connection.execute(
        text("SELECT merchant_id FROM merchant_access WHERE token_digest = :digest"),
        {"digest": token_digest(token)},
    ).scalar_one_or_none()
    if merchant_id is None:
        raise ApiError(401, "unauthenticated")
    support = connection.execute(
        text("""
            SELECT id, merchant_id, case_id, municipality, support_type, status
            FROM support WHERE merchant_id = :merchant_id AND case_id = :case_id
        """),
        {"merchant_id": merchant_id, "case_id": str(case_id)},
    ).mappings().one_or_none()
    if support is None:
        raise ApiError(404, "not_found")
    return support


def private_history(connection: Connection, support: Mapping) -> OwnSupport:
    events = connection.execute(
        text("""
            SELECT type, occurred_at, recorded_at, amount_cop, recovery_result
            FROM support_event WHERE support_id = :id ORDER BY sequence
        """),
        support,
    ).mappings()
    hashes = evidence_hashes(connection, support["id"])
    return OwnSupport.model_validate(dict(
        support, events=[dict(event) for event in events],
        evidence_count=len(hashes), evidence_sha256=hashes,
    ))


def confirm_delivery(connection: Connection, support: Mapping) -> VisibleEvent:
    if support["status"] != "delivered":
        raise ApiError(409, "invalid_transition")
    confirmed = connection.execute(
        text("""
            SELECT type, occurred_at, recorded_at FROM support_event
            WHERE support_id = :id AND type = 'merchant_confirmed'
        """), support
    ).mappings().one_or_none()
    if confirmed is None:
        confirmed = insert_event(
            connection, support, "merchant_confirmed", support["merchant_id"], "merchant",
            datetime.now(UTC),
        )
    return VisibleEvent.model_validate(confirmed)
