import json
import sqlite3
from unittest.mock import Mock, patch

import pytest
import requests
from fastapi.testclient import TestClient

from scripts.deployment import configure_telegram_commands as menus
from services.map_api import map_api
from services.telegram_bot import assessment, bot, consultas, formatters, pilot, portal_contract


@pytest.fixture
def chat(tmp_path, monkeypatch):
    monkeypatch.setenv("TELEGRAM_DEMO_ADMIN_IDS", "101")
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    db = tmp_path / "demo.sqlite"
    reader = Mock()
    reader.query.return_value = []
    with TestClient(bot.create_app(str(db), "test", True, reader)) as c:

        def send(uid, text, actor=101, callback=False):
            message = {"chat": {"id": actor, "type": "private"}, "from": {"id": actor}, "text": text}
            event = {"message": message}
            if callback:
                event = {
                    "callback_query": {
                        "from": {"id": actor},
                        "data": text,
                        "message": message,
                        "id": str(uid),
                    }
                }
            r = c.post(
                "/telegram/webhook",
                json={"update_id": uid, **event},
                headers={"X-Telegram-Bot-Api-Secret-Token": "test"},
            )
            assert r.status_code == 200, r.status_code
            return r.json()

        yield send, reader, db


def buttons(reply):
    return {
        b["text"]: b["callback_data"] for row in reply["reply_markup"]["inline_keyboard"] for b in row
    }


def test_citizen_menu_is_identical_for_all_and_no_admin_shortcut(chat):
    send, reader, _ = chat
    for uid, (cmd, actor) in enumerate(
        [("/start", 101), ("/menu", 101), ("/start", 202), ("/menu", 202)]
    ):
        r = send(uid, cmd, actor)
        assert list(buttons(r)) == [
            "Persona u hogar",
            "Registrar negocio",
            "Reporte urgente",
            "Mi estado",
            "Ayuda",
        ]
        assert "admin" not in str(r)
    assert "No reconozco" in send(5, "/no_existe")["text"]
    assert "ficticios" in send(6, "/ayuda")["text"]
    assert "no disponible" in send(7, "/beneficiarios")["text"]
    assert not reader.mock_calls


def test_panel_navigation_allowlist_change_and_logout(chat, monkeypatch):
    send, reader, _ = chat
    assert "no autorizada" in send(1, "/admin", 202)["text"]
    panel = send(2, "/admin")
    assert "Inteligencia territorial" in panel["text"]
    choice = send(3, buttons(panel)["Pobreza"], callback=True)
    data = buttons(choice)["Pereira"]
    assert "No hay datos" in send(4, data, callback=True)["text"]
    reader.query.assert_called_once_with("DANE_IPM", "66001")
    monkeypatch.setenv("TELEGRAM_DEMO_ADMIN_IDS", "202")
    assert "no autorizada" in send(5, data, callback=True)["text"]
    assert "no autorizada" in send(4, data, callback=True)["text"]
    assert reader.query.call_count == 1
    monkeypatch.setenv("TELEGRAM_DEMO_ADMIN_IDS", "101")
    assert "Sesión cerrada" in send(6, buttons(panel)["Cerrar sesión"], callback=True)["text"]
    assert "no autorizada" in send(7, "/admin")["text"]
    assert "no autorizada" in send(8, "reviews", callback=True)["text"]


def test_urgent_receipt_isolation_retrieval_version_and_revocation(chat):
    send, _, db = chat
    values = [
        "/urgente",
        "acepto",
        "76001",
        "urbana",
        "alimentos",
        "otro",
        "presencial",
        "500",
        "100",
        "300",
        "ninguno",
    ]
    replies = [send(i, t, 202) for i, t in enumerate(values)]
    assert "no moviliza ayuda" in replies[0]["text"]
    assert "simulación" in replies[-1]["text"]
    confirm = buttons(replies[-1])["Confirmar prueba"]
    confirmation = send(1010, confirm, 202, True)
    assert confirmation == send(1010, confirm, 202, True)
    assert "$400.000" in confirmation["text"]
    with sqlite3.connect(db) as conn:
        ((ref, raw, stored),) = conn.execute("SELECT ref,answers,assessment FROM pilot_evaluations")
    data = json.loads(raw)
    result = json.loads(stored)
    assert data["received"] == 100000 and data["version"] == pilot.VERSION and data["consent_at"]
    assert result["assessment_version"] == assessment.VERSION and result["sources"][0]["as_of"]
    assert result["requested"] == 300000 and result["unmet_need"] == 400000
    for key in ("eligibility", "approval", "recommendation", "disbursement", "evidence_completeness"):
        assert result[key] is None
    assert ref in send(11, "/evaluacion", 202)["text"]
    assert ref not in send(12, "/evaluacion", 303)["text"]
    assert ref in send(31, "own:" + ref, 202, True)["text"]
    assert ref not in send(32, "own:" + ref, 303, True)["text"]
    review = "review:" + ref
    assert "no autorizada" in send(13, review, 303, True)["text"]
    assert review in buttons(send(14, "/evaluaciones")).values()
    assert ref in send(15, review, callback=True)["text"]
    send(16, "/logout")
    assert ref not in send(15, review, callback=True)["text"]
    assert ref in send(17, "mine", 202, True)["text"]


