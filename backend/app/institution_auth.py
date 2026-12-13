from hmac import compare_digest
from typing import Annotated

from fastapi import Request, Security
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import InstitutionalCredential, Settings
from app.errors import ApiError

institution_bearer = HTTPBearer(scheme_name="InstitutionBearer", auto_error=False)


def institution_actor(
    request: Request,
    authorization: Annotated[HTTPAuthorizationCredentials | None, Security(institution_bearer)],
) -> InstitutionalCredential:
    if authorization is None:
        raise ApiError(401, "unauthenticated")
    return authenticate_institution(request.app.state.settings, authorization.credentials)


def authenticate_institution(settings: Settings, token: str) -> InstitutionalCredential:
    presented = token.encode("utf-8")
    for credential in settings.institution_credentials:
        if compare_digest(presented, credential.token.get_secret_value().encode("utf-8")):
            return credential
    raise ApiError(401, "unauthenticated")
