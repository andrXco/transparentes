"""Pereira, verified in #31. Live checks require TRANSPARENTES_LIVE_PROVIDERS=1."""

import os
import re
from datetime import datetime

import pytest
from pydantic import SecretStr

from app.adapters.outbound.providers.croma import CromaTerritoryProvider
from app.adapters.outbound.providers.http import urllib_transport
from app.adapters.outbound.providers.snapshot import SnapshotProvider
from app.adapters.outbound.providers.socrata import SocrataOpenDataProvider
from app.application.ports import IndicatorRecord, ProviderError
from app.application.territory import territory_context
from tests.test_territory_providers import (
    LABOUR_MARKET, RECORDED_GEIH, RUES_UPDATED_AT, SNAPSHOT, FakeTransport,
    PagedTransport, geih_pages,
)

DANE = "DANE vía Croma"
RUES = "Confecámaras vía datos.gov.co"
REGISTRATIONS = "active_natural_person_registrations"
# Current statistical scopes, independent of the pending public API decision D11.
EXPECTED = {
    "unemployment_rate": (DANE, "66001", "metropolitan_area", "rolling_quarter", "percent"),
    "ipm": (DANE, "66001", "municipality", "census_year", "percent"),
    "informal_work": (DANE, "66001", "municipality", "census_year", "percent"),
    REGISTRATIONS: (RUES, "camara-27", "chamber_jurisdiction", "register_extract", "registrations"),
}
OBSERVATIONS = {
    "unemployment_rate": ("2026-10", 9.6277, "2026-12-07T12:41:37Z"),
    "ipm": ("2018", 15.1, "2026-12-04T12:16:18Z"),
    "informal_work": ("2018", 75.4, "2026-12-04T12:16:18Z"),
    REGISTRATIONS: ("2026-12", 29118.0, "2026-12-11T19:35:51Z"),
}


def check_records(records, codes):
    assert sorted(r.indicator_code for r in records) == sorted(codes)
    for r in records:
        assert isinstance(r, IndicatorRecord)
        assert r.city_divipola == "66001" and r.simulated is False
        assert (r.provider, r.geography_code, r.geography_level, r.period_type, r.unit) == EXPECTED[
            r.indicator_code
        ]
        assert type(r.value) is float
        assert all(isinstance(v, str) and v.strip() for v in (
            r.indicator, r.geography_name, r.dataset, r.dataset_url, r.query, r.period,
        ))
        for stamp in (r.source_as_of, r.fetched_at):
            assert isinstance(stamp, datetime) and stamp.utcoffset() is not None
        if r.provider == RUES:
            assert r.dataset_url == "https://www.datos.gov.co/resource/c82u-588k.json"
            assert "codigo_camara='27'" in r.query
            assert r.period == r.source_as_of.strftime("%Y-%m")
            assert r.value.is_integer() and r.value >= 0
        else:
            assert r.dataset_url.startswith("https://www.dane.gov.co/")
            assert "territory_code=66001" in r.query
            assert 0 <= r.value <= 100
            if r.period_type == "rolling_quarter":
                assert re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", r.period)
            else:
                assert r.period == "2018"


def test_pereira_offline(monkeypatch):
    def refuse(*args, **kwargs):
        pytest.fail("Unexpected network connection in offline provider contract")

    monkeypatch.setattr("socket.socket.connect", refuse)
    newest, older = RECORDED_GEIH["results"]
    geih = PagedTransport(geih_pages([newest], [older]))
    transport = FakeTransport({
        "/api/views/": (200, {"rowsUpdatedAt": RUES_UPDATED_AT}),
        "/resource/": (200, [{"count": "29118"}]),
    })
    replay = territory_context(
        "66001", CromaTerritoryProvider(SecretStr(""), geih), SocrataOpenDataProvider(transport)
    )
    assert [body["page"] for body in geih.bodies] == [1, 2]
    snapshot = territory_context(
        "66001", SnapshotProvider(SNAPSHOT, DANE), SnapshotProvider(SNAPSHOT, RUES)
    )
    for records in (snapshot, replay):
        check_records(records, EXPECTED)
        for r in records:
            period, value, cutoff = OBSERVATIONS[r.indicator_code]
            assert (r.period, r.value, r.source_as_of) == (period, value, datetime.fromisoformat(cutoff))
    assert [r.model_dump(exclude={"fetched_at"}) for r in replay] == [
        r.model_dump(exclude={"fetched_at"}) for r in snapshot
    ]


@pytest.mark.parametrize(("change", "message"), [
    ({"as_of": "2026-12-08T00:00:00Z"}, "changed its cutoff"),
    ({"total": 3}, "returned 2 of 3 rows"),
    ({"page": 1}, "returned page 1 instead of 2"),
])
def test_geih_rejects_inconsistent_second_page(change, message):
    newest, older = RECORDED_GEIH["results"]
    pages = geih_pages([newest], [older])
    pages[1].update(change)
    adapter = CromaTerritoryProvider(SecretStr(""), PagedTransport(pages))
    with pytest.raises(ProviderError, match=message):
        adapter.indicators("66001")


@pytest.mark.parametrize("provider", ["Croma", "Socrata"])
def test_renamed_field_breaks_contract(provider):
    if provider == "Croma":
        row = LABOUR_MARKET["results"][0].copy()
        row["rate"] = row.pop("value")
        transport = FakeTransport({"/labour-market/": (200, LABOUR_MARKET | {"results": [row]})})
        adapter = CromaTerritoryProvider(SecretStr(""), transport)
        field = "value"
    else:
        transport = FakeTransport({
            "/api/views/": (200, {"rowsUpdatedAt": RUES_UPDATED_AT}),
            "/resource/": (200, [{"total": "29118"}]),
        })
        adapter = SocrataOpenDataProvider(transport)
        field = "count"
    try:
        adapter.indicators("66001")
    except ProviderError as exc:
        assert "outside the expected contract" in str(exc)
    else:
        pytest.fail(f"{provider} accepted a response missing required field '{field}'")


@pytest.mark.live
@pytest.mark.skipif(os.getenv("TRANSPARENTES_LIVE_PROVIDERS") != "1", reason="live checks disabled")
@pytest.mark.parametrize("provider", ["Croma", "Socrata"])
def test_live_pereira(provider):
    name = "TRANSPARENTES_CROMA_API_KEY" if provider == "Croma" else "TRANSPARENTES_SOCRATA_APP_TOKEN"
    if not os.getenv(name):
        pytest.skip(f"{name} required")
    secret = SecretStr(os.environ[name])
    if provider == "Croma":
        adapter = CromaTerritoryProvider(secret, urllib_transport())
        codes = EXPECTED.keys() - {REGISTRATIONS}
    else:
        adapter = SocrataOpenDataProvider(urllib_transport(), app_token=secret)
        codes = {REGISTRATIONS}
    try:
        records = adapter.indicators("66001")
    except Exception:
        pytest.fail(f"{provider} Pereira request or response validation failed", pytrace=False)
    check_records(records, codes)
