from hashlib import sha256
from sqlite3 import connect

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import create_engine

from app.event_integrity import verify_event_chains
from app.evidence import MAX_EVIDENCE_BYTES
from app.main import create_app
from test_merchants import IDENTITY
from test_supports import EXAMPLE, MUNICIPAL, OCCURRED_AT, PRIVATE

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64 + b"DEMO-evidence"
PDF = b"%PDF-1.7\n% DEMO evidence\n%%EOF\n"


@pytest.fixture
def settings(pilot, tmp_path):
    return pilot.model_copy(update={
        "evidence_path": tmp_path / "evidence",
        "identity_key": SecretStr("synthetic-test-key-" * 3),
    })


def delivered_support(client, merchant_id=EXAMPLE["merchant_id"], external_id="case-1"):
    source = {**EXAMPLE["source"], "external_id": external_id}
    request = {**EXAMPLE, "merchant_id": merchant_id, "source": source}
    created = client.post("/v1/supports", json=request, headers=MUNICIPAL)
    assert created.status_code == 201, created.text
    support = created.json()
    route = f"/v1/supports/{support['id']}/events"
    events = {}
    for stage in ("review_started", "approved", "delivered"):
        body = {"type": stage, "occurred_at": OCCURRED_AT}
        if stage == "delivered":
            body["amount_cop"] = 150000
        response = client.post(route, json=body, headers=MUNICIPAL)
        assert response.status_code == 201, response.text
        events[stage] = response.json()["id"]
    return support, events


def upload(client, support, event_id, data, *, name="evidencia.png", content_type="image/png", headers=MUNICIPAL):
    return client.post(
        f"/v1/supports/{support['id']}/events/{event_id}/evidence",
        files={"file": (name, data, content_type)},
        headers=headers,
    )


def test_owner_attaches_and_downloads_evidence_by_content_hash(settings):
    with TestClient(create_app(settings, delivery_review=lambda *_: True)) as client:
        support, events = delivered_support(client)
        response = upload(client, support, events["delivered"], PNG)
        assert response.status_code == 201, response.text
        evidence = response.json()
        assert evidence["sha256"] == sha256(PNG).hexdigest()
        assert evidence["media_type"] == "image/png"
        assert evidence["size_bytes"] == len(PNG)
        assert set(evidence) == {"evidence_id", "sha256", "media_type", "size_bytes", "uploaded_at"}

        stored = settings.evidence_dir / evidence["sha256"]
        assert stored.read_bytes() == PNG
        again = upload(client, support, events["delivered"], PNG, name="otra.png")
        assert again.status_code == 201 and again.json()["evidence_id"] == evidence["evidence_id"]

        route = f"/v1/supports/{support['id']}/events/{events['delivered']}/evidence/{evidence['evidence_id']}"
        download = client.get(route, headers=MUNICIPAL)
        assert download.status_code == 200
        assert download.content == PNG
        assert download.headers["content-type"] == "image/png"
        assert download.headers["content-disposition"].startswith("attachment;")
        assert download.headers["x-content-type-options"] == "nosniff"
        assert download.headers["cache-control"] == "no-store"


@pytest.mark.parametrize("data, content_type", [
    (b"<html><script>alert(1)</script></html>", "image/png"),
    (b"GIF89a" + b"\x00" * 32, "image/gif"),
    (b"MZ\x90\x00 not a pdf", "application/pdf"),
    (b"", "image/png"),
])
def test_the_real_file_type_is_checked_not_the_declared_one(settings, data, content_type):
    with TestClient(create_app(settings, delivery_review=lambda *_: True)) as client:
        support, events = delivered_support(client)
        response = upload(client, support, events["delivered"], data, content_type=content_type)
        assert response.status_code == 422
        assert response.json() == {"error": {"code": "invalid_request"}}
    assert not settings.evidence_dir.exists() or not any(settings.evidence_dir.iterdir())


def test_files_over_five_megabytes_are_rejected(settings):
    with TestClient(create_app(settings, delivery_review=lambda *_: True)) as client:
        support, events = delivered_support(client)
        too_big = PDF + b"0" * (MAX_EVIDENCE_BYTES - len(PDF) + 1)
        response = upload(client, support, events["delivered"], too_big, content_type="application/pdf")
        assert response.status_code == 413
        assert response.json() == {"error": {"code": "invalid_request"}}
        exact = PDF + b"0" * (MAX_EVIDENCE_BYTES - len(PDF))
        accepted = upload(client, support, events["delivered"], exact, content_type="application/pdf")
        assert accepted.status_code == 201, accepted.text


