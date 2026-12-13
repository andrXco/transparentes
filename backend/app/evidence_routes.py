from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, Request, UploadFile
from fastapi.responses import FileResponse

from app.config import InstitutionalCredential
from app.errors import ApiError, error_responses
from app.evidence import (
    EXTENSIONS, MAX_EVIDENCE_BYTES, Evidence, attach_evidence, event_for_support, evidence_for_event,
    read_limited, verified_file,
)
from app.institution_auth import institution_actor
from app.supports import support_for_institution
from app.unit_of_work import UnitOfWork

router = APIRouter(prefix="/v1/supports/{id}/events/{event_id}/evidence")
Actor = Annotated[InstitutionalCredential, Depends(institution_actor)]


@router.post(
    "",
    operation_id="attachDeliveryEvidence",
    status_code=201,
    responses=error_responses(401, 404, 409, 413, 422, 503),
)
def attach(
    id: UUID, event_id: UUID, actor: Actor, request: Request, file: Annotated[UploadFile, File()],
) -> Evidence:
    declared = request.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > MAX_EVIDENCE_BYTES + 64 * 1024:
        raise ApiError(413, "invalid_request")
    data = read_limited(file.file)
    directory = request.app.state.settings.evidence_dir
    with UnitOfWork(request.app.state.engine).write() as connection:
        support = support_for_institution(connection, str(id), actor.organization_id)
        event = event_for_support(connection, support, str(event_id))
        return attach_evidence(connection, directory, event, actor.actor_id, data)


@router.get(
    "/{evidence_id}",
    operation_id="getDeliveryEvidence",
    response_class=FileResponse,
    responses={200: {"content": {media: {} for media in EXTENSIONS}}, **error_responses(401, 404, 422, 503)},
)
def download(id: UUID, event_id: UUID, evidence_id: UUID, actor: Actor, request: Request) -> FileResponse:
    with UnitOfWork(request.app.state.engine).read() as connection:
        support = support_for_institution(connection, str(id), actor.organization_id)
        event = event_for_support(connection, support, str(event_id))
        evidence = evidence_for_event(connection, event, str(evidence_id))
    path = verified_file(request.app.state.settings.evidence_dir, evidence)
    return FileResponse(
        path,
        media_type=evidence["media_type"],
        filename=f"{evidence['sha256']}.{EXTENSIONS[evidence['media_type']]}",
        content_disposition_type="attachment",
        headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"},
    )
