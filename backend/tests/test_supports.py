from sqlite3 import connect

from fastapi.testclient import TestClient

from app.main import create_app
from conftest import MERCHANT_ID, MUNICIPAL_TOKEN, PRIVATE_TOKEN

OCCURRED_AT = "2026-12-12T09:30:00-05:00"
MUNICIPAL = {"Authorization": f"Bearer {MUNICIPAL_TOKEN}"}
PRIVATE = {"Authorization": f"Bearer {PRIVATE_TOKEN}"}
EXAMPLE = {
    "merchant_id": MERCHANT_ID,
    "program_id": "reactivacion",
    "municipality": "66001",
    "support_type": "bono",
    "source": {"organization_id": "municipal", "system": "demo", "external_id": "case-1"},
    "occurred_at": OCCURRED_AT,
}


def test_transitions_preserve_provenance_and_correct_by_appending(pilot):
    def allow_delivery(connection, support_id, _event):
        assert connection.in_transaction()
        assert connection.exec_driver_sql(
            "SELECT status FROM support WHERE id = ?", (support_id,)
        ).scalar_one() == "approved"
        return True

    with TestClient(create_app(pilot, delivery_review=allow_delivery)) as client:
        assert client.post("/v1/supports", json=EXAMPLE).status_code == 401
        assert client.post("/v1/supports", json=EXAMPLE, headers=PRIVATE).status_code == 403
        response = client.post("/v1/supports", json=EXAMPLE, headers=MUNICIPAL)
        assert response.status_code == 201, response.text
        support = response.json()
        assert support["status"] == "registered"
        assert client.post("/v1/supports", json=EXAMPLE, headers=MUNICIPAL).json() == {
            "error": {"code": "origin_conflict"}
        }
        route = f"/v1/supports/{support['id']}/events"

        def event(type_, *, headers=MUNICIPAL, **fields):
            return client.post(route, json={
                "type": type_, "occurred_at": OCCURRED_AT, **fields
            }, headers=headers)

        assert event("review_started", headers=PRIVATE).status_code == 404
        invalid = event("delivered", amount_cop=100)
        assert invalid.status_code == 409
        assert invalid.json() == {"error": {"code": "invalid_transition"}}
        assert event("review_started").status_code == 201
        assert event("approved").status_code == 201
        assert event("delivered", amount_cop="100").status_code == 422
        delivered = event("delivered", amount_cop=100)
        assert delivered.status_code == 201, delivered.text
        declaration = delivered.json()
        assert declaration["actor_id"] == "test-agent"
        assert declaration["municipality"] == "66001"
        assert declaration["source"] == EXAMPLE["source"]
        assert declaration["occurred_at"] == "2026-12-12T14:30:00Z"
        correction = event(
            "corrected", amount_cop=125, reason="Monto de prueba rectificado",
            corrects_event_id=declaration["id"],
        )
        assert correction.status_code == 201
        assert event("recovery_reported", recovery_result="reactivated").status_code == 201

    with connect(pilot.sqlite_path) as connection:
        assert connection.execute(
            "SELECT type, amount_cop FROM support_event ORDER BY sequence"
        ).fetchall() == [
            ("registered", None), ("review_started", None), ("approved", None),
            ("delivered", 100), ("corrected", 125), ("recovery_reported", None),
        ]


def test_unit_of_work_rolls_back_and_missing_review_blocks_delivery(pilot):
    with TestClient(create_app(pilot), raise_server_exceptions=False) as client:
        created = client.post("/v1/supports", json=EXAMPLE, headers=MUNICIPAL)
        assert created.status_code == 201, created.text
        route = f"/v1/supports/{created.json()['id']}/events"

        with connect(pilot.sqlite_path) as connection:
            connection.execute("""
                CREATE TRIGGER fail_update BEFORE UPDATE ON support
                BEGIN SELECT RAISE(ABORT, 'test failure after adding an event'); END
            """)
        review = {"type": "review_started", "occurred_at": OCCURRED_AT}
        assert client.post(route, json=review, headers=MUNICIPAL).status_code == 500
        with connect(pilot.sqlite_path) as connection:
            assert connection.execute("SELECT status FROM support").fetchall() == [("registered",)]
            assert connection.execute("SELECT type FROM support_event").fetchall() == [("registered",)]
            connection.execute("DROP TRIGGER fail_update")

        assert client.post(route, json=review, headers=MUNICIPAL).status_code == 201
        assert client.post(route, json={
            "type": "approved", "occurred_at": OCCURRED_AT
        }, headers=MUNICIPAL).status_code == 201
        response = client.post(route, json={
            "type": "delivered", "occurred_at": OCCURRED_AT, "amount_cop": 100,
        }, headers=MUNICIPAL)
        assert response.status_code == 503
        assert response.json() == {"error": {"code": "unavailable"}}

    with connect(pilot.sqlite_path) as connection:
        assert connection.execute("SELECT status FROM support").fetchall() == [("approved",)]
        assert connection.execute(
            "SELECT COUNT(*) FROM support_event WHERE type = 'delivered'"
        ).fetchone() == (0,)
