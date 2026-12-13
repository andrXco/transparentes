from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.config import Settings
from app.errors import ApiError
from app.support_models import EventInput


class DuplicateAlert(BaseModel):
    alert_id: UUID
    reason_code: str
    status: Literal["pending", "resolved"]


class AlertResolutionInput(BaseModel):
    """Same decision as the institutional CLI: a written reason, never an eligibility verdict."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    reason: str = Field(min_length=1, max_length=500)


class DuplicateCheck(BaseModel):
    status: Literal["clear", "review_required"]
    alerts: list[DuplicateAlert]


@dataclass(frozen=True)
class SupportOccurrence:
    program_id: str
    support_type: str
    organization_id: str
    occurred_at: datetime


@dataclass(frozen=True)
class DuplicatePolicy:
    window: timedelta
    same_help: Callable[[SupportOccurrence, SupportOccurrence], bool]

    def __post_init__(self) -> None:
        if self.window < timedelta(0):
            raise ValueError("The duplicate review window cannot be negative")

    def matches(self, evaluated: SupportOccurrence, candidate: SupportOccurrence) -> bool:
        return (
            abs(evaluated.occurred_at - candidate.occurred_at) <= self.window
            and self.same_help(evaluated, candidate)
        )


def occurrence(row) -> SupportOccurrence:
    return SupportOccurrence(
        program_id=row["program_id"],
        support_type=row["support_type"],
        organization_id=row["organization_id"],
        occurred_at=datetime.fromisoformat(row["occurred_at"]),
    )


@dataclass(frozen=True)
class DuplicateReview:
    policy: DuplicatePolicy

    def __call__(self, connection: Connection, support_id: str, _event: EventInput) -> bool:
        return self.check(connection, support_id).status == "clear"

    def check(self, connection: Connection, support_id: str) -> DuplicateCheck:
        rows = connection.execute(
            text("""
                SELECT s.id, s.program_id, s.support_type, p.organization_id, e.occurred_at
                FROM support AS target
                JOIN support AS s ON s.merchant_id = target.merchant_id
                JOIN program AS p ON p.id = s.program_id
                JOIN support_event AS e ON e.support_id = s.id AND e.sequence = 1
                WHERE target.id = :support_id
            """),
            {"support_id": support_id},
        ).mappings().all()
        target = next((row for row in rows if row["id"] == support_id), None)
        if target is None:
            raise ApiError(503, "unavailable")

        evaluated = occurrence(target)
        for candidate in rows:
            if candidate["id"] != support_id and self.policy.matches(evaluated, occurrence(candidate)):
                connection.execute(
                    text("""
                        INSERT INTO duplicate_alert (id, support_id, candidate_id, reason_code)
                        VALUES (:id, :support_id, :candidate_id, 'possible_duplicate')
                        ON CONFLICT (support_id, candidate_id) DO NOTHING
                    """),
                    [
                        {"id": str(uuid4()), "support_id": source, "candidate_id": destination}
                        for source, destination in (
                            (support_id, candidate["id"]),
                            (candidate["id"], support_id),
                        )
                    ],
                )

        alerts = [
            DuplicateAlert.model_validate(row)
            for row in connection.execute(
                text("""
                    SELECT id AS alert_id, reason_code,
                           CASE WHEN resolution IS NULL THEN 'pending' ELSE 'resolved' END AS status
                    FROM duplicate_alert WHERE support_id = :support_id ORDER BY id
                """),
                {"support_id": support_id},
            ).mappings()
        ]
        status = "review_required" if any(alert.status == "pending" for alert in alerts) else "clear"
        return DuplicateCheck(status=status, alerts=alerts)

    def alert_resolved(self, connection: Connection, support_id: str, alert_id: str) -> bool | None:
        """Return whether the support's alert is resolved, or None when it is not this support's alert."""
        row = connection.execute(
            text("SELECT resolution IS NOT NULL FROM duplicate_alert WHERE id = :alert_id AND support_id = :support_id"),
            {"alert_id": alert_id, "support_id": support_id},
        ).first()
        return None if row is None else bool(row[0])

    def resolve(
        self, connection: Connection, support_id: str, alert_id: str, actor_id: str, reason: str
    ) -> bool:
        """Record one resolution in an authorized caller's write transaction."""
        reason = reason.strip()
        if not reason:
            raise ValueError("A resolution requires a reason")
        updated = connection.execute(
            text("""
                UPDATE duplicate_alert
                SET resolution = :reason, resolved_by = :actor_id, resolved_at = CURRENT_TIMESTAMP
                WHERE id = :alert_id AND support_id = :support_id AND resolution IS NULL
            """),
            {"reason": reason, "actor_id": actor_id, "alert_id": alert_id, "support_id": support_id},
        )
        return updated.rowcount == 1


def pilot_duplicate_review(settings: Settings) -> DuplicateReview:
    return DuplicateReview(DuplicatePolicy(
        window=timedelta(days=settings.duplicate_window_days),
        same_help=lambda target, candidate: target.support_type == candidate.support_type,
    ))
