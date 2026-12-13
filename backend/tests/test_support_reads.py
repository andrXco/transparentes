from sqlite3 import connect

from fastapi.testclient import TestClient

from app.main import create_app
from test_duplicates import create_cases, post_event
from test_supports import EXAMPLE, MUNICIPAL, PRIVATE


def test_institutional_support_list_and_detail(pilot):
    with connect(pilot.sqlite_path) as connection:
        connection.execute("INSERT INTO municipality VALUES ('76001', 'Cali')")
    with TestClient(create_app(pilot)) as client:
        target_id = create_cases(client, pilot)
        created = client.post("/v1/supports", headers=MUNICIPAL, json={
            **EXAMPLE,
            "municipality": "76001",
            "source": {**EXAMPLE["source"], "external_id": "case-2"},
        })
        assert created.status_code == 201, created.text
        other_id = created.json()["id"]
        assert post_event(client, target_id, "review_started").status_code == 201

        base = "/v1/supports"
        detail_url = f"{base}/{target_id}"
        assert client.get(base).status_code == 401
        assert client.get(detail_url, headers=PRIVATE).status_code == 404
        candidate_id = client.get(base, headers=PRIVATE).json()["items"][0]["id"]
        assert client.get(f"{base}/{candidate_id}", headers=MUNICIPAL).status_code == 404

        first = client.get(base, headers=MUNICIPAL, params={"limit": 1}).json()
        assert first["next_offset"] == 1
        last = client.get(base, headers=MUNICIPAL, params={"limit": 1, "offset": 1}).json()
        assert last["next_offset"] is None
        assert {first["items"][0]["id"], last["items"][0]["id"]} == {target_id, other_id}
        assert client.get(base, headers=MUNICIPAL, params={"limit": 101}).status_code == 422

        with connect(pilot.sqlite_path) as connection:
            connection.execute(
                "INSERT INTO duplicate_alert (id, support_id, candidate_id, reason_code) VALUES (?, ?, ?, ?)",
                ("96729fde-e5b1-4d89-82a5-1144367b8176", target_id, candidate_id, "possible_duplicate"),
            )

        filters = {"municipality": "66001", "status": "under_review", "has_open_alert": True}
        selected = client.get(base, headers=MUNICIPAL, params=filters).json()
        assert selected["next_offset"] is None
        summary, = selected["items"]
        assert summary["id"] == target_id
        assert summary["open_alerts"] == 1
        assert set(summary) == {
            "id", "case_id", "program_id", "municipality", "support_type", "status",
            "registered_at", "updated_at", "open_alerts", "assigned_to",
        }
        for name, value in (("municipality", "76001"), ("status", "registered"), ("has_open_alert", False)):
            response = client.get(base, headers=MUNICIPAL, params={**filters, name: value})
            assert response.json() == {"items": [], "next_offset": None}

        detail = client.get(detail_url, headers=MUNICIPAL).json()
        assert set(detail) == set(summary) | {"events", "alerts"}
        assert [event["type"] for event in detail["events"]] == ["registered", "review_started"]
        assert all(set(event) == {"id", "type", "occurred_at", "recorded_at"} for event in detail["events"])
        assert detail["registered_at"] == detail["events"][0]["recorded_at"]
        assert detail["updated_at"] == detail["events"][-1]["recorded_at"]
        alert, = detail["alerts"]
        assert alert == {
            "alert_id": "96729fde-e5b1-4d89-82a5-1144367b8176",
            "kind": "possible_duplicate", "status": "pending",
            "candidate_municipality": "66001", "candidate_program_id": "privado",
        }
        with connect(pilot.sqlite_path) as connection:
            connection.execute("""
                UPDATE duplicate_alert
                SET resolution = 'test', resolved_by = 'test-agent', resolved_at = CURRENT_TIMESTAMP
                WHERE support_id = ?
            """, (target_id,))

        resolved = client.get(detail_url, headers=MUNICIPAL).json()
        assert resolved["open_alerts"] == 0
        assert resolved["alerts"] == [{**alert, "status": "resolved"}]
