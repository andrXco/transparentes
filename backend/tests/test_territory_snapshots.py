import csv
import socket
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import pytest

SNAPSHOT = Path(__file__).resolve().parents[1] / "snapshots" / "territorios" / "indicadores.csv"
CITIES = {"66001", "76001", "17001"}
LEVELS = {"municipality", "metropolitan_area", "chamber_jurisdiction"}
CONTRACT_FIELDS = {
    "geography_code", "geography_level", "provider", "dataset", "indicator",
    "period", "unit", "value", "fetched_at", "simulated",
}
PROVENANCE_FIELDS = {"dataset_url", "query", "period_type", "source_as_of", "city_divipola"}
PERSONAL_FIELDS = {"razon_social", "primer_nombre", "numero_identificacion", "nit", "representante_legal"}


def rows() -> list[dict[str, str]]:
    with SNAPSHOT.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


@pytest.fixture
def offline(monkeypatch):
    def refuse(*_args, **_kwargs):
        raise AssertionError("snapshots must be readable without network access")

    monkeypatch.setattr(socket, "create_connection", refuse)
    monkeypatch.setattr(socket.socket, "connect", refuse)


def summary() -> dict[str, list[dict[str, object]]]:
    by_city: dict[str, list[dict[str, object]]] = defaultdict(list)
    for row in rows():
        by_city[row["city_divipola"]].append({
            "indicator": row["indicator_code"],
            "level": row["geography_level"],
            "geography": row["geography_name"],
            "period": row["period"],
            "value": float(row["value"]),
            "unit": row["unit"],
        })
    return dict(by_city)


def test_rows_carry_contract_fields_and_provenance():
    for row in rows():
        assert CONTRACT_FIELDS | PROVENANCE_FIELDS <= {key for key, value in row.items() if value}
        assert row["simulated"] == "false"
        assert row["dataset_url"].startswith("https://")
        for field in ("fetched_at", "source_as_of"):
            assert datetime.fromisoformat(row[field]).tzinfo is not None
        float(row["value"])
    assert not PERSONAL_FIELDS & set(rows()[0])


def test_levels_are_kept_without_inferring_municipal_coverage():
    for row in rows():
        assert row["geography_level"] in LEVELS
        if row["geography_level"] == "municipality":
            assert row["geography_code"] == row["city_divipola"]
        elif row["geography_level"] == "metropolitan_area":
            assert row["geography_name"].endswith("A.M.")
        else:
            assert row["geography_code"].startswith("camara-")
            assert "jurisdicción" in row["geography_name"]


def test_each_city_has_the_same_indicators():
    indicators = defaultdict(set)
    for row in rows():
        indicators[row["city_divipola"]].add(row["indicator_code"])
    assert set(indicators) == CITIES
    assert len({frozenset(found) for found in indicators.values()}) == 1


def test_summary_is_rebuilt_offline(offline):
    built = summary()
    assert set(built) == CITIES
    pereira = {item["indicator"]: item for item in built["66001"]}
    assert pereira["unemployment_rate"] == {
        "indicator": "unemployment_rate", "level": "metropolitan_area", "geography": "Pereira A.M.",
        "period": "2026-10", "value": 9.6277, "unit": "percent",
    }
    assert pereira["ipm"]["level"] == "municipality"
    assert pereira["active_natural_person_registrations"]["level"] == "chamber_jurisdiction"