def test_only_the_owner_entity_reaches_the_evidence(settings):
    with TestClient(create_app(settings, delivery_review=lambda *_: True)) as client:
        support, events = delivered_support(client)
        evidence = upload(client, support, events["delivered"], PNG).json()
        base = f"/v1/supports/{support['id']}/events/{events['delivered']}/evidence"

        assert upload(client, support, events["delivered"], PNG, headers=PRIVATE).status_code == 404
        assert client.get(f"{base}/{evidence['evidence_id']}", headers=PRIVATE).status_code == 404
        assert client.get(f"{base}/{evidence['evidence_id']}").status_code == 401
        assert upload(client, support, events["delivered"], PNG, headers={}).status_code == 401
        # An event of the same support that is not a delivery cannot carry evidence.
        assert upload(client, support, events["approved"], PNG).status_code == 409
        other, _ = delivered_support(client, external_id="case-2")
        foreign_event = f"/v1/supports/{other['id']}/events/{events['delivered']}/evidence"
        assert client.post(foreign_event, files={"file": ("a.png", PNG, "image/png")}, headers=MUNICIPAL).status_code == 404


def test_a_tampered_file_is_never_served(settings):
    with TestClient(create_app(settings, delivery_review=lambda *_: True)) as client:
        support, events = delivered_support(client)
        evidence = upload(client, support, events["delivered"], PNG).json()
        (settings.evidence_dir / evidence["sha256"]).write_bytes(PNG + b"tampered")
        route = f"/v1/supports/{support['id']}/events/{events['delivered']}/evidence/{evidence['evidence_id']}"
        response = client.get(route, headers=MUNICIPAL)
        assert response.status_code == 503
        assert response.json() == {"error": {"code": "unavailable"}}


def test_evidence_survives_a_restart_and_leaves_the_event_chain_intact(settings):
    with TestClient(create_app(settings, delivery_review=lambda *_: True)) as client:
        support, events = delivered_support(client)
    with connect(settings.sqlite_path) as connection:
        before = connection.execute("SELECT * FROM support_event ORDER BY support_id, sequence").fetchall()
        heads = connection.execute("SELECT * FROM support_event_head ORDER BY support_id").fetchall()

    with TestClient(create_app(settings)) as client:
        evidence = upload(client, support, events["delivered"], PDF, content_type="application/pdf").json()

    with TestClient(create_app(settings)) as restarted:
        route = f"/v1/supports/{support['id']}/events/{events['delivered']}/evidence/{evidence['evidence_id']}"
        response = restarted.get(route, headers=MUNICIPAL)
        assert response.status_code == 200 and response.content == PDF

    with connect(settings.sqlite_path) as connection:
        assert connection.execute("SELECT * FROM support_event ORDER BY support_id, sequence").fetchall() == before
        assert connection.execute("SELECT * FROM support_event_head ORDER BY support_id").fetchall() == heads
    engine = create_engine(f"sqlite:///{settings.sqlite_path}")
    with engine.connect() as connection:
        assert verify_event_chains(connection) is None
    engine.dispose()


def test_holder_sees_only_the_fingerprints(settings):
    with TestClient(create_app(settings, delivery_review=lambda *_: True)) as client:
        merchant = client.post("/v1/merchants", json=IDENTITY).json()
        support, events = delivered_support(client, merchant["merchant_id"])
        own = {"Authorization": f"Bearer {merchant['access_token']}"}
        route = f"/v1/me/supports/{support['case_id']}"
        assert client.get(route, headers=own).json()["evidence_count"] == 0

        upload(client, support, events["delivered"], PNG)
        upload(client, support, events["delivered"], PDF, content_type="application/pdf")
        history = client.get(route, headers=own).json()
        assert history["evidence_count"] == 2
        assert history["evidence_sha256"] == [sha256(PNG).hexdigest(), sha256(PDF).hexdigest()]
        assert "evidence_id" not in str(history) and "DEMO-evidence" not in str(history)

        base = f"/v1/supports/{support['id']}/events/{events['delivered']}/evidence"
        evidence_id = upload(client, support, events["delivered"], PNG).json()["evidence_id"]
        assert client.get(f"{base}/{evidence_id}", headers=own).status_code == 401


def test_an_unwritable_evidence_directory_is_reported_as_unavailable(settings, tmp_path):
    blocked = tmp_path / "not-a-directory"
    blocked.write_text("a file where the evidence directory should be")
    settings = settings.model_copy(update={"evidence_path": blocked})
    with TestClient(create_app(settings, delivery_review=lambda *_: True)) as client:
        support, events = delivered_support(client)
        response = upload(client, support, events["delivered"], PNG)
        assert response.status_code == 503
        assert response.json() == {"error": {"code": "unavailable"}}
    with connect(settings.sqlite_path) as connection:
        assert connection.execute("SELECT COUNT(*) FROM delivery_evidence").fetchone() == (0,)
