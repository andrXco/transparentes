from sqlite3 import connect

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import create_engine

from app.config import InstitutionalCredential
from app.event_integrity import verify_event_chains
from app.main import create_app
from app.merchants import OPEN_REQUEST_LIMIT
from conftest import MUNICIPAL_TOKEN, PRIVATE_TOKEN
from test_supports import MUNICIPAL, PRIVATE

IDENTITY = {"country": "CO", "document_type": "CC", "document_number": "DEMO-PEREIRA-01"}
REQUEST = {"municipality": "66001", "support_type": "insumos"}
LATER = "2026-12-13T09:30:00-05:00"


@pytest.fixture
def citizen(pilot):
    """Pilot whose municipal entity covers Pereira and receives its citizen requests."""
    return pilot.model_copy(update={
        "identity_key": SecretStr("synthetic-test-key-" * 3),
        "citizen_programs": {"66001": "reactivacion"},
        "institution_credentials": [
            InstitutionalCredential(
                actor_id="test-agent", organization_id="municipal",
                token=MUNICIPAL_TOKEN, municipalities=["66001"],
            ),
            InstitutionalCredential(actor_id="test-private", organization_id="private", token=PRIVATE_TOKEN),
        ],
    })


def holder(client, document_number="DEMO-PEREIRA-01", **profile) -> dict:
    registration = client.post(
        "/v1/merchants", json={**IDENTITY, "document_number": document_number, **profile},
    )
    assert registration.status_code == 201, registration.text
    return {"Authorization": f"Bearer {registration.json()['access_token']}"}


def test_registration_stores_only_the_closed_list_characterization(citizen):
    with TestClient(create_app(citizen)) as client:
        for invalid in (
            {"municipality": "05001"},
            {"economic_activity": "mineria"},
            {"gender": "F"},
            {"ethnicity": "none"},
        ):
            response = client.post("/v1/merchants", json={**IDENTITY, **invalid})
            assert response.status_code == 422, invalid
            assert response.json() == {"error": {"code": "invalid_request"}}

        holder(client, municipality="76001", economic_activity="street_vending")
        bare = client.post("/v1/merchants", json={**IDENTITY, "document_number": "DEMO-PEREIRA-02"})
        assert bare.status_code == 201
        assert set(bare.json()) == {"merchant_id", "access_token"}

    with connect(citizen.sqlite_path) as connection:
        assert connection.execute(
            "SELECT municipality, economic_activity FROM merchant_profile"
        ).fetchall() == [("76001", "street_vending")]


def test_citizen_request_reaches_the_receiving_entity_through_the_usual_checks(citizen):
    with TestClient(create_app(citizen)) as client:
        own = holder(client, municipality="66001", economic_activity="artisan_production")

        assert client.post("/v1/me/supports", json=REQUEST).status_code == 401
        assert client.post("/v1/me/supports", json=REQUEST, headers=MUNICIPAL).status_code == 401
        for invalid in (
            {**REQUEST, "program_id": "reactivacion"},
            {**REQUEST, "organization_id": "private"},
            {**REQUEST, "support_type": "efectivo"},
            {**REQUEST, "municipality": "05001"},
        ):
            assert client.post("/v1/me/supports", json=invalid, headers=own).status_code == 422, invalid

        created = client.post("/v1/me/supports", json=REQUEST, headers=own)
        assert created.status_code == 201, created.text
        assert created.headers["Cache-Control"] == "no-store"
        body = created.json()
        assert body["status"] == "registered"
        assert body["municipality"] == "66001" and body["support_type"] == "insumos"
        assert [event["type"] for event in body["events"]] == ["registered"]
        assert not {"program_id", "merchant_id", "id"} & set(body)

        history = client.get(f"/v1/me/supports/{body['case_id']}", headers=own)
        assert history.status_code == 200
        assert history.json()["case_id"] == body["case_id"]

        institutional = client.get("/v1/supports", headers=MUNICIPAL).json()["items"]
        assert [item["case_id"] for item in institutional] == [body["case_id"]]
        assert institutional[0]["program_id"] == "reactivacion"
        assert client.get("/v1/supports", headers=PRIVATE).json()["items"] == []

        support_id = institutional[0]["id"]
        check = client.post(f"/v1/supports/{support_id}/duplicate-check", headers=MUNICIPAL)
        assert check.status_code == 200, check.text
        assert check.json() == {"status": "clear", "alerts": []}
        review = client.post(
            f"/v1/supports/{support_id}/events",
            json={"type": "review_started", "occurred_at": LATER}, headers=MUNICIPAL,
        )
        assert review.status_code == 201, review.text
        assert review.json()["source"]["system"] == "canal-ciudadano"
        assert review.json()["source"]["organization_id"] == "municipal"

    engine = create_engine(f"sqlite:///{citizen.sqlite_path}")
    with engine.connect() as connection:
        assert verify_event_chains(connection) is None
    engine.dispose()
    with connect(citizen.sqlite_path) as connection:
        assert connection.execute(
            "SELECT channel, sequence FROM support_event ORDER BY sequence"
        ).fetchall() == [("merchant", 1), ("institution", 2)]


def test_open_citizen_requests_are_limited_per_holder(citizen):
    with TestClient(create_app(citizen)) as client:
        own = holder(client)
        created = [
            client.post("/v1/me/supports", json=REQUEST, headers=own) for _ in range(OPEN_REQUEST_LIMIT)
        ]
        assert [response.status_code for response in created] == [201] * OPEN_REQUEST_LIMIT
        limited = client.post("/v1/me/supports", json=REQUEST, headers=own)
        assert limited.status_code == 409
        assert limited.json() == {"error": {"code": "open_request_limit"}}

        other = holder(client, "DEMO-PEREIRA-02")
        assert client.post("/v1/me/supports", json=REQUEST, headers=other).status_code == 201

        closed_case = created[0].json()["case_id"]
        closed = next(
            item for item in client.get("/v1/supports", headers=MUNICIPAL).json()["items"]
            if item["case_id"] == closed_case
        )
        for stage in ("review_started", "rejected"):
            event = client.post(
                f"/v1/supports/{closed['id']}/events",
                json={"type": stage, "occurred_at": LATER}, headers=MUNICIPAL,
            )
            assert event.status_code == 201, event.text
        assert client.post("/v1/me/supports", json=REQUEST, headers=own).status_code == 201
        assert client.post("/v1/me/supports", json=REQUEST, headers=own).status_code == 409


@pytest.mark.parametrize("case", ["unconfigured", "unknown_program", "uncovered"])
def test_unconfigured_or_uncovered_municipality_is_unavailable(citizen, case):
    request = REQUEST
    if case == "unconfigured":
        request = {**REQUEST, "municipality": "76001"}
    elif case == "unknown_program":
        citizen = citizen.model_copy(update={"citizen_programs": {"66001": "missing"}})
    else:
        citizen = citizen.model_copy(update={"institution_credentials": [
            credential.model_copy(update={"municipalities": []})
            for credential in citizen.institution_credentials
        ]})
    with TestClient(create_app(citizen)) as client:
        response = client.post("/v1/me/supports", json=request, headers=holder(client))
        assert response.status_code == 503
        assert response.json() == {"error": {"code": "unavailable"}}
