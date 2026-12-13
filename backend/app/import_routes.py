from typing import Annotated

from fastapi import APIRouter, Depends, Request

from app.config import InstitutionalCredential
from app.errors import error_responses
from app.imports import ImportBatch, ImportResults, import_rows
from app.institution_auth import institution_actor

router = APIRouter(prefix="/v1")
Actor = Annotated[InstitutionalCredential, Depends(institution_actor)]


@router.post(
    "/imports",
    operation_id="importSupports",
    response_model_exclude_none=True,
    responses=error_responses(401, 403, 422),
)
def import_supports(batch: ImportBatch, actor: Actor, request: Request) -> ImportResults:
    return import_rows(request.app.state.engine, actor, batch.rows, request.app.state.settings)
