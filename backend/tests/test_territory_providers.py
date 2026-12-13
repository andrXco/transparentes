import ast
import json
import socket
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import unquote

import pytest
from pydantic import SecretStr, ValidationError

from app.adapters.outbound.providers import build_providers, croma, socrata
from app.adapters.outbound.providers.croma import CromaTerritoryProvider
from app.adapters.outbound.providers.http import HttpRequest, HttpResponse
from app.adapters.outbound.providers.snapshot import SnapshotProvider
from app.adapters.outbound.providers.socrata import SocrataOpenDataProvider
from app.application.ports import ProviderError
from app.application.territory import territory_context
from app.config import Settings

APP = Path(__file__).resolve().parents[1] / "app"
SNAPSHOT = APP.parent / "snapshots" / "territorios" / "indicadores.csv"
CROMA_KEY = "croma_test_" + "k" * 24
SOCRATA_TOKEN = "socrata-" + "t" * 16

LABOUR_MARKET = {
    "as_of": "2026-12-07T12:41:37.312Z", "total": 1, "page": 1, "per_page": 100, "total_pages": 1,
    "results": [{
        "territory_code": "66001", "territory_name": "Pereira A.M.", "territory_level": "metropolitan_area",
        "domain": "total", "indicator_code": "unemployment_rate", "indicator": "Tasa de Desocupación (TD)",
        "unit": "percent", "period_type": "rolling_quarter", "period": "2026-10", "value": 9.627673375565163,
        "release": "2026-10",
        "source_document_url": "https://www.dane.gov.co/files/operaciones/GEIH/anex-GEIH-oct2026.xlsx",
    }],
}
MUNICIPAL_IPM = {
    "as_of": "2026-12-04T12:16:18.240Z", "total": 1, "page": 1, "per_page": 100, "total_pages": 1,
    "results": [{
        "territory_code": "66001", "territory_name": "PEREIRA", "year": 2018, "ipm": 15.1,
        "deprivations": [{"indicator_code": "informal_work", "total": 75.4, "urban": 74.7, "rural": 79.1}],
        "source_document_url": "https://www.dane.gov.co/files/investigaciones/condiciones_vida/pobreza/"
                               "2018/informacion-censal/anexo-censal-pobreza-municipal-2018.xlsx",
    }],
}
RUES_UPDATED_AT = int(datetime(2026, 12, 11, 19, 35, 51, tzinfo=UTC).timestamp())


class FakeTransport:
    def __init__(self, answers: dict[str, tuple[int, object]]):
        self.answers = answers
        self.requests: list[HttpRequest] = []

    def __call__(self, request: HttpRequest) -> HttpResponse:
        self.requests.append(request)
        for marker, (status, body) in self.answers.items():
            if marker in request.url:
                return HttpResponse(status, json.dumps(body).encode())
        raise AssertionError(f"unexpected request {request.url}")


@pytest.fixture
def offline(monkeypatch):
    def refuse(*_args, **_kwargs):
        raise AssertionError("snapshot adapters must not open network connections")

    monkeypatch.setattr(socket, "create_connection", refuse)
    monkeypatch.setattr(socket.socket, "connect", refuse)


def snapshot_rows(provider: str, city: str = "66001"):
    return SnapshotProvider(SNAPSHOT, provider).indicators(city)


def at(text: str) -> datetime:
    return datetime.fromisoformat(text)


def test_application_layer_does_not_import_clients_or_files():
    forbidden = {"urllib", "http", "httpx", "socket", "requests", "csv", "pathlib", "app.adapters"}
    for module in (APP / "application").glob("*.py"):
        tree = ast.parse(module.read_text(encoding="utf-8"))
        imported = {alias.name for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names}
        imported |= {node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) and node.module}
        assert not {name for name in imported if name.split(".")[0] in forbidden or name.startswith("app.adapters")}


def test_snapshot_providers_are_the_default_and_work_offline(offline):
    territory, open_data = build_providers(Settings(_env_file=None))
    for city in ("66001", "76001", "17001"):
        context = territory_context(city, territory, open_data)
        assert {record.indicator_code for record in context} == {
            "unemployment_rate", "ipm", "informal_work", "active_natural_person_registrations",
        }
        assert not any(record.simulated for record in context)
        assert {record.provider for record in context} == {croma.PROVIDER, socrata.PROVIDER}
    assert territory_context("05001", territory, open_data) == []


