from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request

from app.config import InstitutionalCredential
from app.duplicates import DuplicateCheck, DuplicateReview
from app.errors import ApiError, error_responses
from app.institution_auth import institution_actor
from app.support_models import EventInput, InstitutionEvent, Support, SupportInput
from app.supports import append_event, create_support, support_for_institution
from app.unit_of_work import UnitOfWork

router = APIRouter(prefix="/v1/supports")
Actor = Annotated[InstitutionalCredential, Depends(institution_actor)]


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
