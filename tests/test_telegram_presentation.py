from unittest.mock import Mock, patch
from xml.etree import ElementTree

import pytest
import requests
from fastapi.testclient import TestClient

from services.telegram_bot import consultas
from services.telegram_bot import formatters as ui
from services.telegram_bot.bot import TerritorialReader, create_app, query_message

HEADER = {"X-Telegram-Bot-Api-Secret-Token": "demo"}
BLOCK = "6600110000000011510341"


def record(**changes):
    base = dict(
        territory_code="66001",
        territory_level="municipality",
        snapshot_id="one",
        source="RUD_CONSOLIDATED",
        period="2026-12-12",
        source_as_of="2026-12-13T08:15:00",
        metric="registered_people",
        unit="people",
        value=110931,
    )
    return {**base, **changes}


@pytest.fixture
def pilot(monkeypatch, tmp_path):
    monkeypatch.setenv("TELEGRAM_DEMO_ADMIN_IDS", "123")
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    reader = Mock()
    reader.query.return_value = [record()]
    with (
        patch("services.telegram_bot.bot.requests.post", side_effect=AssertionError("Unexpected POST")),
        patch("services.telegram_bot.bot.requests.get", side_effect=AssertionError("Unexpected GET")),
        TestClient(create_app(str(tmp_path / "pilot.sqlite"), "demo", True, reader)) as client,
    ):
        yield client, reader


def update(client, uid, text, *, callback=False, actor=123, chat=None):
    msg = {"chat": {"type": "private", "id": chat or actor}, "from": {"id": actor}, "text": text}
    data = {"message": msg}
    if callback:
        data = {
            "callback_query": {
                "id": str(uid),
                "from": {"id": actor},
                "message": {**msg, "from": {"id": 999, "is_bot": True}, "text": "previous message"},
                "data": text,
            }
        }
    return client.post("/telegram/webhook", headers=HEADER, json={"update_id": uid, **data})


def press(client, uid, response, label):
    keyboard = response.json()["reply_markup"]["inline_keyboard"]
    buttons = [b for row in keyboard for b in row]
    assert all(0 < len(b["callback_data"].encode()) <= 64 for b in buttons)
    data = next(b["callback_data"] for b in buttons if b["text"] == label)
    return update(client, uid, data, callback=True)


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (110931, "110.931"),
        ("22778.5", "22.778,5"),
        (0, "0"),
        (31.25, "31,25"),
        (None, "Sin dato"),
        (True, "Sin dato"),
        ("NaN", "Sin dato"),
        ("invalid", "Sin dato"),
    ],
)
def test_colombian_numbers(value, expected):
    assert ui.number(value) == expected


def test_safe_html_and_provenance():
    group = [
        record(
            period='<script a="b">&',
            unit="<b>personas</b>",
            source_url='https://example.invalid/?a=1&b="x"',
        ),
        record(
            value=None,
            source_as_of=None,
            metric="registered_families",
            unit="families",
            source_url="javascript:bad",
        ),
    ]
    text = ui.format_metrics("66001", "impacto", group)
    ElementTree.fromstring("<root>" + text + "</root>")
    assert "Pereira" in text and "&lt;script" in text and "&amp;b=&quot;x&quot;" in text
    assert "javascript:" not in text and "<b>personas</b>" not in text
    assert "110.931" in text and "Actualización · 13/12/2026" in text
    assert "Familias registradas · <b>Sin dato</b>" in text
    assert "Actualización · Sin dato" in text and "registered_" not in text


def test_groups_separate_source_release_period_and_scale():
    rows = [
        record(),
        record(metric="registered_families", unit="families", value=32),
        record(source="RUD_ARCHIVE"),
        record(snapshot_id="two"),
        record(period="2026-12-11"),
        record(territory_level="census_block", zone_id=BLOCK),
    ]
    assert [len(g) for g in consultas.group_metrics(rows)] == [2, 1, 1, 1, 1]
    html = ui.format_metrics("66001", "impacto", rows)
    assert html.count("110.931") == 5 and html.count("Fuente ·") == 5
    assert "Manzana censal" in html and "archivo histórico" in html
    assert "554.655" not in html and "Versión <code>two" in html