def test_snapshot_that_breaks_the_contract_is_rejected(tmp_path):
    broken = tmp_path / "indicadores.csv"
    broken.write_text(SNAPSHOT.read_text(encoding="utf-8").replace("2026-12-07T12:41:37Z", "yesterday"),
                      encoding="utf-8")
    with pytest.raises(ProviderError, match="breaks the indicator contract"):
        SnapshotProvider(broken, croma.PROVIDER).indicators("66001")
    with pytest.raises(ProviderError, match="not readable"):
        SnapshotProvider(tmp_path / "missing.csv", croma.PROVIDER).indicators("66001")


def test_croma_adapter_reproduces_the_pereira_snapshot():
    transport = FakeTransport({
        "labour-market": (200, LABOUR_MARKET),
        "municipal-ipm": (200, MUNICIPAL_IPM),
    })
    provider = CromaTerritoryProvider(SecretStr(CROMA_KEY), transport, clock=lambda: at("2026-12-13T04:37:40Z"))

    assert provider.indicators("66001") == snapshot_rows(croma.PROVIDER)
    assert [request.url for request in transport.requests] == [
        "https://api.croma.run/co/dane/labour-market/v1", "https://api.croma.run/co/dane/municipal-ipm/v1",
    ]
    assert all(request.headers["Authorization"] == f"Bearer {CROMA_KEY}" for request in transport.requests)
    assert CROMA_KEY not in repr(transport.requests)


def test_socrata_adapter_reproduces_the_pereira_snapshot():
    transport = FakeTransport({
        "/api/views/c82u-588k.json": (200, {"id": "c82u-588k", "rowsUpdatedAt": RUES_UPDATED_AT}),
        "/resource/c82u-588k.json": (200, [{"count": "29118"}]),
    })
    provider = SocrataOpenDataProvider(transport, clock=lambda: at("2026-12-13T04:38:17Z"))

    assert provider.indicators("66001") == snapshot_rows(socrata.PROVIDER)
    assert unquote(transport.requests[1].url).endswith(
        "?$select=count(*)&$where=codigo_camara='27' AND estado_matricula='ACTIVA' "
        "AND organizacion_juridica='PERSONA NATURAL'"
    )
    assert all("X-App-Token" not in request.headers for request in transport.requests)
    assert provider.indicators("05001") == []


def test_socrata_app_token_is_sent_only_as_a_header():
    transport = FakeTransport({
        "/api/views/": (200, {"rowsUpdatedAt": RUES_UPDATED_AT}),
        "/resource/": (200, [{"count": "1"}]),
    })
    SocrataOpenDataProvider(transport, app_token=SecretStr(SOCRATA_TOKEN)).indicators("17001")
    assert all(request.headers["X-App-Token"] == SOCRATA_TOKEN for request in transport.requests)
    assert all(SOCRATA_TOKEN not in request.url for request in transport.requests)


@pytest.mark.parametrize(("answers", "message"), [
    ({"labour-market": (402, {"error": {"type": "billing_error"}})}, "HTTP 402"),
    ({"labour-market": (429, {})}, "HTTP 429"),
    ({"labour-market": (200, {"as_of": "2026-12-07T12:41:37Z", "results": [{"value": "n/a"}]})},
     "outside the expected contract"),
])
def test_croma_errors_are_reported_without_the_key(answers, message):
    provider = CromaTerritoryProvider(SecretStr(CROMA_KEY), FakeTransport(answers))
    with pytest.raises(ProviderError, match=message) as error:
        provider.indicators("66001")
    assert CROMA_KEY not in str(error.value)


def test_use_case_rejects_simulated_or_foreign_indicators():
    official = snapshot_rows(croma.PROVIDER)

    class Fixed:
        def __init__(self, records):
            self.records = records

        def indicators(self, _city):
            return self.records

    simulated = [official[0].model_copy(update={"simulated": True})]
    foreign = [official[0].model_copy(update={"city_divipola": "76001"})]
    with pytest.raises(ProviderError, match="non-simulated"):
        territory_context("66001", Fixed(simulated), Fixed([]))
    with pytest.raises(ProviderError, match="another city"):
        territory_context("66001", Fixed(foreign), Fixed([]))


