"""Unauthenticated public analytics routes backed only by local snapshots."""

from typing import Annotated

from sqlalchemy.exc import SQLAlchemyError
from fastapi import APIRouter, Query, Request

from app.analytics import public_summary
from app.analytics_models import PublicSummary, PublicTerritories
from app.adapters.outbound.providers import build_providers
from app.application.ports import ProviderError
from app.application.territory import territory_context
from app.analytics_models import TerritoryIndicator
from app.errors import ApiError, error_responses

router = APIRouter(prefix="/v1/public")
PERIOD_PATTERN = r"^[0-9]{4}-(0[1-9]|1[0-2])$"



@router.get(
    "/summary",
    operation_id="getPublicSummary",
    responses=error_responses(422, 503),
)
def summary(
    request: Request,
    municipality: Annotated[str | None, Query(pattern=r"^[0-9]{5}$")] = None,
    period: Annotated[str | None, Query(pattern=PERIOD_PATTERN)] = None,
    support_type: Annotated[str | None, Query(max_length=40)] = None,
) -> PublicSummary:
    try:
        result = public_summary(
            request.app.state.engine,
            threshold=request.app.state.settings.suppression_threshold,
            municipality=municipality,
            period=period,
            support_type=support_type,
        )
    except (SQLAlchemyError, OSError, ValueError) as exc:
        raise ApiError(503, "unavailable") from exc
    if result is None:
        raise ApiError(503, "unavailable")
    return PublicSummary.model_validate(result)


@router.get(
    "/territories",
    operation_id="getPublicTerritories",
    responses=error_responses(422, 503),
)
def territories(
    request: Request,
    municipality: Annotated[str | None, Query(pattern=r"^[0-9]{5}$")] = None,
    period: Annotated[str | None, Query(pattern=PERIOD_PATTERN)] = None,
) -> PublicTerritories:
    try:
        if municipality not in (None, "66001"):
            return PublicTerritories(indicators=[])
        settings = request.app.state.settings.model_copy(update={"territory_source": "snapshot"})
        records = territory_context("66001", *build_providers(settings))
        # D11: never relabel chamber, metro or census records to fit the public schema.
        rows = [
            record.model_dump(include=set(TerritoryIndicator.model_fields))
            for record in records
            if record.geography_level in {"municipality", "department", "country"}
            and len(record.period) == 7 and (period is None or record.period == period)
        ]
        return PublicTerritories.model_validate({"indicators": rows})
    except (ProviderError, OSError, ValueError) as exc:
        raise ApiError(503, "unavailable") from exc
