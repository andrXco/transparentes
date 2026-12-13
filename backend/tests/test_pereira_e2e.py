"""Offline acceptance from a fresh database, using only synthetic Pereira data."""

import json
from contextlib import closing
from secrets import token_urlsafe
from sqlite3 import connect

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from app import cli
from app.config import BACKEND_DIR, Settings
from app.main import create_app


CITY = "66001"
MUNICIPAL = "alcaldia-pereira"
PRIVATE = "fondo-comercio-demo"
PROGRAMS = {MUNICIPAL: "reactivacion-pereira", PRIVATE: "fondo-reactiva-demo"}
WHEN = "2026-12-12T14:30:00Z"
KIND = "prueba-e2e"


def prepare(tmp_path, monkeypatch):
    database = tmp_path / "pereira.sqlite3"
    credentials = [
        {"organization_id": org, "actor_id": f"qa-{org}", "token": token_urlsafe(32)}
        for org in PROGRAMS
    ]
    monkeypatch.setenv("TRANSPARENTES_DATABASE_PATH", str(database))
    monkeypatch.setenv("TRANSPARENTES_IDENTITY_KEY", token_urlsafe(32))
    monkeypatch.setenv("TRANSPARENTES_INSTITUTION_CREDENTIALS", json.dumps(credentials))
    monkeypatch.setenv("TRANSPARENTES_TERRITORY_SOURCE", "snapshot")
    monkeypatch.setenv("TRANSPARENTES_SUPPRESSION_THRESHOLD", "5")
    monkeypatch.setenv("TRANSPARENTES_SUPPRESSION_MIN_MERCHANTS", "5")
    monkeypatch.setenv("TRANSPARENTES_DUPLICATE_WINDOW_DAYS", "30")
    command.upgrade(Config(str(BACKEND_DIR / "alembic.ini")), "head")
    settings = Settings(_env_file=None)
    def seed_counts():
        assert cli.main(["demo", "seed", "--city", CITY], settings) == 0
        with closing(connect(database)) as db:
            return db.execute("""
                SELECT (SELECT count(*) FROM merchant), (SELECT count(*) FROM support),
                       (SELECT count(*) FROM source_record), (SELECT count(*) FROM support_event)
            """).fetchone()

    first = seed_counts()
    assert first[0] >= 5 and first[1] == first[2] >= 7
    assert seed_counts() == first
    assert cli.main(["analytics", "refresh"], settings) == 0
    return settings


def register(client, merchant, external, organization=MUNICIPAL):
    result = client.post("/v1/supports", json={
        "merchant_id": merchant, "program_id": PROGRAMS[organization],
        "municipality": CITY, "support_type": KIND, "occurred_at": WHEN,
        "source": {"organization_id": organization, "system": "qa", "external_id": external},
    })
    assert result.status_code == 201
    return result.json()["id"]


def deliver(client, support, settings, *, duplicate):
    path = f"/v1/supports/{support}"

    def event(kind, expected=201, **fields):
        response = client.post(f"{path}/events", json={"type": kind, "occurred_at": WHEN, **fields})
        assert response.status_code == expected
        return response.json()

    event("review_started")
    event("approved")
    if duplicate:
        blocked = event("delivered", expected=409, amount_cop=100)
        assert blocked["error"]["code"] == "duplicate_review_required"
        review = client.post(f"{path}/duplicate-check").json()
        assert review["status"] == "review_required"
        alert, = review["alerts"]
        assert cli.main([
            "duplicates", "resolve", "--support-id", support, "--alert-id", alert["alert_id"],
            "--reason", "Revisión de prueba",
        ], settings) == 0
        assert client.post(f"{path}/duplicate-check").json()["status"] == "clear"
    delivery = event("delivered", amount_cop=100)
    return delivery["id"]


