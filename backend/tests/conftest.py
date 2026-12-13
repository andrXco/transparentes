from pathlib import Path
from sqlite3 import connect

import pytest
from alembic import command
from alembic.config import Config

from app.config import InstitutionalCredential, Settings

MUNICIPAL_TOKEN = "municipal-" * 4
PRIVATE_TOKEN = "private-" * 5
MERCHANT_ID = "1d54a15f-6645-456d-bd78-e7ad89ecbc89"


@pytest.fixture
def pilot(tmp_path, monkeypatch):
    database = tmp_path / "pilot.sqlite3"
    monkeypatch.setenv("TRANSPARENTES_DATABASE_PATH", str(database))
    command.upgrade(Config(str(Path(__file__).resolve().parents[1] / "alembic.ini")), "head")

    with connect(database) as connection:
        connection.executemany(
            "INSERT INTO organization VALUES (?, ?, ?)",
            [("municipal", "Entidad municipal de prueba", "public"),
             ("private", "Entidad privada de prueba", "private")],
        )
        connection.execute(
            "INSERT INTO program VALUES (?, ?, ?)",
            ("reactivacion", "municipal", "Reactivación ficticia"),
        )
        connection.execute("INSERT INTO merchant VALUES (?, ?, ?)", (MERCHANT_ID, "a" * 64, 1))

    return Settings(
        _env_file=None,
        institution_credentials=[
            InstitutionalCredential(actor_id="test-agent", organization_id="municipal", token=MUNICIPAL_TOKEN),
            InstitutionalCredential(actor_id="test-private", organization_id="private", token=PRIVATE_TOKEN),
        ],
    )
