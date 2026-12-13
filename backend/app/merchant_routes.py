import re
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response, Security
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import InstitutionalCredential
from app.errors import ApiError, error_responses
from app.identity import SyntheticIdentity
from app.institution_auth import institution_actor
from app.merchant_claim import ClaimCode, ClaimRedemption, issue_code, redeem_code
from app.merchants import (
    CitizenSupportInput,
    MerchantRegistration,
    MerchantRegistrationInput,
    OwnSupport,
    confirm_delivery,
    create_own_support,
    own_support,
    private_history,
    register_merchant,
    verify_support_identity,
)
from app.support_models import VisibleEvent
from app.unit_of_work import UnitOfWork

router = APIRouter(prefix="/v1")
merchant_bearer = HTTPBearer(scheme_name="MerchantBearer", auto_error=False)


def merchant_token(
    authorization: Annotated[HTTPAuthorizationCredentials | None, Security(merchant_bearer)],
) -> str:
    if authorization is None or not re.fullmatch(r"[A-Za-z0-9_-]{43}", authorization.credentials):
        raise ApiError(401, "unauthenticated")
    return authorization.credentials


MerchantToken = Annotated[str, Depends(merchant_token)]


@router.post(
    "/merchants", operation_id="registerMerchant", status_code=201,
    responses=error_responses(409, 422, 503),
)
def register(data: MerchantRegistrationInput, request: Request, response: Response) -> MerchantRegistration:
    response.headers["Cache-Control"] = "no-store"
    with UnitOfWork(request.app.state.engine).write() as connection:
        return register_merchant(connection, data, request.app.state.settings)


@router.post(
    "/supports/{case_id}/merchant-claim", operation_id="issueMerchantClaimCode",
    status_code=201, responses=error_responses(401, 404, 422),
)
def issue_claim(
    case_id: UUID, actor: Annotated[InstitutionalCredential, Depends(institution_actor)],
    request: Request, response: Response,
) -> ClaimCode:
    response.headers["Cache-Control"] = "no-store"
    with UnitOfWork(request.app.state.engine).write() as connection:
        return issue_code(connection, case_id, actor, request.app.state.settings)


@router.post(
    "/merchants/claim", operation_id="redeemMerchantClaimCode", status_code=201,
    responses=error_responses(404, 422, 429, 503),
)
def redeem_claim(data: ClaimRedemption, request: Request, response: Response) -> MerchantRegistration:
    response.headers["Cache-Control"] = "no-store"
    origin = request.client.host if request.client else "unknown"
    with UnitOfWork(request.app.state.engine).write() as connection:
        result = redeem_code(connection, data, origin, request.app.state.settings)
    # Commit the failure counter before returning a public error.
    if isinstance(result, ApiError):
        raise result
    return result


@router.post(
    "/me/supports", operation_id="createOwnSupport", status_code=201,
    response_model_exclude_none=True, responses=error_responses(401, 409, 422, 503),
)
def request_support(
    data: CitizenSupportInput, token: MerchantToken, request: Request, response: Response,
) -> OwnSupport:
    response.headers["Cache-Control"] = "no-store"
    with UnitOfWork(request.app.state.engine).write() as connection:
        return create_own_support(connection, token, data, request.app.state.settings)


@router.post(
    "/me/supports/{case_id}/lookup", operation_id="lookupOwnSupport",
    response_model_exclude_none=True, responses=error_responses(401, 404, 422, 503),
)
def lookup(
    case_id: UUID, data: SyntheticIdentity, token: MerchantToken,
    request: Request, response: Response,
) -> OwnSupport:
    response.headers["Cache-Control"] = "no-store"
    with UnitOfWork(request.app.state.engine).read() as connection:
        support = own_support(connection, case_id, token)
        verify_support_identity(connection, support, data, request.app.state.settings)
        return private_history(connection, support)


@router.get(
    "/me/supports/{case_id}", operation_id="getOwnSupport",
    response_model_exclude_none=True, responses=error_responses(401, 404, 422),
)
def show(case_id: UUID, token: MerchantToken, request: Request, response: Response) -> OwnSupport:
    response.headers["Cache-Control"] = "no-store"
    with UnitOfWork(request.app.state.engine).read() as connection:
        return private_history(connection, own_support(connection, case_id, token))


@router.post(
    "/me/supports/{case_id}/confirmation", operation_id="confirmOwnSupport",
    response_model_exclude_none=True, responses=error_responses(401, 404, 409, 422),
)
def confirm(
    case_id: UUID, token: MerchantToken, request: Request, response: Response
) -> VisibleEvent:
    response.headers["Cache-Control"] = "no-store"
    with UnitOfWork(request.app.state.engine).write() as connection:
        return confirm_delivery(connection, own_support(connection, case_id, token))
