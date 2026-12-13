from logging import LogRecord
from time import time
from typing import Annotated, Literal
from urllib.parse import unquote
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy import bindparam, text

from app.config import InstitutionalCredential
from app.errors import ApiError, error_responses
from app.institution_auth import institution_actor
from app.unit_of_work import UnitOfWork

router = APIRouter(prefix="/v1/reports")
REPORT_LIMIT = 30
REPORT_WINDOW_SECONDS = 60


def omit_report_access_log(record: LogRecord) -> bool:
    """Keep client addresses and query strings out of Uvicorn's report logs."""
    args = record.args
    if not isinstance(args, tuple) or len(args) != 5 or not isinstance(args[2], str):
        return True
    path = unquote(args[2].partition("?")[0])
    return not path.rstrip("/").endswith(router.prefix)


class ReportInput(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)

    category: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]
    description: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]
    municipality: Annotated[str, Field(pattern=r"^[0-9]{5}$")] | None = None
    case_reference: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)
    ] | None = None


class ReportReceipt(BaseModel):
    receipt_id: UUID


class InstitutionalReport(ReportReceipt):
    category: str
    description: str
    municipality: str
    case_reference: str | None
    status: Literal["received"]


@router.get("", operation_id="listReports", responses=error_responses(401))
def list_reports(
    request: Request,
    actor: Annotated[InstitutionalCredential, Depends(institution_actor)],
) -> list[InstitutionalReport]:
    if not actor.municipalities:
        return []

    query = text("""
        SELECT receipt_id, category, description, municipality, case_reference, 'received' AS status
        FROM citizen_report
        WHERE municipality IN :municipalities
        ORDER BY received_at DESC, receipt_id
    """).bindparams(bindparam("municipalities", expanding=True))
    with UnitOfWork(request.app.state.engine).read() as connection:
        reports = connection.execute(query, {"municipalities": actor.municipalities}).mappings()
        return [InstitutionalReport.model_validate(report) for report in reports]


@router.post("", operation_id="submitReport", status_code=201, responses=error_responses(422, 429))
def submit(data: ReportInput, request: Request) -> ReportReceipt:
    receipt = uuid4()
    with UnitOfWork(request.app.state.engine).write() as connection:
        now = int(time())
        recent = connection.execute(
            text("SELECT count(*) FROM citizen_report WHERE received_at > :cutoff"),
            {"cutoff": now - REPORT_WINDOW_SECONDS},
        ).scalar_one()
        if recent >= REPORT_LIMIT:
            raise ApiError(429, "rate_limited")
        connection.execute(text("""
            INSERT INTO citizen_report (receipt_id, category, description, municipality, case_reference, received_at)
            VALUES (:receipt_id, :category, :description, :municipality, :case_reference, :received_at)
        """), data.model_dump() | {"receipt_id": str(receipt), "received_at": now})
    return ReportReceipt(receipt_id=receipt)
