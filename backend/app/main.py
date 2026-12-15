from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from functools import partial
from logging import getLogger
from typing import Literal

from fastapi import FastAPI, Request
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.config import Settings
from app.database import create_database_engine
from app.duplicates import pilot_duplicate_review
from app.errors import ApiError, error_responses, install_error_handlers
from app.evidence_routes import router as evidence_router
from app.frontend import install_frontend
from app.import_routes import router as import_router
from app.institution_routes import router as institution_router
from app.analytics_routes import router as analytics_router
from app.merchant_routes import router as merchant_router
from app.report_routes import router as report_router
from app.report_routes import omit_report_access_log
from app.support_routes import router as support_router
from app.supports import DeliveryReview


class Health(BaseModel):
    status: Literal["ok"]


def create_app(
    settings: Settings | None = None, *, delivery_review: DeliveryReview | None = None
) -> FastAPI:
    configuration = settings or Settings()

    @asynccontextmanager
    async def lifespan(api: FastAPI) -> AsyncIterator[None]:
        api.state.engine = create_database_engine(configuration)
        access_log = getLogger("uvicorn.access")
        report_log_filter = partial(omit_report_access_log)
        access_log.addFilter(report_log_filter)
        try:
            yield
        finally:
            access_log.removeFilter(report_log_filter)
            api.state.engine.dispose()

    api = FastAPI(title="Transparentes", version="0.1.0", lifespan=lifespan)

    api.state.settings = configuration
    api.state.delivery_review = (
        pilot_duplicate_review(configuration) if delivery_review is None else delivery_review
    )
    install_error_handlers(api)
    api.include_router(support_router)
    api.include_router(merchant_router)
    api.include_router(import_router)
    api.include_router(analytics_router)
    api.include_router(report_router)
    api.include_router(evidence_router)
    api.include_router(institution_router)

    @api.get("/health", operation_id="getHealth", responses=error_responses(503))
    def health(request: Request) -> Health:
        try:
            with request.app.state.engine.connect() as connection:
                connection.execute(text("SELECT 1"))
        except SQLAlchemyError as exc:
            raise ApiError(503, "unavailable") from exc
        return Health(status="ok")

    install_frontend(api, configuration.frontend_dist)
    return api


app = create_app()