def test_http_source_requires_the_croma_key_and_hides_secrets():
    with pytest.raises(ValidationError, match="TRANSPARENTES_CROMA_API_KEY") as error:
        Settings(_env_file=None, territory_source="http")
    assert CROMA_KEY not in str(error.value)

    settings = Settings(
        _env_file=None, territory_source="http",
        croma_api_key=CROMA_KEY, socrata_app_token=SOCRATA_TOKEN,
    )
    assert CROMA_KEY not in repr(settings) and SOCRATA_TOKEN not in repr(settings)
    territory, open_data = build_providers(settings, transport=FakeTransport({}))
    assert isinstance(territory, CromaTerritoryProvider)
    assert isinstance(open_data, SocrataOpenDataProvider)


RECORDED_GEIH = json.loads((Path(__file__).parent / "recorded" / "croma-labour-market-66001.json").read_text(encoding="utf-8"))


class PagedTransport:
    """Answer GEIH by the requested page number; IPM always fits in one page."""

    def __init__(self, pages: list[dict]):
        self.pages = pages
        self.bodies: list[dict] = []

    def __call__(self, request: HttpRequest) -> HttpResponse:
        body = json.loads(request.body)
        if "municipal-ipm" in request.url:
            return HttpResponse(200, json.dumps(MUNICIPAL_IPM).encode())
        self.bodies.append(body)
        page = self.pages[min(body["page"], len(self.pages)) - 1]
        return HttpResponse(200, json.dumps(page).encode())


def geih_pages(*results_per_page: list[dict], total: int | None = None, **changes) -> list[dict]:
    rows = sum(len(results) for results in results_per_page)
    header = {key: value for key, value in RECORDED_GEIH.items() if key not in {"_recorded", "results"}}
    return [
        header | {"total": rows if total is None else total, "page": number, "per_page": 1,
                  "total_pages": len(results_per_page), "count": len(results), "results": results} | changes
        for number, results in enumerate(results_per_page, start=1)
    ]


def test_recorded_geih_answer_is_paginated_newest_first():
    assert RECORDED_GEIH["total"] == 236 and RECORDED_GEIH["total_pages"] > 1
    periods = [row["period"] for row in RECORDED_GEIH["results"]]
    assert periods == sorted(periods, reverse=True)


def test_croma_adapter_reads_every_geih_page_before_choosing_the_period():
    newest, older = RECORDED_GEIH["results"]
    transport = PagedTransport(geih_pages([older], [newest]))  # newest only on the last page
    provider = CromaTerritoryProvider(SecretStr(CROMA_KEY), transport, clock=lambda: at("2026-12-13T04:37:40Z"))

    assert provider.indicators("66001") == snapshot_rows(croma.PROVIDER)
    assert [(body["page"], body["per_page"]) for body in transport.bodies] == [(1, croma.PER_PAGE), (2, croma.PER_PAGE)]
    assert all(
        {key: value for key, value in body.items() if key not in {"page", "per_page"}} == {
            "territory_code": "66001", "territory_level": "metropolitan_area",
            "indicator_code": "unemployment_rate", "period_type": "rolling_quarter",
        }
        for body in transport.bodies
    )


@pytest.mark.parametrize(("pages", "message"), [
    (geih_pages(*[[RECORDED_GEIH["results"][0]]] * (croma.MAX_PAGES + 1)), f"more than {croma.MAX_PAGES} pages"),
    (geih_pages(RECORDED_GEIH["results"], total=236), "returned 2 of 236 rows"),
    ([*geih_pages([RECORDED_GEIH["results"][1]], [RECORDED_GEIH["results"][0]])[:1],
      geih_pages([RECORDED_GEIH["results"][1]], [RECORDED_GEIH["results"][0]], as_of="2026-12-14T00:00:00Z")[1]],
     "changed its cutoff"),
])
def test_croma_paging_fails_instead_of_truncating(pages, message):
    transport = PagedTransport(pages)
    with pytest.raises(ProviderError, match=message):
        CromaTerritoryProvider(SecretStr(CROMA_KEY), transport).indicators("66001")
    assert len(transport.bodies) <= croma.MAX_PAGES