def test_limits_complete_html_groups():
    text = ui.format_metrics("66001", "historico", [record(snapshot_id=str(i)) for i in range(150)])
    assert "Hay más resultados" in text and len(text.encode("utf-16-le")) <= 8192
    ElementTree.fromstring("<root>" + text + "</root>")


def test_menu_round_trip_and_authorization(pilot, monkeypatch):
    c, reader = pilot
    menu = update(c, 1, "/estadisticas")
    city = press(c, 2, menu, "Cali")
    assert "Cali" in city.json()["text"]
    reader.query.return_value = [record(territory_code="76001")]
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "fake")
    with patch("services.telegram_bot.bot.requests.post") as post:
        response = press(c, 3, city, "Impacto")
        assert post.call_args.kwargs["json"] == {"callback_query_id": "3"}
        assert post.call_args.args[0].endswith("/answerCallbackQuery")
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN")
    assert response.json()["parse_mode"] == "HTML"
    assert "110.931" in response.json()["text"] and "Cali" in response.json()["text"]
    reader.query.assert_called_once_with("RUD_CONSOLIDATED", "76001")
    assert "no autorizada" in update(c, 4, "q:76001:impacto", actor=456, callback=True).json()["text"]
    assert update(c, 5, "q:76001:impacto", actor=456, chat=123, callback=True).status_code == 422
    assert update(c, 6, "bad" * 22, callback=True).status_code == 422
    update(c, 7, "/logout")
    assert "no autorizada" in press(c, 8, city, "Impacto").json()["text"]
    assert "no autorizada" in press(c, 3, city, "Impacto").json()["text"]
    assert reader.query.call_count == 1


def test_synthetic_household_buttons_stale_confirm_replay_and_cancel(pilot):
    c, reader = pilot
    first = update(c, 1, "/hogar")
    second = press(c, 2, first, "Acepto")
    stale = press(c, 3, first, "No acepto")
    assert "paso actual" in stale.json()["text"]
    r = press(c, 4, second, "Manizales")
    assert "Paso 3" in r.json()["text"]
    for uid, label in enumerate(
        [
            "Rural",
            "Una persona",
            "Traslado",
            "Comercio",
            "$500.000",
            "$100.000",
            "Vivienda",
            "Alimentos",
            "$100.000",
            "$500.000",
            "$0",
            "$100.000",
            "Sin medio de pago",
        ],
        5,
    ):
        r = press(c, uid, r, label)
    assert "Revisa" in r.json()["text"] and "Manizales" in r.json()["text"]
    assert "Trabajadores" not in r.json()["text"]
    back = press(c, 19, r, "Atrás")
    assert "Medio" in back.json()["text"] or "forma de entrega" in back.json()["text"]
    next_page = press(c, 20, back, "En especie")
    assert "paso actual" in press(c, 21, r, "Confirmar prueba").json()["text"]
    confirmed = press(c, 22, next_page, "Confirmar prueba")
    assert confirmed.json() == press(c, 22, next_page, "Confirmar prueba").json()
    assert (
        "Prueba confirmada" in confirmed.json()["text"]
        and "eligibility_score" not in confirmed.json()["text"]
    )
    assert "$600.000" in confirmed.json()["text"]
    assert not reader.mock_calls


def test_shortcuts_and_unavailable_indicators(pilot):
    c, reader = pilot
    assert "no disponible" in update(c, 1, "/pobreza Otro").json()["text"]
    assert "22 dígitos" in update(c, 2, "/conectividad Pereira").json()["text"]
    assert "solo está disponible" in update(c, 3, "/daños Cali").json()["text"]
    assert not reader.mock_calls
    reader.query.return_value = []
    assert "No hay datos" in update(c, 4, "/negocios Manizales").json()["text"]
    reader.query.side_effect = requests.Timeout()
    assert "temporalmente" in update(c, 5, "/impacto Pereira").json()["text"]
    reader.query.side_effect = requests.HTTPError(response=Mock(status_code=409))
    assert "varias versiones" in update(c, 6, "/impacto Pereira").json()["text"]


