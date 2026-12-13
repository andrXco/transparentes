import re
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, BeforeValidator, ConfigDict, Field, model_serializer

Identifier = Annotated[str, Field(min_length=1, max_length=64)]
Municipality = Annotated[str, Field(pattern=r"^[0-9]{5}$")]
SupportType = Annotated[str, Field(min_length=1, max_length=40)]
AmountCOP = Annotated[int, Field(strict=True, ge=0, le=9_007_199_254_740_991)]
EventType = Literal["review_started", "approved", "rejected", "delivered", "corrected", "recovery_reported"]
RecoveryResult = Literal["reactivated", "not_reactivated", "unknown"]
Status = Literal["registered", "under_review", "approved", "delivered", "rejected"]
# Closed catalogs of the citizen channel (#67), aligned with screen 02.
CitizenSupportType = Literal["bono", "insumos", "capacitacion"]
EconomicActivity = Literal["street_vending", "personal_services", "artisan_production"]


def timestamp_input(value: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(
        r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}"
        r"(?:\.[0-9]{1,6})?(?:Z|[+-][0-9]{2}:[0-9]{2})",
        value,
    ):
        raise ValueError("Use RFC 3339 with a timezone")
    return value


Timestamp = Annotated[AwareDatetime, BeforeValidator(timestamp_input)]


class Source(BaseModel):
    model_config = ConfigDict(extra="forbid")

    organization_id: Identifier
    system: Identifier
    external_id: Identifier


class SupportInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    merchant_id: UUID
    program_id: Identifier
    municipality: Municipality
    support_type: SupportType
    source: Source
    occurred_at: Timestamp


class EventInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: EventType
    occurred_at: Timestamp
    amount_cop: AmountCOP | None = None
    corrects_event_id: UUID | None = None
    reason: Annotated[str, Field(min_length=1, max_length=300)] | None = None
    recovery_result: RecoveryResult | None = None


class Support(BaseModel):
    id: UUID
    case_id: UUID
    program_id: Identifier
    municipality: Municipality
    support_type: SupportType
    status: Status


class VisibleEvent(BaseModel):
    type: Literal["registered", "merchant_confirmed"] | EventType
    occurred_at: AwareDatetime
    recorded_at: AwareDatetime
    amount_cop: AmountCOP | None = None
    recovery_result: RecoveryResult | None = None


class InstitutionEvent(VisibleEvent):
    id: UUID
    sequence: Annotated[int, Field(ge=1)]
    actor_id: Identifier
    municipality: Municipality
    source: Source
    corrects_event_id: UUID | None = None
    reason: str | None = None


class SupportSummary(Support):
    registered_at: AwareDatetime
    updated_at: AwareDatetime
    open_alerts: Annotated[int, Field(ge=0)]
    assigned_to: Identifier | None


class SupportPage(BaseModel):
    items: list[SupportSummary]
    next_offset: int | None = None


class SupportHistoryEvent(VisibleEvent):
    id: UUID
    corrects_event_id: UUID | None = None
    reason: str | None = None

    @model_serializer(mode="wrap")
    def omit_absent_fields(self, handler):
        # Events omit absent optional fields, while the case keeps assigned_to: null (#89).
        return {name: value for name, value in handler(self).items() if value is not None}


class SupportReadAlert(BaseModel):
    alert_id: UUID
    kind: str
    status: Literal["pending", "resolved"]
    candidate_municipality: Municipality
    candidate_program_id: Identifier


class SupportDetail(SupportSummary):
    events: list[SupportHistoryEvent]
    alerts: list[SupportReadAlert]