def test_pereira_offline_acceptance(tmp_path, monkeypatch):
    settings = prepare(tmp_path, monkeypatch)
    tokens = {item.organization_id: item.token for item in settings.institution_credentials}
    # Only replace the interactive prompt. The CLI still authenticates the token.
    monkeypatch.setattr(cli, "getpass", lambda _: tokens[MUNICIPAL].get_secret_value())
    with closing(connect(settings.sqlite_path)) as db:
        merchants = [row[0] for row in db.execute("SELECT id FROM merchant ORDER BY id LIMIT 5")]
    assert len(merchants) == 5

    with TestClient(create_app(settings)) as client:
        def authenticate(org):
            client.headers["Authorization"] = f"Bearer {tokens[org].get_secret_value()}"

        authenticate(MUNICIPAL)
        original = cli.import_row(cli.read_csv(cli.FIXTURES_DIR / "pereira" / "municipal.csv")[0])
        changed = original | {"support_type": KIND}
        conflict = client.post("/v1/imports", json={"rows": [changed]})
        assert conflict.status_code == 200
        assert conflict.json()["rows"] == [
            {"row": 1, "status": "rejected", "error_code": "origin_conflict"}
        ]

        for index, merchant in enumerate(merchants):
            support = register(client, merchant, f"target-{index}")
            if index < 2:
                org = (MUNICIPAL, PRIVATE)[index]
                authenticate(org)
                register(client, merchant, f"candidate-{index}", org)
                authenticate(MUNICIPAL)
            delivery = deliver(client, support, settings, duplicate=index < 2)
            if index == 0:
                corrected = client.post(f"/v1/supports/{support}/events", json={
                    "type": "corrected", "occurred_at": WHEN, "amount_cop": 125,
                    "corrects_event_id": delivery, "reason": "Corrección de prueba",
                })
                assert corrected.status_code == 201
            if index in (3, 4):
                assert cli.main(["analytics", "refresh"], settings) == 0
                del client.headers["Authorization"]
                result = client.get("/v1/public/summary", params={"support_type": KIND})
                assert result.status_code == 200
                summary = result.json()
                assert set(summary) == {"source", "simulated", "cutoff_at", "cells"}
                assert summary["simulated"] is True
                expected = {"municipality": CITY, "period": "2026-12", "support_type": KIND,
                            "count": 5, "amount_cop": 525}
                assert summary["cells"] == ([] if index == 3 else [expected])
                if index == 3:
                    authenticate(MUNICIPAL)

        response = client.get("/v1/public/territories", params={"municipality": CITY})
        assert response.status_code == 200
        indicators = response.json()["indicators"]
        assert sorted(item["geography_level"] for item in indicators) == [
            "chamber_jurisdiction", "metropolitan_area", "municipality", "municipality",
        ]
        assert all(item["simulated"] is False for item in indicators)
        for field in ("merchant_count", "merchant_id", "digest", "external_id", "document_number", *merchants):
            assert field not in result.text and field not in response.text

def test_imported_merchant_claim(tmp_path, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from uuid import uuid4

    from app.identity import SyntheticIdentity, identity_key

    settings = prepare(tmp_path, monkeypatch)
    settings.claim_attempt_limit = 3
    credentials = {item.organization_id: item.token.get_secret_value()
                   for item in settings.institution_credentials}
    rows = cli.read_csv(cli.FIXTURES_DIR / "pereira" / "municipal.csv")
    with closing(connect(settings.sqlite_path)) as db:
        for row in rows:
            identity = cli.import_row(row)["identity"]
            version, fingerprint = identity_key(SyntheticIdentity.model_validate(identity), settings)
            match = db.execute("""
                SELECT s.case_id, m.id FROM support AS s
                JOIN merchant AS m ON m.id = s.merchant_id
                JOIN program AS p ON p.id = s.program_id
                WHERE m.identity_digest = ? AND m.key_version = ?
                    AND p.organization_id = ? AND s.status = 'delivered'
                LIMIT 1
            """, (fingerprint, version, MUNICIPAL)).fetchone()
            if match:
                break
        assert match is not None
        case_id, merchant_id = match

    issue_url = f"/v1/supports/{case_id}/merchant-claim"
    redeem_url = "/v1/merchants/claim"
    merchant_data = {**identity, "case_id": case_id}
    owner = {"Authorization": f"Bearer {credentials[MUNICIPAL]}"}
    other = {"Authorization": f"Bearer {credentials[PRIVATE]}"}
    with TestClient(create_app(settings)) as client:
        assert client.post(issue_url, headers=other).status_code == 404
        first = client.post(issue_url, headers=owner)
        second = client.post(issue_url, headers=owner)
        assert first.status_code == second.status_code == 201
        assert first.headers["Cache-Control"] == "no-store"

        invalid = client.post(redeem_url, json=merchant_data | {"code": first.json()["code"]})
        assert invalid.status_code == 404
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(
                lambda _: client.post(redeem_url, json=merchant_data | {"code": second.json()["code"]}),
                range(2),
            ))
        assert sorted(result.status_code for result in results) == [201, 404]
        rejected = next(result for result in results if result.status_code == 404)
        assert rejected.json() == invalid.json()
        issued = next(result.json() for result in results if result.status_code == 201)
        assert issued["merchant_id"] == merchant_id
        bearer = {"Authorization": f"Bearer {issued['access_token']}"}
        assert client.post(f"/v1/me/supports/{case_id}/lookup", json=identity, headers=bearer).status_code == 200
        assert client.post(f"/v1/me/supports/{case_id}/confirmation", headers=bearer).status_code == 200
        absent = client.post(redeem_url, json=merchant_data | {"case_id": str(uuid4())})
        assert absent.status_code == 404
        assert absent.json() == rejected.json()
        limited = client.post(redeem_url, json=merchant_data | {"case_id": str(uuid4())})
        assert limited.status_code == 429
