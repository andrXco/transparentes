from pathlib import Path
from sqlite3 import connect

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from app.cli import main
from app.main import create_app
from test_supports import EXAMPLE, MUNICIPAL, OCCURRED_AT
from tests.test_imports import settings


def create_reviewed_support(pilot):
    with TestClient(create_app(pilot)) as client:
        created = client.post("/v1/supports", json=EXAMPLE, headers=MUNICIPAL)
        assert created.status_code == 201, created.text
        support_id = created.json()["id"]
        reviewed = client.post(
            f"/v1/supports/{support_id}/events", headers=MUNICIPAL,
            json={"type": "review_started", "occurred_at": OCCURRED_AT},
        )
        assert reviewed.status_code == 201, reviewed.text
    return support_id


@pytest.mark.parametrize(("change", "message"), [
    ("UPDATE support_event SET actor_id = 'private-value' WHERE sequence = 2", "Hash inválido"),
    ("DELETE FROM support_event WHERE sequence = 1", "Falta un evento"),
    ("DELETE FROM support_event WHERE sequence = 2", "La cabeza no coincide"),
])
def test_integrity_detects_changes_without_exposing_event_data(pilot, capsys, change, message):
    support_id = create_reviewed_support(pilot)
    assert main(["integrity", "verify"], pilot) == 0
    capsys.readouterr()
    with connect(pilot.sqlite_path) as db:
        db.execute(change)
    assert main(["integrity", "verify"], pilot) == 1
    output = capsys.readouterr().err
    assert message in output
    assert "private-value" not in output
    assert support_id not in output


def test_migration_backfills_existing_events_and_seed_preserves_the_chain(settings):
    assert main(["demo", "seed", "--city", "66001"], settings) == 0
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    command.downgrade(config, "0005")
    with connect(settings.sqlite_path) as db:
        before = db.execute("SELECT * FROM support_event ORDER BY support_id, sequence").fetchall()
    command.upgrade(config, "head")
    assert main(["demo", "seed", "--city", "66001"], settings) == 0
    assert main(["integrity", "verify"], settings) == 0
    with connect(settings.sqlite_path) as db:
        migrated = db.execute("SELECT * FROM support_event ORDER BY support_id, sequence").fetchall()
        assert [row[:-3] for row in migrated] == before
        assert all(row[-3] == 1 and len(row[-1]) == 64 for row in migrated)


def test_event_and_head_roll_back_with_the_transition(pilot):
    support_id = create_reviewed_support(pilot)
    with connect(pilot.sqlite_path) as db:
        before = db.execute("SELECT * FROM support_event_head").fetchone()
        db.execute("""
            CREATE TRIGGER reject_approval BEFORE UPDATE ON support
            WHEN NEW.status = 'approved'
            BEGIN SELECT RAISE(ABORT, 'synthetic write failure'); END
        """)
    with TestClient(create_app(pilot), raise_server_exceptions=False) as client:
        response = client.post(
            f"/v1/supports/{support_id}/events", headers=MUNICIPAL,
            json={"type": "approved", "occurred_at": OCCURRED_AT},
        )
        assert response.status_code == 500
    with connect(pilot.sqlite_path) as db:
        assert db.execute("SELECT * FROM support_event_head").fetchone() == before
        assert db.execute("SELECT sequence FROM support_event ORDER BY sequence").fetchall() == [(1,), (2,)]
    assert main(["integrity", "verify"], pilot) == 0
