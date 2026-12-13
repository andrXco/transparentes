from contextlib import closing
from logging import getLogger
from sqlite3 import connect
from uuid import UUID

from fastapi.testclient import TestClient

from app import report_routes
from app.config import InstitutionalCredential
from app.main import create_app


def test_institution_can_only_list_reports_in_its_configured_municipalities(pilot):
    municipal, private = pilot.institution_credentials
    configured = InstitutionalCredential(
        actor_id=municipal.actor_id,
        organization_id=municipal.organization_id,
        token=municipal.token,
        municipalities=["66001", "17001"],
    )
    pilot.institution_credentials = [configured, private]
    with TestClient(create_app(pilot)) as client:
        receipt_ids = {}
        for municipality in ("66001", "17001", "76001"):
            result = client.post("/v1/reports", json={
                "category": "seguimiento",
                "description": "Reporte ficticio",
                "municipality": municipality,
            })
            assert result.status_code == 201
            receipt_ids[municipality] = result.json()["receipt_id"]

        assert client.get("/v1/reports").status_code == 401
        private_headers = {"Authorization": f"Bearer {private.token.get_secret_value()}"}
        unscoped = client.get("/v1/reports", headers=private_headers)
        assert unscoped.status_code == 200
        assert unscoped.json() == []

        headers = {"Authorization": f"Bearer {configured.token.get_secret_value()}"}
        scoped = client.get("/v1/reports", headers=headers)
        assert scoped.status_code == 200
        assert {report["municipality"]: report for report in scoped.json()} == {
            municipality: {
                "receipt_id": receipt_ids[municipality],
                "category": "seguimiento",
                "description": "Reporte ficticio",
                "municipality": municipality,
                "case_reference": None,
                "status": "received",
            }
            for municipality in ("66001", "17001")
        }


def test_report_returns_only_receipt_and_stores_no_sender(pilot, caplog):
    payload = {
        "category": "seguimiento",
        "description": "Descripción privada de prueba.",
        "municipality": "66001",
        "case_reference": "referencia-ficticia",
    }
    with TestClient(create_app(pilot), client=("192.0.2.10", 12345)) as client:
        response = client.post("/v1/reports", json=payload)
        assert response.status_code == 201
        assert response.json() == {"receipt_id": str(UUID(response.json()["receipt_id"]))}
        assert "192.0.2.10" not in response.text
        with caplog.at_level("INFO", logger="uvicorn.access"):
            access_log = getLogger("uvicorn.access")
            message = '%s - "%s %s HTTP/%s" %d'
            access_log.info(message, "192.0.2.10", "POST", "/v1/reports?private=1", "1.1", 201)
            access_log.info(message, "192.0.2.11", "GET", "/health", "1.1", 200)

    with closing(connect(pilot.sqlite_path)) as db:
        row, = db.execute("SELECT * FROM citizen_report").fetchall()
    assert row[:-1] == (response.json()["receipt_id"], *payload.values())
    assert isinstance(row[-1], int)
    assert all(value not in caplog.text for value in (*payload.values(), "192.0.2.10"))
    assert "private=1" not in caplog.text
    assert "GET /health" in caplog.text


def test_report_validation_redacts_data_and_rejects_sender_fields(pilot):
    data = {"category": "seguimiento", "description": "Dato privado de prueba."}
    with TestClient(create_app(pilot)) as client:
        assert client.post("/v1/reports", json=data).status_code == 422
        data["municipality"] = "66001"
        for extra in (
            {"category": " "},
            {"description": "x" * 1001},
            {"municipality": "abc"},
            {"municipality": "11001"},
            {"municipality": None},
            {"case_reference": "x" * 65},
            {"sender": "identificador de prueba"},
        ):
            response = client.post("/v1/reports", json=data | extra)
            assert response.status_code == 422
            assert response.json() == {"error": {"code": "invalid_request"}}

    with closing(connect(pilot.sqlite_path)) as db:
        assert db.execute("SELECT count(*) FROM citizen_report").fetchone() == (0,)


def test_report_rate_limit_uses_global_window_without_client_identity(pilot, monkeypatch):
    now = 1_000
    monkeypatch.setattr(report_routes, "time", lambda: now)
    monkeypatch.setattr(report_routes, "REPORT_LIMIT", 2)
    data = {"category": "seguimiento", "description": "Prueba", "municipality": "66001"}
    app = create_app(pilot)
    with TestClient(app, client=("192.0.2.10", 12345)) as first, TestClient(
        create_app(pilot), client=("192.0.2.11", 12345)
    ) as second:
        assert first.post("/v1/reports", json=data).status_code == 201
        assert second.post("/v1/reports", json=data).status_code == 201
        limited = second.post("/v1/reports", json=data)
        assert limited.status_code == 429
        assert limited.json() == {"error": {"code": "rate_limited"}}
        now += report_routes.REPORT_WINDOW_SECONDS
        assert first.post("/v1/reports", json=data).status_code == 201