def test_invalid_entries_never_stored_and_correction(chat):
    send, _, db = chat
    for i, x in enumerate(["/hogar", "acepto", "66001", "rural", "familia", "3"]):
        send(i, x, 202)
    assert "entre 0 y 2" in send(6, "3", 202)["text"]
    for i, x in enumerate(["2", "presencial", "ninguna"], 7):
        send(i, x, 202)
    for i, x in enumerate(["-30", "1.23", "5000000", "3000000000", "datos de prueba"], 10):
        assert "miles de pesos" in send(i, x, 202)["text"]
    with sqlite3.connect(db) as conn:
        a = json.loads(conn.execute("SELECT answers FROM drafts WHERE actor='202'").fetchone()[0])
        assert "before" not in a and a["members"] == 3 and a["dependents"] == 2
    assert b"datos de prueba" not in db.read_bytes()
    assert "ahora" in send(15, "150", 202)["text"]
    assert "antes" in send(16, "/atras", 202)["text"]


@pytest.mark.parametrize("v", [-1, True, "25", 0.5, float("inf"), 1000000000])
def test_invalid_amounts(v):
    with pytest.raises(ValueError):
        assessment.calculate_declared_needs({"cost": v})
    with pytest.raises(ValueError):
        assessment.calculate_unmet_need(100, v)


def test_gap_not_inferred_from_income_or_poverty():
    assert assessment.calculate_declared_needs({"a": 0, "b": 1}) == 1
    assert assessment.calculate_declared_needs({"a": 10, "b": None}) is None
    assert assessment.calculate_unmet_need(100, 250) == 0
    assert assessment.calculate_unmet_need(None, 100) is None
    assert assessment.calculate_form_completeness({}, []) is None
    assert assessment.calculate_form_completeness({"a": 0, "b": None}, ["a", "b"]) == 0.5
    a = dict(
        kind="hogar", city="66001", essential_cost=50, received=0, requested=100, version=pilot.VERSION
    )
    row = dict(
        territory_code="66001",
        territory_level="municipality",
        source="DANE_IPM",
        metric="ipm",
        domain="total",
        group_key="all",
        unit="percent",
        value=15.1,
        period="2018",
        snapshot_id="a",
    )
    result = assessment.summarize_case_assessment(
        a,
        ["essential_cost", "received"],
        as_of="2026-12-13",
        context_rows=[row, dict(row, territory_code="76001")],
    )
    assert len(result["territorial_context"]["historical_indicators"]) == 1
    assert result["eligibility"] is None and result["unmet_need"] == 50


@pytest.mark.parametrize(
    ("field", "value"),
    [("CC", "00123456"), ("TI", "123456789"), ("phone_co", "3000000000"), ("NIT", "000012345")],
)
def test_portal_digits_only_and_confirmation(field, value):
    assert portal_contract.input_attributes(field)["inputmode"] == "numeric"
    assert portal_contract.validate_confirmation(field, value, value) == value
    assert portal_contract.validate_confirmation(field, None, None) is None
    for wrong in ("", "abc", "+01", "١٣", "1.1", "5 0", "0" * 21, 42):
        with pytest.raises(ValueError):
            portal_contract.validate_confirmation(field, wrong, wrong)
    with pytest.raises(ValueError):
        portal_contract.validate_confirmation(field, value, "42")


