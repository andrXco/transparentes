from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request

from app.assignments import AssignmentInput, SupportAssignment, assign_support
from app.config import InstitutionalCredential
from app.duplicates import AlertResolutionInput, DuplicateCheck, DuplicateReview
from app.errors import ApiError, error_responses
from app.institution_auth import institution_actor
from app.support_models import (
    EventInput, Identifier, InstitutionEvent, Municipality, Status, Support, SupportDetail, SupportInput, SupportPage,
)
from app.support_reads import list_supports, read_support
from app.supports import append_event, create_support, support_for_institution
from app.unit_of_work import UnitOfWork

router = APIRouter(prefix="/v1/supports")
Actor = Annotated[InstitutionalCredential, Depends(institution_actor)]


@router.get("", operation_id="listSupports", responses=error_responses(401, 422))
def list_institutional_supports(
    actor: Actor,
    request: Request,
    municipality: Municipality | None = None,
    status: Status | None = None,
    has_open_alert: bool | None = None,
    assigned_to: Identifier | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
    offset: Annotated[int, Query(ge=0, le=9_007_199_254_740_991)] = 0,
) -> SupportPage:
    with UnitOfWork(request.app.state.engine).read() as connection:
        return list_supports(
            connection, actor.organization_id, municipality, status, has_open_alert, assigned_to,
            limit, offset,
        )


@router.get(
    "/{id}",
    operation_id="getSupport",
    responses=error_responses(401, 404, 422),
)
def get_institutional_support(id: UUID, actor: Actor, request: Request) -> SupportDetail:
    with UnitOfWork(request.app.state.engine).read() as connection:
        return read_support(connection, actor.organization_id, str(id))


@router.post(
    "",
    operation_id="createSupport",
    status_code=201,
    responses=error_responses(401, 403, 404, 409, 422),
)
def create(data: SupportInput, actor: Actor, request: Request) -> Support:
    with UnitOfWork(request.app.state.engine).write() as connection:
        return create_support(connection, actor, data)


@router.post(
    "/{id}/assignment",
    operation_id="assignSupport",
    status_code=201,
    responses=error_responses(401, 404, 409, 422),
)
def assign(id: UUID, data: AssignmentInput, actor: Actor, request: Request) -> SupportAssignment:
    with UnitOfWork(request.app.state.engine).write() as connection:
        return assign_support(connection, request.app.state.settings, actor, str(id), data)


@router.post(
    "/{id}/duplicate-check",
    operation_id="checkSupportDuplicates",
    responses=error_responses(401, 404, 422),
)
def check_duplicates(id: UUID, actor: Actor, request: Request) -> DuplicateCheck:
    review = request.app.state.delivery_review
    with UnitOfWork(request.app.state.engine).write() as connection:
        support = support_for_institution(connection, str(id), actor.organization_id)
        if not isinstance(review, DuplicateReview):
            raise ApiError(503, "unavailable")
        return review.check(connection, support["id"])


@router.post(
    "/{id}/duplicate-alerts/{alert_id}/resolution",
    operation_id="resolveDuplicateAlert",
    responses=error_responses(401, 404, 409, 422, 503),
)
def resolve_duplicate_alert(
    id: UUID, alert_id: UUID, data: AlertResolutionInput, actor: Actor, request: Request,
) -> DuplicateCheck:
    review = request.app.state.delivery_review
    with UnitOfWork(request.app.state.engine).write() as connection:
        support = support_for_institution(connection, str(id), actor.organization_id)
        if not isinstance(review, DuplicateReview):
            raise ApiError(503, "unavailable")
        resolved = review.alert_resolved(connection, support["id"], str(alert_id))
        if resolved is None:
            raise ApiError(404, "not_found")
        if resolved or not review.resolve(
            connection, support["id"], str(alert_id), actor.actor_id, data.reason
        ):
            raise ApiError(409, "invalid_transition")
        return review.check(connection, support["id"])


@router.post(
    "/{id}/events",
    operation_id="appendSupportEvent",
    status_code=201,
    response_model_exclude_none=True,
    responses=error_responses(401, 403, 404, 409, 422, 503),
)
def append(id: UUID, data: EventInput, actor: Actor, request: Request) -> InstitutionEvent:
    with UnitOfWork(request.app.state.engine).write() as connection:
        support = support_for_institution(connection, str(id), actor.organization_id)
        event = append_event(connection, support, actor, data, request.app.state.delivery_review)
    if event is None:
        raise ApiError(409, "duplicate_review_required")
    return event
