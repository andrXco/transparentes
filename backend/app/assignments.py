"""Auditable assignment of supports to officials of the owning entity (#89)."""

from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.config import InstitutionalCredential, Settings
from app.errors import ApiError
from app.support_models import Identifier
from app.supports import support_for_institution, utc_timestamp


class AssignmentInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # Required and nullable: null removes the current assignment.
    assigned_to: Identifier | None


class SupportAssignment(BaseModel):
    support_id: UUID
    assigned_to: Identifier | None
    assigned_by: Identifier
    assigned_at: AwareDatetime


class Official(BaseModel):
    actor_id: Identifier
    display_name: Annotated[str, Field(min_length=1, max_length=80)] | None = None


class OfficialList(BaseModel):
    items: list[Official]


def officials(settings: Settings, organization_id: str) -> OfficialList:
    return OfficialList(items=sorted(
        (
            Official(actor_id=credential.actor_id, display_name=credential.display_name)
            for credential in settings.institution_credentials
            if credential.organization_id == organization_id
        ),
        key=lambda official: official.actor_id,
    ))


def current_assignee(connection: Connection, support_id: str) -> str | None:
    return connection.execute(
        text("""
            SELECT assigned_to FROM support_assignment
            WHERE support_id = :support_id ORDER BY sequence DESC LIMIT 1
        """),
        {"support_id": support_id},
    ).scalar_one_or_none()


def assign_support(
    connection: Connection,
    settings: Settings,
    actor: InstitutionalCredential,
    support_id: str,
    data: AssignmentInput,
) -> SupportAssignment:
    support = support_for_institution(connection, support_id, actor.organization_id)
    colleagues = {official.actor_id for official in officials(settings, actor.organization_id).items}
    if data.assigned_to is not None and data.assigned_to not in colleagues:
        raise ApiError(422, "invalid_request")
    if current_assignee(connection, support["id"]) == data.assigned_to:
        raise ApiError(409, "invalid_transition")

    assignment = {
        "support_id": support["id"],
        "assigned_to": data.assigned_to,
        "assigned_by": actor.actor_id,
        "assigned_at": utc_timestamp(datetime.now(UTC)),
    }
    connection.execute(
        text("""
            INSERT INTO support_assignment (support_id, assigned_to, assigned_by, assigned_at)
            VALUES (:support_id, :assigned_to, :assigned_by, :assigned_at)
        """),
        assignment,
    )
    return SupportAssignment(**assignment)
