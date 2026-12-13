import json
from hashlib import sha256
from sqlite3 import Row, connect

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi.testclient import TestClient

from app.checkpoint import export_manifest
from app.database import create_database_engine
from app.event_integrity import event_hash
from app.main import create_app
from test_event_integrity import create_reviewed_support
from test_supports import MUNICIPAL, PRIVATE


def _client(settings):
    return TestClient(create_app(settings))


def test_integrity_status_requires_an_institutional_credential(pilot):
    with _client(pilot) as client:
        assert client.get("/v1/integrity").status_code == 401
        assert client.get("/v1/integrity", headers={"Authorization": "Bearer invalid"}).status_code == 401


def test_integrity_status_reports_global_chain_state_without_identifiers(pilot):
    support_id = create_reviewed_support(pilot)

    with _client(pilot) as client:
        response = client.get("/v1/integrity", headers=PRIVATE)

    assert response.status_code == 200, response.text
    result = response.json()
    assert result["chains_ok"] is True
    assert result["chains"] == 1
    assert result["reason"] is None
    assert result["checkpoint"] is None
    assert result["checked_at"].endswith("Z") or result["checked_at"].endswith("+00:00")
    assert support_id not in response.text
    assert "event_hash" not in response.text


def test_integrity_status_returns_only_a_generic_reason_when_a_chain_is_altered(pilot):
    support_id = create_reviewed_support(pilot)
    with connect(pilot.sqlite_path) as database:
        database.execute("UPDATE support_event SET actor_id = 'private-value' WHERE sequence = 2")

    with _client(pilot) as client:
        response = client.get("/v1/integrity", headers=MUNICIPAL)

    assert response.status_code == 200, response.text
    result = response.json()
    assert result["chains_ok"] is False
    assert result["reason"] == "verification_failed"
    assert result["chains"] == 1
    assert "Hash inválido" not in response.text
    assert "private-value" not in response.text
    assert support_id not in response.text


def _checkpoint_settings(pilot, tmp_path):
    support_id = create_reviewed_support(pilot)
    engine = create_database_engine(pilot)
    try:
        with engine.connect() as database:
            payload = export_manifest(database)
    finally:
        engine.dispose()

    private_key = Ed25519PrivateKey.generate()
    public_key = private_key.public_key().public_bytes_raw()
    manifest_path = tmp_path / "current.json"
    signature_path = tmp_path / "current.json.sig"
    manifest_path.write_bytes(payload)
    signature_path.write_bytes(private_key.sign(payload))
    settings = pilot.model_copy(update={
        "checkpoint_public_key": public_key.hex(),
        "checkpoint_manifest_path": manifest_path,
        "checkpoint_signature_path": signature_path,
    })
    return support_id, settings, manifest_path, signature_path, public_key


def test_integrity_status_verifies_the_configured_signed_checkpoint(pilot, tmp_path):
    _, settings, manifest_path, _, public_key = _checkpoint_settings(pilot, tmp_path)
    cutoff_at = json.loads(manifest_path.read_bytes())["cutoff_at"]

    with _client(settings) as client:
        response = client.get("/v1/integrity", headers=MUNICIPAL)

    assert response.status_code == 200, response.text
    checkpoint = response.json()["checkpoint"]
    assert checkpoint == {
        "cutoff_at": cutoff_at,
        "public_key_fingerprint": sha256(public_key).hexdigest()[:16],
        "verified": True,
        "reason": None,
    }


def test_integrity_status_hides_checkpoint_verification_details(pilot, tmp_path):
    support_id, settings, manifest_path, signature_path, public_key = _checkpoint_settings(pilot, tmp_path)
    signature_path.write_bytes(bytes(64))
    cutoff_at = json.loads(manifest_path.read_bytes())["cutoff_at"]

    with _client(settings) as client:
        response = client.get("/v1/integrity", headers=MUNICIPAL)

    assert response.status_code == 200, response.text
    checkpoint = response.json()["checkpoint"]
    assert checkpoint == {
        "cutoff_at": cutoff_at,
        "public_key_fingerprint": sha256(public_key).hexdigest()[:16],
        "verified": False,
        "reason": "verification_failed",
    }
    assert "firma" not in response.text.lower()
    assert support_id not in response.text


def test_integrity_status_hides_checkpoint_prefix_failures(pilot, tmp_path):
    support_id, settings, _, _, _ = _checkpoint_settings(pilot, tmp_path)
    with connect(pilot.sqlite_path) as database:
        database.row_factory = Row
        database.execute(
            "UPDATE support_event SET actor_id = 'changed-private-value' WHERE support_id = ? AND sequence = 2",
            (support_id,),
        )
        rows = database.execute(
            "SELECT * FROM support_event WHERE support_id = ? ORDER BY sequence", (support_id,)
        ).fetchall()
        previous_hash = None
        for event in rows:
            digest = event_hash(event, previous_hash)
            database.execute(
                "UPDATE support_event SET previous_hash = ?, event_hash = ? WHERE id = ?",
                (previous_hash, digest, event["id"]),
            )
            previous_hash = digest
        database.execute(
            "UPDATE support_event_head SET event_hash = ? WHERE support_id = ?",
            (previous_hash, support_id),
        )

    with _client(settings) as client:
        response = client.get("/v1/integrity", headers=MUNICIPAL)

    assert response.status_code == 200, response.text
    result = response.json()
    assert result["chains_ok"] is True
    assert result["checkpoint"]["verified"] is False
    assert result["checkpoint"]["reason"] == "verification_failed"
    assert "prefijo" not in response.text.lower()
    assert support_id not in response.text


def test_integrity_status_detects_a_checkpointed_chain_that_was_deleted(pilot, tmp_path):
    support_id, settings, manifest_path, _, public_key = _checkpoint_settings(pilot, tmp_path)
    cutoff_at = json.loads(manifest_path.read_bytes())["cutoff_at"]
    with connect(settings.sqlite_path) as database:
        database.execute("DELETE FROM support WHERE id = ?", (support_id,))

    with _client(settings) as client:
        response = client.get("/v1/integrity", headers=MUNICIPAL)

    assert response.status_code == 200, response.text
    result = response.json()
    assert result["chains_ok"] is True
    assert result["chains"] == 0
    assert result["checkpoint"] == {
        "cutoff_at": cutoff_at,
        "public_key_fingerprint": sha256(public_key).hexdigest()[:16],
        "verified": False,
        "reason": "verification_failed",
    }
    assert support_id not in response.text
