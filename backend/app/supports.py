from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Protocol
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.config import InstitutionalCredential
from app.application.event_hasher import HASH_VERSION
from app.errors import ApiError
from app.event_integrity import event_hash, save_head
from app.support_models import EventInput, InstitutionEvent, Support, SupportInput

TRANSITIONS = {
    ("registered", "review_started"): "under_review",
    ("under_review", "approved"): "approved",
    ("under_review", "rejected"): "rejected",
    ("approved", "delivered"): "delivered",
    ("delivered", "corrected"): "delivered",
    ("delivered", "recovery_reported"): "delivered",
}


class DeliveryReview(Protocol):
    def __call__(self, connection: Connection, support_id: str, event: EventInput) -> bool:
        """Return whether delivery may proceed using the caller's open transaction."""
        ...


def utc_timestamp(value: datetime) -> str:
    return value.astimezone(UTC).isoformat(timespec="microseconds")


def support_for_institution(
    connection: Connection, support_id: str, organization_id: str
) -> Mapping:
    support = connection.execute(
        text("""
            SELECT s.*
            FROM support AS s JOIN program AS p ON p.id = s.program_id
            WHERE s.id = :id AND p.organization_id = :organization_id
        """),
        {"id": support_id, "organization_id": organization_id},
    ).mappings().one_or_none()
    if support is None:
        raise ApiError(404, "not_found")
    return support


def create_support(
    connection: Connection, actor: InstitutionalCredential, data: SupportInput
) -> Support:
    source = data.source.model_dump()
    if source["organization_id"] != actor.organization_id:
        raise ApiError(403, "forbidden")

    param = data.model_dump(mode="json", exclude={"source", "occurred_at"})
    program_owner = connection.execute(
        text("SELECT organization_id FROM program WHERE id = :program_id"), param
    ).scalar_one_or_none()
    if program_owner is None:
        raise ApiError(404, "not_found")
    if program_owner != actor.organization_id:
        raise ApiError(403, "forbidden")

    references_exist = connection.execute(
        text("""
            SELECT EXISTS (SELECT 1 FROM merchant WHERE id = :merchant_id)
               AND EXISTS (SELECT 1 FROM municipality WHERE divipola = :municipality)
        """), param
    ).scalar_one()
    if not references_exist:
        raise ApiError(404, "not_found")

    existing_origin = connection.execute(
        text("""
            SELECT id FROM source_record
            WHERE organization_id = :organization_id AND system = :system
              AND external_id = :external_id
        """), source
    ).scalar_one_or_none()
    if existing_origin:
        raise ApiError(409, "origin_conflict")

    support = dict(param, id=str(uuid4()), case_id=str(uuid4()), status="registered")
    connection.execute(
        text("""
            INSERT INTO support (id, case_id, merchant_id, program_id, municipality, support_type, status)
            VALUES (:id, :case_id, :merchant_id, :program_id, :municipality, :support_type, :status)
        """), support
    )
    source_id = str(uuid4())
    connection.execute(
        text("""
            INSERT INTO source_record
                (id, support_id, merchant_id, organization_id, municipality, system, external_id, ingested_at)
            VALUES (:id, :support_id, :merchant_id, :organization_id, :municipality, :system, :external_id, :ingested_at)
        """),
        dict(source, id=source_id, support_id=support["id"], merchant_id=param["merchant_id"],
             municipality=param["municipality"], ingested_at=utc_timestamp(datetime.now(UTC))),
    )
    insert_event(
        connection, support, "registered", actor.actor_id, "institution",
        data.occurred_at, source_id=source_id,
    )
    return Support.model_validate(support)


