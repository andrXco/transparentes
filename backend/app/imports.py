from collections.abc import Iterable, Mapping
from datetime import datetime
from typing import Annotated, Any, Literal, Protocol
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import text
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.exc import SQLAlchemyError

from app.config import Settings
from app.errors import ApiError
from app.identity import SyntheticIdentity, identity_key, merchant_id_by_identity
from app.support_models import Identifier, Municipality, Source, SupportInput, SupportType, Timestamp
from app.supports import create_support
from app.unit_of_work import UnitOfWork

MAX_ROWS = 500


class Actor(Protocol):
    actor_id: str
    organization_id: str


class ImportRow(BaseModel):
    model_config = ConfigDict(extra="forbid")

    identity: SyntheticIdentity
    program_id: Identifier
    municipality: Municipality
    support_type: SupportType
    source: Source
    occurred_at: Timestamp


class ImportBatch(BaseModel):
    rows: Annotated[list[dict[str, Any]], Field(min_length=1, max_length=MAX_ROWS)]


class ImportResult(BaseModel):
    row: Annotated[int, Field(ge=1)]
    status: Literal["created", "unchanged", "rejected", "retryable"]
    support_id: UUID | None = None
    error_code: str | None = None


class ImportResults(BaseModel):
    rows: list[ImportResult]


def existing_support(connection: Connection, source: Mapping) -> Mapping | None:
    return connection.execute(
        text("""
            SELECT s.id, s.merchant_id, s.program_id, s.municipality, s.support_type,
                   e.occurred_at
            FROM source_record AS sr
            LEFT JOIN support AS s ON s.id = sr.support_id
            LEFT JOIN support_event AS e ON e.support_id = s.id AND e.sequence = 1
                AND e.type = 'registered' AND e.source_record_id = sr.id
            WHERE sr.organization_id = :organization_id AND sr.system = :system
              AND sr.external_id = :external_id
        """), source
    ).mappings().one_or_none()


def resolve_merchant(connection: Connection, identity: SyntheticIdentity, settings: Settings) -> str:
    key_version, fingerprint = identity_key(identity, settings)
    merchant_id = merchant_id_by_identity(connection, key_version, fingerprint)
    if merchant_id is None:
        merchant_id = str(uuid4())
        connection.execute(
            text("INSERT INTO merchant (id, identity_digest, key_version) VALUES (:id, :digest, :version)"),
            {"id": merchant_id, "digest": fingerprint, "version": key_version},
        )
    return merchant_id


def import_row(
    connection: Connection, actor: Actor, row: ImportRow, settings: Settings
) -> tuple[str, str]:
    source = row.source.model_dump()
    if source["organization_id"] != actor.organization_id:
        raise ApiError(403, "forbidden")

    existing = existing_support(connection, source)
    if existing is not None:
        key_version, fingerprint = identity_key(row.identity, settings)
        merchant_id = merchant_id_by_identity(connection, key_version, fingerprint)
        if (
            merchant_id is None
            or existing["merchant_id"] != merchant_id
            or existing["program_id"] != row.program_id
            or existing["municipality"] != row.municipality
            or existing["support_type"] != row.support_type
            or existing["occurred_at"] is None
            or datetime.fromisoformat(existing["occurred_at"]) != row.occurred_at
        ):
            raise ApiError(409, "origin_conflict")
        return "unchanged", existing["id"]

    merchant_id = resolve_merchant(connection, row.identity, settings)
    support = create_support(
        connection, actor,
        SupportInput.model_validate(
            dict(row.model_dump(mode="json", exclude={"identity"}), merchant_id=merchant_id)
        ),
    )
    return "created", str(support.id)


def import_rows(
    engine: Engine, actor: Actor, rows: Iterable[Mapping[str, Any]], settings: Settings
) -> ImportResults:
    """Import each row in its own unit of work so one failure never undoes another row."""
    results = []
    for number, raw in enumerate(rows, start=1):
        try:
            row = ImportRow.model_validate(raw)
        except ValidationError:
            results.append(ImportResult(row=number, status="rejected", error_code="invalid_request"))
            continue
        try:
            with UnitOfWork(engine).write() as connection:
                status, support_id = import_row(connection, actor, row, settings)
        except ApiError as error:
            status = "retryable" if error.status == 503 else "rejected"
            results.append(ImportResult(row=number, status=status, error_code=error.code))
        except SQLAlchemyError:
            results.append(ImportResult(row=number, status="retryable", error_code="unavailable"))
        else:
            results.append(ImportResult(row=number, status=status, support_id=support_id))
    return ImportResults(rows=results)
