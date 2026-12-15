from sqlite3 import IntegrityError, connect

import pytest
from fastapi.testclient import TestClient

from app.config import InstitutionalCredential
from app.main import create_app
from test_duplicates import create_cases
from test_supports import MUNICIPAL, PRIVATE

COLLEAGUE_TOKEN = "colleague-" * 4
COLLEAGUE = {"Authorization": f"Bearer {COLLEAGUE_TOKEN}"}


@pytest.fixture
def entity(pilot):
    credentials = [
        *pilot.institution_credentials,
        InstitutionalCredential(
            actor_id="test-colleague", organization_id="municipal",
            token=COLLEAGUE_TOKEN, display_name="Revisión de casos",
        ),
    ]
    return pilot.model_copy(update={"institution_credentials": credentials})


def assign(client, support_id, assigned_to, headers=MUNICIPAL):
    return client.post(
        f"/v1/supports/{support_id}/assignment", headers=headers, json={"assigned_to": assigned_to},
    )


def test_officials_are_listed_only_within_the_same_entity(entity):
    with TestClient(create_app(entity)) as client:
        assert client.get("/v1/institution/officials").status_code == 401
        listed = client.get("/v1/institution/officials", headers=COLLEAGUE)
        assert listed.status_code == 200
        assert listed.json() == {"items": [
            {"actor_id": "test-agent", "display_name": None},
            {"actor_id": "test-colleague", "display_name": "Revisión de casos"},
        ]}
        other = client.get("/v1/institution/officials", headers=PRIVATE).json()
        assert other == {"items": [{"actor_id": "test-private", "display_name": None}]}
        assert "token" not in listed.text and COLLEAGUE_TOKEN not in listed.text


def test_assignment_is_isolated_auditable_and_filterable(entity):
    with TestClient(create_app(entity)) as client:
        support_id = create_cases(client, entity)
        candidate_id = client.get("/v1/supports", headers=PRIVATE).json()["items"][0]["id"]
        url = f"/v1/supports/{support_id}/assignment"

        assert client.post(url, json={"assigned_to": "test-colleague"}).status_code == 401
        # Another entity cannot see or assign the case, nor can it be assigned outside the entity.
        assert assign(client, support_id, "test-private", PRIVATE).status_code == 404
        assert assign(client, candidate_id, "test-colleague").status_code == 404
        assert assign(client, "00000000-0000-4000-8000-000000000000", "test-agent").status_code == 404
        assert assign(client, support_id, "test-private").status_code == 422
        assert assign(client, support_id, "unknown-actor").status_code == 422
        assert client.post(url, headers=MUNICIPAL, json={}).status_code == 422
        assert client.post(
            url, headers=MUNICIPAL, json={"assigned_to": "test-agent", "extra": 1},
        ).status_code == 422
        # Unassigning an unassigned case changes nothing.
        assert assign(client, support_id, None).status_code == 409

        first = assign(client, support_id, "test-colleague")
        assert first.status_code == 201, first.text
        body = first.json()
        assert set(body) == {"support_id", "assigned_to", "assigned_by", "assigned_at"}
        assert body["support_id"] == support_id
        assert (body["assigned_to"], body["assigned_by"]) == ("test-colleague", "test-agent")
        assert assign(client, support_id, "test-colleague").status_code == 409
        assert assign(client, support_id, "test-agent", COLLEAGUE).status_code == 201
        assert assign(client, support_id, None, COLLEAGUE).json()["assigned_to"] is None

        summary = client.get("/v1/supports", headers=MUNICIPAL).json()["items"][0]
        assert summary["assigned_to"] is None
        assert assign(client, support_id, "test-colleague").status_code == 201

        base = "/v1/supports"
        selected = client.get(base, headers=MUNICIPAL, params={"assigned_to": "test-colleague"}).json()
        assert [item["id"] for item in selected["items"]] == [support_id]
        assert selected["items"][0]["assigned_to"] == "test-colleague"
        for other in ("test-agent", "test-private"):
            empty = client.get(base, headers=MUNICIPAL, params={"assigned_to": other}).json()
            assert empty == {"items": [], "next_offset": None}
        detail = client.get(f"{base}/{support_id}", headers=MUNICIPAL).json()
        assert detail["assigned_to"] == "test-colleague"
        assert client.get(f"{base}/{candidate_id}", headers=PRIVATE).json()["assigned_to"] is None

    with connect(entity.sqlite_path) as connection:
        history = connection.execute(
            "SELECT assigned_to, assigned_by FROM support_assignment WHERE support_id = ? ORDER BY sequence",
            (support_id,),
        ).fetchall()
        assert history == [
            ("test-colleague", "test-agent"),
            ("test-agent", "test-colleague"),
            (None, "test-colleague"),
            ("test-colleague", "test-agent"),
        ]
        events = connection.execute(
            "SELECT COUNT(*) FROM support_event WHERE support_id = ?", (support_id,),
        ).fetchone()
        assert events == (1,)
        for statement in (
            "UPDATE support_assignment SET assigned_to = 'test-agent'",
            "DELETE FROM support_assignment",
        ):
            with pytest.raises(IntegrityError, match="append-only"):
                connection.execute(statement)
