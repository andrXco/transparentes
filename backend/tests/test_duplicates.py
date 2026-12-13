from dataclasses import replace
from datetime import UTC, datetime, timedelta
from sqlite3 import connect

import pytest
from fastapi.testclient import TestClient

from app.cli import main
from app.duplicates import DuplicatePolicy, DuplicateReview, SupportOccurrence
from app.main import create_app
from app.unit_of_work import UnitOfWork
from conftest import MUNICIPAL_TOKEN, PRIVATE_TOKEN
from test_supports import EXAMPLE, MUNICIPAL, OCCURRED_AT, PRIVATE


@pytest.fixture
def policy():
    # An injected policy can limit matching to different organizations.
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
            alert_id, = connection.execute(
                "SELECT id FROM duplicate_alert WHERE support_id = ?", (support_id,)
            ).fetchone()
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


def test_default_review_matches_across_organizations(pilot):
    with TestClient(create_app(pilot)) as client:
        support_id = create_cases(client, pilot)
        assert client.post(
            f"/v1/supports/{support_id}/duplicate-check", headers=MUNICIPAL
        ).json()["status"] == "review_required"


@pytest.mark.parametrize(("window", "expected"), [(30, "review_required"), (29, "clear")])
def test_default_review_compares_same_organization_across_municipalities(pilot, window, expected):
    with connect(pilot.sqlite_path) as connection:
        connection.execute("INSERT INTO municipality VALUES ('99999', 'Municipio ficticio')")

    settings = pilot.model_copy(update={"duplicate_window_days": window})
    with TestClient(create_app(settings)) as client:
        target = client.post("/v1/supports", json=EXAMPLE, headers=MUNICIPAL)
        candidate = client.post("/v1/supports", headers=MUNICIPAL, json={
            **EXAMPLE,
            "municipality": "99999",
            "occurred_at": (datetime.fromisoformat(OCCURRED_AT) - timedelta(days=30)).isoformat(),
            "source": {**EXAMPLE["source"], "external_id": "other-municipality"},
        })
        assert target.status_code == candidate.status_code == 201
        assert client.post(
            f"/v1/supports/{target.json()['id']}/duplicate-check", headers=MUNICIPAL
        ).json()["status"] == expected


def test_cli_resolution_requires_owning_institution_and_preserves_audit(pilot, monkeypatch, capsys):
    with TestClient(create_app(pilot)) as client:
        support_id = create_cases(client, pilot)
        approve(client, support_id)
        assert post_event(client, support_id, "delivered", amount_cop=100).status_code == 409
        route = f"/v1/supports/{support_id}/duplicate-check"
        alert, = client.post(route, headers=MUNICIPAL).json()["alerts"]
        arguments = [
            "duplicates", "resolve", "--support-id", support_id,
            "--alert-id", alert["alert_id"], "--reason", "  Revisión institucional  ",
        ]

        monkeypatch.setattr("app.cli.getpass", lambda _: "invalid")
        assert main(arguments, pilot) == 1
        assert capsys.readouterr().err == "unauthenticated\n"
        monkeypatch.setattr("app.cli.getpass", lambda _: PRIVATE_TOKEN)
        assert main(arguments, pilot) == 1
        assert capsys.readouterr().err == "not_found\n"
        assert client.post(route, headers=MUNICIPAL).json()["alerts"] == [alert]

        monkeypatch.setattr("app.cli.getpass", lambda _: MUNICIPAL_TOKEN)
        assert main(arguments, pilot) == 0
        assert main([*arguments[:-1], "Sobrescritura"], pilot) == 1
        assert capsys.readouterr().err == "not_found\n"
        assert client.post(route, headers=MUNICIPAL).json() == {
            "status": "clear", "alerts": [{**alert, "status": "resolved"}],
        }
        assert post_event(client, support_id, "delivered", amount_cop=100).status_code == 201

    with connect(pilot.sqlite_path) as connection:
        reason, actor, resolved_at = connection.execute(
            "SELECT resolution, resolved_by, resolved_at FROM duplicate_alert"
        ).fetchone()
        assert (reason, actor) == ("Revisión institucional", "test-agent")
        assert datetime.fromisoformat(resolved_at)


