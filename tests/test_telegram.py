from unittest.mock import Mock, patch

import pytest
from fastapi.testclient import TestClient

from services.telegram_bot.bot import OperationalAdapter, assess, create_app

SECRET = "synthetic-secret"
HEADERS = {"X-Telegram-Bot-Api-Secret-Token": SECRET}


def send(client, uid, text, actor=123, **extra):
    return client.post(
        "/telegram/webhook",
        headers=HEADERS,
        json={
            "update_id": uid,
            "message": {
                "from": {"id": actor},
                "chat": {"id": actor, "type": "private"},
                "text": text,
                **extra,
            },
        },
    )


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(str(tmp_path / "state.sqlite"), SECRET, True)) as c:
        yield c


def test_webhook_auth_disabled_and_size(client):
    assert client.post("/telegram/webhook", json={}).status_code == 403
    assert (
        client.post(
            "/telegram/webhook",
            content=b"x" * 17000,
            headers={**HEADERS, "Content-Type": "application/json"},
        ).status_code
        == 413
    )
    with TestClient(create_app(secret=SECRET, demo=False)) as off:
        assert send(off, 1, "/start").status_code == 503
        assert off.get("/health/live").json()["mode"] == "intake_disabled"


def test_duplicate_and_restart(tmp_path):
    path = str(tmp_path / "state.sqlite")
    with TestClient(create_app(path, SECRET, True)) as c:
        first = send(c, 1, "/hogar").json()
        assert send(c, 1, "/hogar").json() == first
        assert send(c, 2, "acepto").status_code == 200
    with TestClient(create_app(path, SECRET, True)) as c:
        assert "Tienes un formulario" in send(c, 3, "/estado").json()["text"]
        assert send(c, 2, "declino").status_code == 409
        assert "cancelado" in send(c, 4, "/cancel").json()["text"]


def test_complete_synthetic_flow(client):
    values = [
        "/negocio",
        "acepto",
        "66001",
        "rural",
        "venta",
        "2",
        "parcial",
        "none",
        "1000",
        "500",
        "inventario",
        "actividad",
        "100",
        "500",
        "100",
        "300",
        "ninguno",
        "confirmar",
    ]
    for i, v in enumerate(values):
        r = send(client, i, v)
        assert r.status_code == 200
    assert "no tramita asistencia" in r.json()["text"]
    assert "Sin recomendación, aprobación ni desembolso" in r.json()["text"]
    assert "prueba está confirmada" in send(client, 20, "/estado").json()["text"]
    assert "No tienes borradores" in send(client, 21, "/estado", actor=456).json()["text"]


def test_attachments_and_admin(client):
    with patch("services.telegram_bot.bot.requests.post", side_effect=AssertionError("Do not download")):
        assert "No descargamos" in send(client, 1, "", document={"file_id": "never-read"}).json()["text"]
    assert "no autorizada" in send(client, 2, "/admin").json()["text"]
    assert "no disponible" in send(client, 3, "/pendientes").json()["text"]
    assert assess({})["eligibility_score"] is None


def test_backend_failure_and_retry_use_same_key():
    adapter = OperationalAdapter("https://example.invalid", "test-operator")
    response = Mock()
    response.raise_for_status.side_effect = RuntimeError("Unavailable")
    with patch("services.telegram_bot.bot.requests.post", return_value=response) as post:
        for _ in range(2):
            with pytest.raises(RuntimeError):
                adapter.submit_synthetic_claim({"subject": "SIM-PEREIRA"}, "submission-1")
        assert post.call_args_list[0].kwargs["headers"] == post.call_args_list[1].kwargs["headers"]
    with pytest.raises(ValueError):
        adapter.submit_synthetic_claim({"subject": "personal-id"}, "x")


