from pathlib import Path
from sqlite3 import connect

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from openapi_spec_validator import validate

from app.config import Settings
from app.main import create_app

BACKEND = Path(__file__).resolve().parents[1]


def test_migrate_and_start_offline(tmp_path, monkeypatch):
    database = tmp_path / "data" / "pilot.sqlite3"
    monkeypatch.setenv("TRANSPARENTES_DATABASE_PATH", str(database))
    config = Config(str(BACKEND / "alembic.ini"))

    command.upgrade(config, "head")
    command.upgrade(config, "head")
    with connect(database) as connection:
        assert connection.execute(
            "SELECT name FROM municipality WHERE divipola = '66001'"
        ).fetchone() == ("Pereira",)

    with TestClient(create_app(Settings(_env_file=None))) as client:
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json() == {"status": "ok"}
        schema = client.get("/openapi.json")
        assert schema.status_code == 200
        validate(schema.json())
        assert schema.json()["paths"]["/health"]["get"]["operationId"] == "getHealth"