def test_ipm_map_contract_and_client_end_to_end():
    rows = []
    for key in consultas.IPM:
        for scope in ("total", "urban", "rural"):
            value = {
                ("ipm", "total"): 15.1,
                ("ipm", "urban"): 13.1,
                ("ipm", "rural"): 24.6,
                ("informal_work", "total"): 75.4,
            }.get((key, scope))
            rows.append(
                dict(
                    source="DANE_IPM",
                    territory_level="municipality",
                    territory_code="66001",
                    period="2018",
                    group_key="all",
                    domain=scope,
                    metric=key,
                    value=value,
                    unit="percent",
                    source_url="https://example.invalid",
                    source_as_of="2026-12-04",
                )
            )
    assert len(rows) == 48
    reader = consultas.TerritorialReader("https://example.invalid")
    for cache in (map_api.metadata_cache, map_api.metric_cache):
        cache.clear()
    try:
        with (
            TestClient(map_api.app) as c,
            patch.object(
                map_api,
                "select",
                side_effect=[
                    [dict(source="DANE_IPM", snapshot_id="a", records=48)],
                    [dict(snapshot_id="a", records=48)],
                    rows,
                    [],
                ],
            ) as q,
        ):

            def get(path, **params):
                r = c.get("/api/v1/" + path, params=params)
                if r.status_code != 200:
                    raise requests.HTTPError(response=r)
                return r.json()

            with patch.object(reader, "_get", side_effect=get):
                assert reader.sources("66001")[0]["source"] == "DANE_IPM"
                assert "DANE_IPM" in q.call_args.args[0]
                data = reader.query("DANE_IPM", "66001")
                assert len(data) == 48 and q.call_args.kwargs["s"] == "DANE_IPM"
                assert data[0] == dict(rows[0], snapshot_id="a")
                report = formatters.poverty("66001", data)
                for term in [
                    "Total municipal · <b>15,1 %",
                    "Urbano · <b>13,1 %",
                    "Rural · <b>24,6 %",
                    "75,4 %",
                    "2018",
                    "DANE",
                ]:
                    assert term in report
                assert "no está disponible" in bot.query_message(reader, "17001", "pobreza")
    finally:
        for cache in (map_api.metadata_cache, map_api.metric_cache):
            cache.clear()


def test_command_scopes_and_safe_errors(monkeypatch, capsys):
    calls = menus.plan({101}, {202})
    default, scoped = [data for method, data in calls if method == "setMyCommands"]
    assert default["scope"] == {"type": "default"}
    assert not {r["command"] for r in default["commands"]} & set(menus.ADMIN)
    assert scoped["scope"] == {"type": "chat", "chat_id": 101}
    assert "admin" in {r["command"] for r in scoped["commands"]}
    assert {"deleteMyCommands", "setChatMenuButton", "setMyDescription"} <= {m for m, _ in calls}
    for bad in ("-1", "foo", "123,0", "1,2.3"):
        with pytest.raises(ValueError):
            menus.private_ids(bad)
    with pytest.raises(ValueError):
        menus.plan({101}, {101})
    monkeypatch.setattr(menus, "secret", lambda name: "sensitive-test-token")
    with (
        patch.object(menus.requests, "post", side_effect=requests.Timeout("sensitive-test-token")),
        pytest.raises(SystemExit) as exc,
    ):
        menus.apply(calls)
    assert "sensitive-test-token" not in str(exc.value) + str(capsys.readouterr())


def test_preview_never_reads_secret_or_writes(monkeypatch):
    monkeypatch.setattr(menus, "gcloud", lambda *args: "101,202")
    monkeypatch.setattr("sys.argv", ["configure_telegram_commands.py"])
    with patch.object(menus, "secret") as read, patch.object(menus.requests, "post") as post:
        menus.main()
        read.assert_not_called()
        post.assert_not_called()


def test_commands_registered_only_for_actual_actions(chat):
    send, reader, _ = chat
    for uid, name in enumerate(menus.PUBLIC):
        response = send(uid, "/" + name, 202)
        assert "No reconozco" not in response["text"]
    for uid, name in enumerate(menus.ADMIN, 50):
        response = send(uid, "/" + name, 101)
        assert "No reconozco" not in response["text"] and "no autorizada" not in response["text"]
    assert not reader.mock_calls


def test_registration_uses_bot_secret_and_fixed_scopes(monkeypatch, capsys):
    response = Mock(status_code=200)
    response.json.return_value = {"ok": True, "result": True}
    with (
        patch.object(menus, "secret", return_value="synthetic-token") as fetch,
        patch.object(menus.requests, "post", return_value=response) as post,
    ):
        menus.apply(menus.plan({101}, set()))
    fetch.assert_called_once_with("transparentes-telegram-token")
    assert [call.args[0].split("/")[-1] for call in post.call_args_list] == [
        "setMyCommands",
        "setMyCommands",
        "setMyDescription",
        "setChatMenuButton",
    ]
    assert "synthetic-token" not in str(capsys.readouterr())


def test_no_scope_mixing_in_ipm():
    a = dict(
        territory_code="66001",
        territory_level="municipality",
        source="DANE_IPM",
        metric="ipm",
        period="2018",
        domain="total",
        group_key="all",
        unit="percent",
        snapshot_id="one",
        value=15.1,
    )
    rows = [
        a,
        dict(a, group_key="another", value=6.0),
        dict(a, snapshot_id="two", value=17.1),
        dict(a, territory_level="metropolitan_area", value=99),
        dict(a, territory_code="76001", value=82),
    ]
    message = formatters.poverty("66001", rows)
    assert "15,1 %" in message and "17,1 %" in message and "6 %" in message
    assert (
        message.count("Total municipal · <b>") == 3 and "99 %" not in message and "82 %" not in message
    )
    assert "No hay datos" in formatters.poverty("17001", rows)