def insert_event(
    connection: Connection,
    support: Mapping,
    event_type: str,
    actor_id: str,
    channel: str,
    occurred_at: datetime,
    *,
    source_id: str | None = None,
    amount_cop: int | None = None,
    corrects_event_id: str | None = None,
    reason: str | None = None,
    recovery_result: str | None = None,
) -> dict:
    head = connection.execute(
        text("SELECT sequence, event_hash FROM support_event_head WHERE support_id = :id"),
        support,
    ).one_or_none()
    last = connection.execute(text("""
        SELECT sequence, event_hash FROM support_event
        WHERE support_id = :id ORDER BY sequence DESC LIMIT 1
    """), support).one_or_none()
    if head != last or (head is None and event_type != "registered"):
        raise ApiError(503, "unavailable")
    sequence, previous_hash = (1, None) if head is None else (head.sequence + 1, head.event_hash)
    event = {
        "id": str(uuid4()), "support_id": support["id"], "sequence": sequence,
        "type": event_type, "actor_id": actor_id, "channel": channel,
        "municipality": support["municipality"], "source_record_id": source_id,
        "occurred_at": utc_timestamp(occurred_at), "recorded_at": utc_timestamp(datetime.now(UTC)),
        "amount_cop": amount_cop, "corrects_event_id": corrects_event_id,
        "reason": reason, "recovery_result": recovery_result,
    }
    digest = event_hash(event, previous_hash)
    event.update(hash_version=HASH_VERSION, previous_hash=previous_hash, event_hash=digest)
    connection.execute(
        text("""
            INSERT INTO support_event
                (id, support_id, sequence, type, actor_id, channel, municipality, source_record_id,
                 occurred_at, recorded_at, amount_cop, corrects_event_id, reason, recovery_result,
                 hash_version, previous_hash, event_hash)
            VALUES
                (:id, :support_id, :sequence, :type, :actor_id, :channel, :municipality, :source_record_id,
                 :occurred_at, :recorded_at, :amount_cop, :corrects_event_id, :reason, :recovery_result,
                 :hash_version, :previous_hash, :event_hash)
        """), event
    )
    save_head(connection, support["id"], sequence, digest)
    return event


def append_event(
    connection: Connection,
    support: Mapping,
    actor: InstitutionalCredential,
    data: EventInput,
    delivery_review: DeliveryReview | None,
) -> InstitutionEvent | None:
    next_status = TRANSITIONS.get((support["status"], data.type))
    if next_status is None:
        raise ApiError(409, "invalid_transition")

    correction = str(data.corrects_event_id) if data.corrects_event_id is not None else None
    if data.type == "corrected":
        if correction is None or not (data.reason or "").strip() or data.amount_cop is None:
            raise ApiError(422, "invalid_request")
        correctable = connection.execute(
            text("""
                SELECT id FROM support_event WHERE support_id = :id
                  AND type IN ('delivered', 'corrected') ORDER BY sequence DESC LIMIT 1
            """), support
        ).scalar_one_or_none()
        if correctable != correction:
            raise ApiError(409, "invalid_transition")
    elif correction is not None:
        raise ApiError(422, "invalid_request")
    if (data.type == "recovery_reported") != (data.recovery_result is not None):
        raise ApiError(422, "invalid_request")
    if data.amount_cop is not None and data.type not in {"delivered", "corrected"}:
        raise ApiError(422, "invalid_request")

    origin = connection.execute(
        text("""
            SELECT sr.id, sr.organization_id, sr.system, sr.external_id
            FROM support_event AS se JOIN source_record AS sr ON sr.id = se.source_record_id
            WHERE se.support_id = :id AND se.sequence = 1
        """), support
    ).mappings().one_or_none()
    if origin is None:
        raise ApiError(503, "unavailable")

    if data.type == "delivered":
        if delivery_review is None:
            raise ApiError(503, "unavailable")
        if not delivery_review(connection, support["id"], data):
            return None

    event = insert_event(
        connection, support, data.type, actor.actor_id, "institution", data.occurred_at,
        source_id=origin["id"], amount_cop=data.amount_cop, corrects_event_id=correction,
        reason=data.reason, recovery_result=data.recovery_result,
    )
    connection.execute(
        text("UPDATE support SET status = :status WHERE id = :id"),
        {"id": support["id"], "status": next_status},
    )
    source = dict(origin)
    del source["id"]
    return InstitutionEvent.model_validate(dict(event, source=source))
