"""FastAPI entry point for the synthetic field pilot."""
import json
import os
import re
import secrets
from collections import Counter
from contextlib import asynccontextmanager
from typing import Annotated, Literal
from uuid import UUID

from fastapi import Depends, FastAPI, Header, Query
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from starlette.middleware.gzip import GZipMiddleware

from app import db, fixtures, policy, repository
from app.catalog import ZONES, catalog
from app.domain import Problem, require

PREFIX = "/api/v1"
City = Literal["76001", "66001", "17001"]
Idempotency = Annotated[UUID, Header(alias="Idempotency-Key")]
CSP = ("default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; "
       "form-action 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; connect-src 'self'")


class Plan(policy.Strict):
    budget: int = Field(ge=0, le=100_000_000)
    refs: list[str] = Field(min_length=1, max_length=24)


def bootstrap(engine, secret):
    with db.write(engine) as conn:
        db.meta.create_all(conn)
        fixtures.seed(conn, secret)
        # A changed key would make duplicates invisible. Refuse silent key rotation.
        sample = repository.token(secret, fixtures.DEMO["76001"])
        if not conn.scalar(select(db.beneficiaries.c.id).where(db.beneficiaries.c.identity_token == sample)):
            raise RuntimeError("MATCH_SECRET does not match the existing pilot database")


def metadata():
    examples = fixtures.samples()
    demo = {}
    for city, values in examples.items():
        profile = values["zone"]+"-food-0"
        demo[city] = {"claim": values, "receipt": policy.reference("VR", "receipt:"+profile),
                      "original": policy.reference("TC", profile)}
    return {**catalog(), "examples": demo}


def create_app(engine=None, key=None, operator_key=None):
    db_url = os.getenv("DATABASE_URL")
    operator_key = operator_key if operator_key is not None else os.getenv("OPERATOR_KEY", "")
    if engine is None and db_url and db_url.startswith("postgres") and not os.getenv("MATCH_SECRET"):
        raise ValueError("Set a persistent MATCH_SECRET for PostgreSQL")
    secret = key or db.secret()
    engine = engine or db.make_engine()

    @asynccontextmanager
    async def lifespan(_app):
        bootstrap(engine, secret)
        yield
        engine.dispose()

    app = FastAPI(title="Transparentes · Recuperación económica", version="1.0.0", lifespan=lifespan,
                  description="Piloto de datos sintéticos. Nunca introduzcas información personal.",
                  docs_url=None, redoc_url=None)
    app.add_middleware(GZipMiddleware, minimum_size=700, compresslevel=5)

    @app.middleware("http")
    async def protect(request, call_next):
        response = await call_next(request)
        response.headers["Content-Security-Policy"] = CSP
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Permissions-Policy"] = "geolocation=(), camera=(), microphone=()"
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(Problem)
    async def problem(_request, exc):
        return JSONResponse({"detail": exc.message}, status_code=exc.status)

    @app.exception_handler(RequestValidationError)
    async def invalid(_request, exc):
        # Never reflect arbitrary submitted values into the response.
        return JSONResponse({"detail": "Revisa los datos. Usa únicamente códigos de simulación."},
                            status_code=422)

    @app.exception_handler(IntegrityError)
    async def conflict(_request, exc):
        return JSONResponse({"detail": "Ya existe una reserva o referencia para esta operación."},
                            status_code=409)

    def operator(authorization: Annotated[str | None, Header()] = None):
        if operator_key and not secrets.compare_digest((authorization or "").encode(), ("Bearer "+operator_key).encode()):
            raise Problem("El equipo debe iniciar sesión para acceder a los casos.", 401)

    private = [Depends(operator)]

    @app.get("/healthz")
    def health():
        with engine.connect() as conn:
            conn.execute(select(db.institutions.c.id).limit(1)).first()
        return {"status": "ok", "synthetic": True}

    @app.get(PREFIX+"/catalog")
    def get_catalog():
        return metadata()

    @app.get(PREFIX+"/baseline")
    def baseline():
        """Public statistical context only. Never used as post-disaster labels."""
        return json.loads(db.CENU_BASELINE.read_text(encoding="utf-8"))

    @app.get(PREFIX+"/summary")
    def get_summary():
        with engine.connect() as conn:
            return repository.summary(conn)

    @app.get(PREFIX+"/zones.geojson")
    def geojson(city: City | None = None):
        return {"type": "FeatureCollection", "features": [
            {"type": "Feature", "id": z.id, "geometry": z.geojson,
             "properties": {"zone": z.name, "h3": z.id, "divipola": z.city, "synthetic": True}}
            for z in ZONES.values() if not city or city == z.city]}

    @app.get(PREFIX+"/deliveries")
    def get_deliveries(city: City):
        with engine.connect() as conn:
            return repository.deliveries(conn, city)

    @app.get(PREFIX+"/recovery")
    def get_recovery():
        with engine.connect() as conn:
            return repository.recovery(conn)

    @app.post(PREFIX+"/verify")
    def verify(request: policy.Verification):
        with engine.connect() as conn:
            return repository.verify(conn, request.model_dump())

    @app.post(PREFIX+"/priority")
    def priority(need: policy.Need):
        return {"priority": policy.priority_tenths(need.model_dump())/10, "weights": policy.WEIGHTS}

    @app.get(PREFIX+"/cases", dependencies=private)
    def list_cases(city: City, status: str = "", sector: str = "",
                   page: int = Query(default=1, ge=1), search: str = Query(default="", max_length=32)):
        with engine.connect() as conn:
            records = [r for r in repository.cases(conn, city)
                       if (not sector or r["sector"] == sector) and search.strip().upper() in r["ref"]]
            counts = Counter(r["status"] for r in records)
            if status:
                records = [r for r in records if r["status"] == status]
            return {"total": len(records), "counts": counts, "records": records[(page-1)*24:page*24]}

    @app.get(PREFIX+"/cases/{ref}", dependencies=private)
    def get_case(ref: str):
        require(re.fullmatch(policy.REFERENCE, ref), "Código inválido.", 404)
        with engine.connect() as conn:
            return repository.detail(conn, ref)

    @app.post(PREFIX+"/cases", dependencies=private, status_code=201)
    def register_case(claim: policy.Claim, idempotency_key: Idempotency):
        values = claim.model_dump()
        return repository.once(engine, str(idempotency_key), "register", values,
                               lambda conn: repository.intake(conn, secret, values))

    @app.post(PREFIX+"/cases/{ref}/actions", dependencies=private)
    def act(ref: str, action: policy.Action, idempotency_key: Idempotency):
        require(re.fullmatch(policy.REFERENCE, ref), "Código inválido.", 404)
        values = action.model_dump(exclude_none=True)
        return repository.once(engine, str(idempotency_key), "action:"+ref, values,
                               lambda conn: repository.act(conn, secret, ref, values))

    @app.post(PREFIX+"/portfolio", dependencies=private)
    def plan(request: Plan):
        require(len(set(request.refs)) == len(request.refs), "Hay casos repetidos.", 422)
        with engine.connect() as conn:
            candidates = [repository.format_case(r) for r in conn.execute(
                repository.BASE_QUERY.where(repository.C.id.in_(request.refs))).mappings()]
        require(len(candidates) == len(request.refs), "Revisa los códigos.", 422)
        return policy.allocate_portfolio(candidates, request.budget)

    @app.get(PREFIX+"/cases/{ref}/graph", dependencies=private)
    def graph(ref: str):
        with engine.connect() as conn:
            return repository.graph(conn, ref)

    app.mount("/", StaticFiles(directory=db.BASE / "web", html=True), name="web")
    return app


app = create_app()
