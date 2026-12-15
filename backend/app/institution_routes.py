from typing import Annotated

from fastapi import APIRouter, Depends, Request

from app.assignments import OfficialList, officials
from app.config import InstitutionalCredential
from app.errors import error_responses
from app.institution_auth import institution_actor

router = APIRouter(prefix="/v1/institution")
Actor = Annotated[InstitutionalCredential, Depends(institution_actor)]


@router.get("/officials", operation_id="listInstitutionOfficials", responses=error_responses(401))
def list_officials(actor: Actor, request: Request) -> OfficialList:
    return officials(request.app.state.settings, actor.organization_id)
