"""Unauthenticated public analytics routes backed only by local snapshots."""

from typing import Annotated

from sqlalchemy.exc import SQLAlchemyError
from fastapi import APIRouter, Query, Request

from app.analytics import public_summary
from app.analytics_models import (
    TERRITORY_PERIOD_PATTERN,
    PublicSummary,
    PublicTerritories,
    TerritoryIndicator,
    TerritoryPeriodType,
)
from app.adapters.outbound.providers import build_providers
from app.application.ports import IndicatorRecord, ProviderError
from app.application.territory import territory_context
from app.errors import ApiError, error_responses

router = APIRouter(prefix="/v1/public")
PERIOD_PATTERN = r"^[0-9]{4}-(0[1-9]|1[0-2])$"
PILOT_MUNICIPALITIES = frozenset({"66001", "76001", "17001"})
# Source period types that the public contract names differently: a register extract is a monthly cut.
PUBLIC_PERIOD_TYPES = {"register_extract": "month"}


def public_indicator(record: IndicatorRecord) -> TerritoryIndicator:
    """Publish a record at its own geography and period (D11), without relabelling either."""
    fields = record.model_dump(include=set(TerritoryIndicator.model_fields))
    fields["period_type"] = PUBLIC_PERIOD_TYPES.get(record.period_type, record.period_type)
    return TerritoryIndicator.model_validate(fields)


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
            min_merchants=request.app.state.settings.suppression_min_merchants,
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
    period: Annotated[str | None, Query(pattern=TERRITORY_PERIOD_PATTERN)] = None,
    period_type: TerritoryPeriodType | None = None,
) -> PublicTerritories:
    try:
        city = municipality if municipality is not None else "66001"
        if city not in PILOT_MUNICIPALITIES:
            return PublicTerritories(indicators=[])
        settings = request.app.state.settings.model_copy(update={"territory_source": "snapshot"})
        indicators = [public_indicator(record) for record in territory_context(city, *build_providers(settings))]
        return PublicTerritories(indicators=[
            indicator for indicator in indicators
            if (period is None or indicator.period == period)
            and (period_type is None or indicator.period_type == period_type)
        ])
    except (ProviderError, OSError, ValueError) as exc:
        raise ApiError(503, "unavailable") from exc
