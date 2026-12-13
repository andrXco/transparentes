from hashlib import sha256
from sqlite3 import connect

from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.main import create_app
from test_supports import EXAMPLE, MUNICIPAL, OCCURRED_AT

IDENTITY = {"country": "CO", "document_type": "CC", "document_number": "DEMO-PEREIRA-01"}


def test_registration_requires_an_identity_key_and_redacts_validation(pilot):
    pilot = pilot.model_copy(update={"identity_key": None})
    with TestClient(create_app(pilot)) as client:
        assert client.post("/v1/merchants", json=IDENTITY).json() == {
            "error": {"code": "unavailable"}
        }
        invalid = client.post("/v1/merchants", json={**IDENTITY, "document_number": "12345678"})
        assert invalid.status_code == 422
        assert invalid.json() == {"error": {"code": "invalid_request"}}


def test_private_case_is_owner_scoped_and_confirmation_is_idempotent(pilot):
    pilot = pilot.model_copy(update={"identity_key": SecretStr("synthetic-test-key-" * 3)})
    with TestClient(create_app(pilot, delivery_review=lambda *_: True)) as client:
        registration = client.post("/v1/merchants", json=IDENTITY)
        assert registration.status_code == 201, registration.text
        assert registration.headers["Cache-Control"] == "no-store"
        merchant = registration.json()
        assert set(merchant) == {"merchant_id", "access_token"}
        own_credentials = {"Authorization": f"Bearer {merchant['access_token']}"}
        other = client.post("/v1/merchants", json={**IDENTITY, "document_number": "DEMO-PEREIRA-02"})
        assert other.status_code == 201
        other_credentials = {"Authorization": f"Bearer {other.json()['access_token']}"}
        duplicate = client.post("/v1/merchants", json={**IDENTITY, "document_number": " demo-pereira-01 "})
        assert duplicate.status_code == 409
        assert duplicate.json() == {"error": {"code": "already_registered"}}

        request = {**EXAMPLE, "merchant_id": merchant["merchant_id"]}
        assert client.post("/v1/supports", json=request, headers=own_credentials).status_code == 401
        created = client.post("/v1/supports", json=request, headers=MUNICIPAL)
        assert created.status_code == 201, created.text
        support = created.json()
        route = f"/v1/me/supports/{support['case_id']}"
        confirm_route = f"{route}/confirmation"

        assert client.get(route).status_code == 401
        assert client.get(route, headers=MUNICIPAL).status_code == 401
        assert client.get(route, headers=other_credentials).status_code == 404
        assert client.post(confirm_route, headers=other_credentials).status_code == 404
        history = client.get(route, headers=own_credentials)
        assert history.status_code == 200
        assert history.headers["Cache-Control"] == "no-store"
        assert history.json()["status"] == "registered"
        assert client.post(confirm_route, headers=own_credentials).status_code == 409

        for stage in ("review_started", "approved", "delivered"):
            event = client.post(
                f"/v1/supports/{support['id']}/events",
                json={"type": stage, "occurred_at": OCCURRED_AT},
                headers=MUNICIPAL,
            )
            assert event.status_code == 201, event.text

        confirmation = client.post(confirm_route, headers=own_credentials)
        assert confirmation.status_code == 200, confirmation.text
        assert confirmation.json()["type"] == "merchant_confirmed"
        assert client.post(confirm_route, headers=own_credentials).json() == confirmation.json()
        history = client.get(route, headers=own_credentials).json()
        assert set(history) == {
            "case_id", "municipality", "support_type", "status", "events", "evidence_count", "evidence_sha256",
        }
        assert history["evidence_count"] == 0 and history["evidence_sha256"] == []
        assert [event["type"] for event in history["events"]] == [
            "registered", "review_started", "approved", "delivered", "merchant_confirmed",
        ]
        assert all(set(event) == {"type", "occurred_at", "recorded_at"} for event in history["events"])

    with connect(pilot.sqlite_path) as connection:
        assert connection.execute(
            "SELECT token_digest FROM merchant_access WHERE merchant_id = ?", (merchant["merchant_id"],)
        ).fetchone() == (sha256(merchant["access_token"].encode()).hexdigest(),)
        assert connection.execute(
            "SELECT COUNT(*) FROM support_event WHERE type = 'merchant_confirmed'"
        ).fetchone() == (1,)
        assert IDENTITY["document_number"].encode() not in pilot.sqlite_path.read_bytes()
