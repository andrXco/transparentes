"""Unauthenticated public analytics routes backed only by local snapshots."""

from typing import Annotated

import duckdb
from fastapi import APIRouter, Query, Request
from pydantic import ValidationError

from app.analytics import public_summary, territory_snapshots
from app.analytics_models import PublicSummary, PublicTerritories
from app.config import BACKEND_DIR
from app.errors import ApiError, error_responses

router = APIRouter(prefix="/v1/public")
PERIOD_PATTERN = r"^[0-9]{4}-(0[1-9]|1[0-2])$"
TERRITORY_SNAPSHOTS = BACKEND_DIR / "snapshots" / "territorios" / "indicadores.csv"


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
            municipality=municipality,
            period=period,
            support_type=support_type,
        )
    except (duckdb.Error, OSError, ValueError) as exc:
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
    municipality: Annotated[str | None, Query(pattern=r"^[0-9]{5}$")] = None,
    period: Annotated[str | None, Query(pattern=PERIOD_PATTERN)] = None,
) -> PublicTerritories:
    try:
        rows = territory_snapshots(
            TERRITORY_SNAPSHOTS, municipality=municipality, period=period
        )
        return PublicTerritories.model_validate({"indicators": rows})
    except (OSError, ValueError, ValidationError) as exc:
        raise ApiError(503, "unavailable") from exc