def test_pagination_bound_to_release_and_municipal_scope():
    reader = TerritorialReader("https://example.invalid")
    pages = [
        dict(
            records=[record(), record(territory_level="department"), record(territory_code="76001")],
            snapshot_id="one",
            next_offset=3,
        ),
        dict(
            records=[record(metric="registered_families", value=0, unit="families")],
            snapshot_id="one",
            next_offset=None,
        ),
    ]
    with patch.object(reader, "_get", side_effect=pages) as get:
        rows = reader.query("RUD_CONSOLIDATED")
        assert len(rows) == 2 and rows[1]["value"] == 0
        assert get.call_args.kwargs["snapshot_id"] == "one" and get.call_args.kwargs["offset"] == 3
    pages[1]["snapshot_id"] = "two"
    with patch.object(reader, "_get", side_effect=pages), pytest.raises(ValueError):
        reader.query("RUD_CONSOLIDATED")


def test_connectivity_null_and_real_denominator():
    reader = TerritorialReader("https://example.invalid")
    metric = {
        "metric": "dwelling_internet_exclusion",
        "unit": "percent",
        "denominator": 0,
        "value": 31.3,
    }
    with patch.object(
        reader, "_get", return_value=dict(zone_id=BLOCK, reference_period="2018", metrics=[metric])
    ) as get:
        report = query_message(reader, "66001", "conectividad", BLOCK)
        assert "Sin dato" in report and "31,3" not in report
        metric["denominator"] = 1000
        report = query_message(reader, "66001", "conectividad", BLOCK)
        assert "31,3" in report and "1.000" in report and "2018" in report
        get.assert_called_with(f"zones/{BLOCK}/metrics", municipality="66001")


def test_disaster_product_scope_and_incomplete_collection():
    reader = TerritorialReader("https://example.invalid")
    layer = dict(
        product_id="P", snapshot_id="s", layer_role="damage", observed_at="2026-08-10", records="2"
    )
    catalog = dict(municipality_code="66001", layers=[layer])
    data = dict(
        snapshot_id="s",
        next_offset=None,
        features=[
            {"properties": dict(layer, feature_id=str(i), damage_category="Destroyed")} for i in range(2)
        ],
    )
    with patch.object(reader, "_get", side_effect=[catalog, data]) as get:
        report = query_message(reader, "66001", "danos")
        assert "Destruidas · <b>2</b>" in report
        get.assert_called_with(
            "map/damage", municipality="66001", role="damage", snapshot_id="s", limit=1000
        )
    data["next_offset"] = 2
    with patch.object(reader, "_get", side_effect=[catalog, data]):
        report = query_message(reader, "66001", "danos")
        assert "Desglose por categoría no disponible" in report and "Destruidas" not in report


def test_sources_and_missing_catalog(pilot):
    client, reader = pilot
    reader.sources.return_value = [
        dict(source="DANE_CENU", first_period="2024", last_period="2024", snapshot_id="<A>")
    ]
    reader.layers.return_value = [
        dict(layer_role="damage", product_id="<A&B>", snapshot_id="s", observed_at="2026-08-10")
    ]
    report = update(client, 1, "/fuentes Pereira").json()["text"]
    assert "CENU" in report and "2024" in report and "Copernicus" in report
    assert "&lt;A&amp;B&gt;" in report and "&lt;A&gt;" in report
    reader.layers.side_effect = requests.Timeout()
    report = update(client, 2, "/fuentes Pereira").json()["text"]
    assert "CENU" in report and "Catálogo de Copernicus no disponible" in report


def test_classification_rejects_duplicate_and_mixed_release():
    one = dict(product_id="p", snapshot_id="one", feature_id="01", damage_category="Damaged")
    for other in (one, dict(one, snapshot_id="two"), dict(one, product_id="q")):
        with pytest.raises(ValueError):
            consultas.classify_damage([{"properties": one}, {"properties": other}])


def test_queries_do_not_reset_draft_or_allow_unknown_callbacks(pilot):
    client, reader = pilot
    initial = update(client, 1, "/negocio")
    kind = press(client, 2, initial, "Acepto")
    update(client, 3, "q:66001:arbitrary", callback=True)
    assert not reader.mock_calls
    assert "110.931" in update(client, 4, "/impacto Pereira").json()["text"]
    assert "Paso 3 de 16" in press(client, 5, kind, "Pereira").json()["text"]
    assert "no disponible" in update(client, 6, "/impacto Otro").json()["text"]
    assert reader.query.call_count == 1
