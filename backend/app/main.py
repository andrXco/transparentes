from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.config import Settings
from app.database import create_database_engine


class Health(BaseModel):
    status: Literal["ok"]


def create_app(settings: Settings | None = None) -> FastAPI:
    configuration = settings or Settings()

    @asynccontextmanager
    async def lifespan(api: FastAPI) -> AsyncIterator[None]:
        api.state.engine = create_database_engine(configuration)
        try:
            yield
        finally:
            api.state.engine.dispose()

    api = FastAPI(title="Transparentes", version="0.1.0", lifespan=lifespan)

    @api.get("/health", operation_id="getHealth", response_model=Health)
    def health(request: Request) -> Health | JSONResponse:
        try:
            with request.app.state.engine.connect() as connection:
                connection.execute(text("SELECT 1"))
        except SQLAlchemyError:
            return JSONResponse(status_code=503, content={"error": {"code": "unavailable"}})
        return Health(status="ok")

    return api


app = create_app()
