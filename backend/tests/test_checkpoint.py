import json
from hashlib import sha256
from sqlite3 import Row, connect

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi.testclient import TestClient

from app.cli import main
from app.event_integrity import event_hash
from app.main import create_app
from test_event_integrity import create_reviewed_support
from test_supports import MUNICIPAL, OCCURRED_AT


@pytest.fixture
def checkpoint(pilot, tmp_path, capsys):
    support_id = create_reviewed_support(pilot)
    path = tmp_path / "manifest.json"
    signature = tmp_path / "manifest.json.sig"
    export = ["integrity", "checkpoint", "export", "--output", str(path)]
    assert main(export, pilot) == 0
    payload = path.read_bytes()
    key = Ed25519PrivateKey.generate()
    signature.write_bytes(key.sign(payload))
    settings = pilot.model_copy(update={
        "checkpoint_public_key": key.public_key().public_bytes_raw().hex(),
    })
    verify = ["integrity", "checkpoint", "verify", "--manifest", str(path), "--signature", str(signature)]
    capsys.readouterr()
    return support_id, path, signature, key, settings, export, verify


def test_export_format_preserves_file_and_legitimate_events_extend_it(checkpoint):
    support_id, path, _, _, settings, export, verify = checkpoint
    original = path.read_bytes()
    document = json.loads(original)
    assert document["version"] == 1
    assert document["cutoff_at"].endswith("Z")
    assert document["chain_count"] == 1
    chain, = document["chains"]
    assert chain["sequence"] == 2
    assert chain["support_ref"] == sha256(
        b"transparentes.checkpoint.support.v1\x00" + support_id.encode()
    ).hexdigest()
    assert document["root"] == sha256(
        json.dumps(document["chains"], sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    assert original == json.dumps(document, sort_keys=True, separators=(",", ":")).encode()
    assert support_id.encode() not in original

    assert main(export, settings) == 1
    assert path.read_bytes() == original
    assert main(verify, settings) == 0
    with TestClient(create_app(settings)) as client:
        response = client.post(
            f"/v1/supports/{support_id}/events", headers=MUNICIPAL,
            json={"type": "approved", "occurred_at": OCCURRED_AT},
        )
        assert response.status_code == 201, response.text
    assert main(verify, settings) == 0


@pytest.mark.parametrize(("mutation", "message"), [
    ("UPDATE support_event SET actor_id = 'alterado' WHERE sequence = 2", "Hash inválido"),
    ("DELETE FROM support_event WHERE sequence = 2", "La cabeza no coincide"),
    ("DELETE FROM support", "Falta un apoyo certificado"),
])
def test_checkpoint_detects_changed_or_missing_history(checkpoint, capsys, mutation, message):
    support_id, _, _, _, settings, _, verify = checkpoint
    with connect(settings.sqlite_path) as db:
        db.execute(mutation)
    assert main(verify, settings) == 1
    output = capsys.readouterr().err
    assert message in output
    assert support_id not in output


def test_checkpoint_rejects_rebuilt_history_even_when_local_verification_passes(checkpoint, capsys):
    support_id, _, _, _, settings, _, verify = checkpoint
    with connect(settings.sqlite_path) as db:
        db.row_factory = Row
        db.execute("UPDATE support_event SET actor_id = 'alterado' WHERE sequence = 1")
        previous = None
        for event in db.execute("SELECT * FROM support_event ORDER BY sequence").fetchall():
            digest = event_hash(event, previous)
            db.execute("UPDATE support_event SET previous_hash = ?, event_hash = ? WHERE id = ?",
                       (previous, digest, event["id"]))
            previous = digest
        db.execute("UPDATE support_event_head SET event_hash = ? WHERE support_id = ?", (previous, support_id))
    assert main(["integrity", "verify"], settings) == 0
    assert main(verify, settings) == 1
    assert "cadena actual no conserva el prefijo certificado" in capsys.readouterr().err


def test_checkpoint_rejects_bad_signature_and_signed_bad_root(checkpoint, capsys):
    _, path, signature, key, settings, _, verify = checkpoint
    assert main(verify, settings.model_copy(update={"checkpoint_public_key": "00" * 31})) == 1
    assert "64 caracteres hexadecimales" in capsys.readouterr().err
    signature.write_bytes(bytes(64))
    assert main(verify, settings) == 1
    assert "firma Ed25519 no es válida" in capsys.readouterr().err

    manifest = json.loads(path.read_bytes())
    manifest["root"] = "0" * 64
    payload = json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode()
    path.write_bytes(payload)
    signature.write_bytes(key.sign(payload))
    assert main(verify, settings) == 1
    assert "la raíz del manifiesto no coincide" in capsys.readouterr().err