def test_decline_and_arbitrary_text_not_saved(client, tmp_path):
    send(client, 1, "/hogar")
    assert "cancelado" in send(client, 2, "declino").json()["text"]
    assert "No tienes borradores" in send(client, 3, "/estado").json()["text"]
    send(client, 4, "sensitive arbitrary text")
    assert b"sensitive arbitrary text" not in (tmp_path / "state.sqlite").read_bytes()


def test_authorized_aggregates_revocation_and_no_arbitrary_fields(tmp_path, monkeypatch):
    monkeypatch.setenv("TELEGRAM_DEMO_ADMIN_IDS", "123")
    reader = Mock()
    reader.query.return_value = [
        {
            "source": "DANE_CENU",
            "period": "2024",
            "value": 22778,
            "metric": "economic_units.total",
            "unit": "economic_units",
        }
    ]
    with TestClient(create_app(str(tmp_path / "state.sqlite"), SECRET, True, reader)) as c:
        assert "no autorizada" in send(c, 1, "/negocios Pereira", actor=456).json()["text"]
        reader.query.assert_not_called()
        assert "22.778" in send(c, 2, "/negocios Pereira").json()["text"]
        reader.query.assert_called_once_with("DANE_CENU", "66001")
        send(c, 3, "/logout")
        assert "no autorizada" in send(c, 4, "/negocios Pereira").json()["text"]
        assert reader.query.call_count == 1


def test_group_rejected_and_database_failure_not_acknowledged(client):
    r = client.post(
        "/telegram/webhook",
        headers=HEADERS,
        json={
            "update_id": 100,
            "message": {"chat": {"type": "group", "id": 2}, "from": {"id": 123}, "text": "/start"},
        },
    )
    assert r.status_code == 422
    import sqlite3

    with patch(
        "services.telegram_bot.bot.sqlite3.connect", side_effect=sqlite3.OperationalError("unavailable")
    ):
        with pytest.raises(sqlite3.OperationalError):
            send(client, 2, "/start")
    assert send(client, 2, "/start").status_code == 200


def test_reader_filters_public_fields():
    from services.telegram_bot.bot import TerritorialReader

    token = Mock(text="synthetic-token")
    response = Mock()
    response.json.return_value = {
        "records": [
            dict(
                source="DANE_CENU",
                period="2024",
                metric="economic_units.total",
                value=22778,
                unit="economic_units",
                source_as_of="2026-12-12",
                source_url="https://example.invalid",
                private="must not pass",
            )
        ]
    }
    with patch("services.telegram_bot.bot.requests.get", side_effect=[token, response]) as get:
        r = TerritorialReader("https://example.invalid").query("DANE_CENU")
        assert "private" not in r[0]
        assert get.call_args.kwargs["headers"] == {"Authorization": "Bearer synthetic-token"}


def test_adapter_against_existing_operational_contract(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path}/operational.sqlite")
    monkeypatch.setenv("MATCH_SECRET", "s" * 32)
    from app.fixtures import samples
    from app.main import create_app as operational_app

    adapter = OperationalAdapter("https://operational.invalid", "test-operator")
    with TestClient(operational_app(operator_key="test-operator")) as operational:
        claim = samples()["66001"]

        def dispatch(url, **kwargs):
            assert url == "https://operational.invalid/api/v1/cases"
            return operational.post("/api/v1/cases", json=kwargs["json"], headers=kwargs["headers"])

        with patch("services.telegram_bot.bot.requests.post", side_effect=dispatch):
            a = adapter.submit_synthetic_claim(claim, "telegram-synthetic-1")
            b = adapter.submit_synthetic_claim(claim, "telegram-synthetic-1")
        assert a == b and a["ref"].startswith("TC-")


def test_rate_limit_and_json_content_type(client):
    assert client.post("/telegram/webhook", headers=HEADERS, content="x").status_code == 415
    for i in range(20):
        assert send(client, i, "/ayuda").status_code == 200
    result = send(client, 30, "/ayuda")
    assert result.status_code == 429 and result.headers["retry-after"] == "60"