def test_http_resolution_reuses_review_and_unblocks_delivery(pilot, policy):
    api = create_app(pilot, delivery_review=DuplicateReview(policy))
    with TestClient(api) as client:
        support_id = create_cases(client, pilot)
        approve(client, support_id)
        assert post_event(client, support_id, "delivered", amount_cop=100).status_code == 409
        with connect(pilot.sqlite_path) as connection:
            alert_id, = connection.execute(
                "SELECT id FROM duplicate_alert WHERE support_id = ?", (support_id,)
            ).fetchone()
            other_alert, other_support = connection.execute(
                "SELECT id, support_id FROM duplicate_alert WHERE support_id != ?", (support_id,)
            ).fetchone()
        route = f"/v1/supports/{support_id}/duplicate-alerts/{alert_id}/resolution"
        body = {"reason": "  Apoyo compatible verificado  "}

        assert client.post(route, json=body).status_code == 401
        assert client.post(route, json=body, headers=PRIVATE).json() == {"error": {"code": "not_found"}}
        assert client.post(route, json={"reason": " "}, headers=MUNICIPAL).status_code == 422
        assert client.post(route, json={**body, "decision": "fraud"}, headers=MUNICIPAL).status_code == 422
        foreign = f"/v1/supports/{support_id}/duplicate-alerts/{other_alert}/resolution"
        assert client.post(foreign, json=body, headers=MUNICIPAL).status_code == 404
        unknown = f"/v1/supports/{support_id}/duplicate-alerts/00000000-0000-4000-8000-000000000000/resolution"
        assert client.post(unknown, json=body, headers=MUNICIPAL).status_code == 404

        resolved = client.post(route, json=body, headers=MUNICIPAL)
        assert resolved.status_code == 200, resolved.text
        assert resolved.json() == {
            "status": "clear",
            "alerts": [{"alert_id": alert_id, "reason_code": "possible_duplicate", "status": "resolved"}],
        }
        repeated = client.post(route, json={"reason": "Overwrite"}, headers=MUNICIPAL)
        assert repeated.status_code == 409
        assert repeated.json() == {"error": {"code": "invalid_transition"}}

        with connect(pilot.sqlite_path) as connection:
            reason, actor, resolved_at = connection.execute(
                "SELECT resolution, resolved_by, resolved_at FROM duplicate_alert WHERE id = ?", (alert_id,)
            ).fetchone()
            assert reason == "Apoyo compatible verificado"
            assert actor == "test-agent"  # actor_id of the municipal credential in conftest
            assert datetime.fromisoformat(resolved_at)
            # The other entity's alert stays pending: each owner resolves its own side.
            assert connection.execute(
                "SELECT resolution FROM duplicate_alert WHERE id = ?", (other_alert,)
            ).fetchone() == (None,)
            assert connection.execute(
                "SELECT count(*) FROM support_event WHERE support_id = ? AND type = 'delivered'", (support_id,)
            ).fetchone() == (0,)
        assert other_support != support_id
        assert post_event(client, support_id, "delivered", amount_cop=100).status_code == 201


def test_http_resolution_without_duplicate_review_is_unavailable(pilot):
    api = create_app(pilot, delivery_review=lambda *_: True)
    with TestClient(api) as client:
        support_id = client.post("/v1/supports", json=EXAMPLE, headers=MUNICIPAL).json()["id"]
        route = f"/v1/supports/{support_id}/duplicate-alerts/00000000-0000-4000-8000-000000000000/resolution"
        assert client.post(route, json={"reason": "x"}, headers=MUNICIPAL).status_code == 503
