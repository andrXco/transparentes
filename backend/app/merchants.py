from collections.abc import Mapping
from datetime import UTC, datetime
from hashlib import sha256
from secrets import token_urlsafe
from typing import Annotated
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.config import PilotMunicipality, Settings
from app.errors import ApiError
from app.evidence import evidence_hashes
from app.identity import SyntheticIdentity, identity_key, merchant_id_by_identity
from app.support_models import (
    CitizenSupportType, EconomicActivity, Municipality, Status, SupportType, VisibleEvent,
)
from app.supports import insert_event, utc_timestamp

CITIZEN_SYSTEM = "canal-ciudadano"
OPEN_REQUEST_LIMIT = 3


class MerchantRegistrationInput(SyntheticIdentity):
    """Identity plus an optional, closed-list characterization; never sensitive data."""

    municipality: PilotMunicipality | None = None
    economic_activity: EconomicActivity | None = None


class CitizenSupportInput(BaseModel):
    """The receiving program and entity come from configuration, never from the client."""

    model_config = ConfigDict(extra="forbid")

    municipality: PilotMunicipality
    support_type: CitizenSupportType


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
    connection: Connection, identity: MerchantRegistrationInput, settings: Settings
) -> MerchantRegistration:
    key_version, fingerprint = identity_key(identity, settings)
    if merchant_id_by_identity(connection, key_version, fingerprint) is not None:
        raise ApiError(409, "already_registered")

    merchant_id = uuid4()
    connection.execute(
        text("INSERT INTO merchant (id, identity_digest, key_version) VALUES (:id, :digest, :version)"),
        {"id": str(merchant_id), "digest": fingerprint, "version": key_version},
    )
    profile = identity.model_dump(include={"municipality", "economic_activity"})
    if any(profile.values()):
        connection.execute(
            text("""
                INSERT INTO merchant_profile (merchant_id, municipality, economic_activity)
                VALUES (:merchant_id, :municipality, :economic_activity)
            """),
            dict(profile, merchant_id=str(merchant_id)),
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


def merchant_for_token(connection: Connection, token: str) -> str:
    merchant_id = connection.execute(
        text("SELECT merchant_id FROM merchant_access WHERE token_digest = :digest"),
        {"digest": token_digest(token)},
    ).scalar_one_or_none()
    if merchant_id is None:
        raise ApiError(401, "unauthenticated")
    return merchant_id


def own_support(connection: Connection, case_id: UUID, token: str) -> Mapping:
    merchant_id = merchant_for_token(connection, token)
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


def receiving_program(
    connection: Connection, municipality: str, settings: Settings
) -> tuple[str, str]:
    """Resolve the configured program and require an entity that covers the municipality."""
    program_id = settings.citizen_programs.get(municipality)
    if program_id is None:
        raise ApiError(503, "unavailable")
    organization_id = connection.execute(
        text("""
            SELECT p.organization_id FROM program AS p
            WHERE p.id = :program_id
              AND EXISTS (SELECT 1 FROM municipality WHERE divipola = :municipality)
        """),
        {"program_id": program_id, "municipality": municipality},
    ).scalar_one_or_none()
    covered = any(
        credential.organization_id == organization_id and municipality in credential.municipalities
        for credential in settings.institution_credentials
    )
    if organization_id is None or not covered:
        raise ApiError(503, "unavailable")
    return program_id, organization_id


def create_own_support(
    connection: Connection, token: str, data: CitizenSupportInput, settings: Settings
) -> OwnSupport:
    merchant_id = merchant_for_token(connection, token)
    program_id, organization_id = receiving_program(connection, data.municipality, settings)
    open_requests = connection.execute(
        text("""
            SELECT count(*) FROM support AS s
            JOIN source_record AS sr ON sr.support_id = s.id AND sr.system = :system
            WHERE s.merchant_id = :merchant_id AND s.status IN ('registered', 'under_review')
        """),
        {"system": CITIZEN_SYSTEM, "merchant_id": merchant_id},
    ).scalar_one()
    if open_requests >= OPEN_REQUEST_LIMIT:
        raise ApiError(409, "open_request_limit")

    support = {
        "id": str(uuid4()), "case_id": str(uuid4()), "merchant_id": merchant_id,
        "program_id": program_id, "municipality": data.municipality,
        "support_type": data.support_type, "status": "registered",
    }
    connection.execute(
        text("""
            INSERT INTO support (id, case_id, merchant_id, program_id, municipality, support_type, status)
            VALUES (:id, :case_id, :merchant_id, :program_id, :municipality, :support_type, :status)
        """), support
    )
    now = datetime.now(UTC)
    source_id = str(uuid4())
    connection.execute(
        text("""
            INSERT INTO source_record
                (id, support_id, merchant_id, organization_id, municipality, system, external_id, ingested_at)
            VALUES (:id, :support_id, :merchant_id, :organization_id, :municipality, :system, :external_id, :ingested_at)
        """),
        {"id": source_id, "support_id": support["id"], "merchant_id": merchant_id,
         "organization_id": organization_id, "municipality": data.municipality,
         "system": CITIZEN_SYSTEM, "external_id": support["case_id"], "ingested_at": utc_timestamp(now)},
    )
    insert_event(connection, support, "registered", merchant_id, "merchant", now, source_id=source_id)
    return private_history(connection, support)
