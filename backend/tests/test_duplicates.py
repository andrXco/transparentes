from dataclasses import replace
from datetime import UTC, datetime, timedelta
from sqlite3 import connect

import pytest
from fastapi.testclient import TestClient

from app.duplicates import DuplicatePolicy, DuplicateReview, SupportOccurrence
from app.main import create_app
from app.unit_of_work import UnitOfWork
from test_supports import EXAMPLE, MUNICIPAL, OCCURRED_AT, PRIVATE


@pytest.fixture
def policy():
    # D1 is pending. These values only reproduce the provisional fixture rule.
    return DuplicatePolicy(
        window=timedelta(days=30),
        same_help=lambda target, candidate: (
            target.support_type == candidate.support_type
            and target.organization_id != candidate.organization_id
        ),
    )


def test_policy_applies_injected_window_and_program_compatibility(policy):
    target = SupportOccurrence("first", "bono", "municipal", datetime(2026, 12, 12, tzinfo=UTC))
    candidate = replace(
        target, program_id="second", organization_id="private",
        occurred_at=target.occurred_at - timedelta(days=30),
    )
    assert policy.matches(target, candidate)
    assert not policy.matches(target, replace(candidate, support_type="asesoria"))
    assert not policy.matches(target, replace(candidate, occurred_at=candidate.occurred_at - timedelta(seconds=1)))
    per_program = replace(policy, same_help=lambda left, right: left.program_id == right.program_id)
    assert not per_program.matches(target, candidate)


def create_cases(client, pilot, *, candidate_type="bono"):
    with connect(pilot.sqlite_path) as connection:
        connection.execute("INSERT INTO program VALUES ('privado', 'private', 'Programa ficticio')")
    target = client.post("/v1/supports", json=EXAMPLE, headers=MUNICIPAL)
    assert target.status_code == 201, target.text
    candidate = client.post("/v1/supports", headers=PRIVATE, json={
        **EXAMPLE,
        "program_id": "privado",
        "support_type": candidate_type,
        "source": {**EXAMPLE["source"], "organization_id": "private"},
    })
    assert candidate.status_code == 201, candidate.text
    return target.json()["id"]


def post_event(client, support_id, event_type, **fields):
    return client.post(f"/v1/supports/{support_id}/events", headers=MUNICIPAL, json={
        "type": event_type, "occurred_at": OCCURRED_AT, **fields,
    })


def approve(client, support_id):
    assert post_event(client, support_id, "review_started").status_code == 201
    assert post_event(client, support_id, "approved").status_code == 201


def test_delivery_persists_alert_and_allows_delivery_after_resolution(pilot, policy):
    review = DuplicateReview(policy)
    api = create_app(pilot, delivery_review=review)
    with TestClient(api) as client:
        support_id = create_cases(client, pilot)
        route = f"/v1/supports/{support_id}/duplicate-check"
        assert client.post(route).status_code == 401
        assert client.post(route, headers=PRIVATE).status_code == 404
        assert client.post("/v1/supports/invalid/duplicate-check", headers=MUNICIPAL).status_code == 422
        approve(client, support_id)

        blocked = post_event(client, support_id, "delivered", amount_cop=100)
        assert blocked.status_code == 409
        assert blocked.json() == {"error": {"code": "duplicate_review_required"}}
        with connect(pilot.sqlite_path) as connection:
            alert_id, = connection.execute("SELECT id FROM duplicate_alert").fetchone()
            assert connection.execute(
                "SELECT status FROM support WHERE id = ?", (support_id,)
            ).fetchone() == ("approved",)
            assert connection.execute("SELECT count(*) FROM support_event WHERE type = 'delivered'").fetchone() == (0,)

        minimal_alert = {"alert_id": alert_id, "reason_code": "possible_duplicate", "status": "pending"}
        expected = {"status": "review_required", "alerts": [minimal_alert]}
        assert client.post(route, headers=MUNICIPAL).json() == expected
        assert client.post(route, headers=MUNICIPAL).json() == expected

        with UnitOfWork(api.state.engine).write() as connection:
            assert review.resolve(connection, support_id, alert_id, "test-agent", "Reviewed")
            assert not review.resolve(connection, support_id, alert_id, "test-agent", "Overwrite")
        assert client.post(route, headers=MUNICIPAL).json() == {
            "status": "clear", "alerts": [{**minimal_alert, "status": "resolved"}],
        }
        assert post_event(client, support_id, "delivered", amount_cop=100).status_code == 201


def test_compatible_support_can_be_delivered(pilot, policy):
    with TestClient(create_app(pilot, delivery_review=DuplicateReview(policy))) as client:
        support_id = create_cases(client, pilot, candidate_type="asesoria")
        checked = client.post(f"/v1/supports/{support_id}/duplicate-check", headers=MUNICIPAL)
        assert checked.json() == {"status": "clear", "alerts": []}
        approve(client, support_id)
        assert post_event(client, support_id, "delivered", amount_cop=100).status_code == 201


def test_failed_delivery_rolls_back_review_and_event_writes(pilot, policy):
    review = DuplicateReview(policy)

    def review_and_resolve(connection, support_id, _event):
        result = review.check(connection, support_id)
        alert_id = str(result.alerts[0].alert_id)
        return review.resolve(connection, support_id, alert_id, "test-agent", "Reviewed")

    api = create_app(pilot, delivery_review=review_and_resolve)
    with TestClient(api, raise_server_exceptions=False) as client:
        support_id = create_cases(client, pilot)
        approve(client, support_id)
        with connect(pilot.sqlite_path) as connection:
            connection.execute("""
                CREATE TRIGGER fail_delivery BEFORE UPDATE ON support
                WHEN NEW.status = 'delivered'
                BEGIN SELECT RAISE(ABORT, 'test delivery write failure'); END
            """)
        assert post_event(client, support_id, "delivered", amount_cop=100).status_code == 500

    with connect(pilot.sqlite_path) as connection:
        assert connection.execute("SELECT count(*) FROM duplicate_alert").fetchone() == (0,)
        assert connection.execute("SELECT count(*) FROM support_event WHERE type = 'delivered'").fetchone() == (0,)
        assert connection.execute(
            "SELECT status FROM support WHERE id = ?", (support_id,)
        ).fetchone() == ("approved",)
