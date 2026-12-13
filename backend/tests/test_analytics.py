from datetime import UTC, datetime
from itertools import combinations
from sqlite3 import connect
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from app.analytics import public_summary, refresh_projection
from app.analytics_cli import main as analytics_cli_main
from app.cli import main
from app.config import Settings
from app.adapters.outbound.providers import build_providers
from app.application.territory import territory_context
from app.analytics_models import TerritoryIndicator
from app.analytics_routes import public_indicator
from pydantic import ValidationError
from tests.test_imports import settings
from app.main import create_app
from conftest import MERCHANT_ID
from sqlalchemy.exc import IntegrityError


def merchants(connection):
    ids = [MERCHANT_ID]
    for index in range(4):
        ids.append(str(uuid4()))
        connection.execute("INSERT INTO merchant VALUES (?, ?, ?)", (ids[-1], f"{index:064x}", 1))
    return ids


def add_support(connection, *, support_type="bono", amount=100, status="delivered",
                corrected_amount=None, merchant=MERCHANT_ID):
    support_id, case_id, source_id, event_id = (str(uuid4()) for _ in range(4))
    connection.execute(
        "INSERT INTO support VALUES (?, ?, ?, ?, ?, ?, ?)",
        (support_id, case_id, merchant, "reactivacion", "66001", support_type, status),
    )
    connection.execute(
        "INSERT INTO source_record VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (source_id, support_id, merchant, "municipal", "66001", "synthetic", event_id, "2026-12-12T14:00:00Z"),
    )
    connection.execute("""
        INSERT INTO support_event
        (id, support_id, sequence, type, channel, actor_id, municipality, source_record_id,
         occurred_at, recorded_at, amount_cop, corrects_event_id, reason, recovery_result)
        VALUES (?, ?, 1, 'delivered', 'institution', 'synthetic-agent', '66001', ?,
                '2026-12-12T14:30:00Z', '2026-12-12T14:31:00Z', ?, NULL, NULL, NULL)
    """, (event_id, support_id, source_id, amount))
    if corrected_amount is not None:
        connection.execute("""
            INSERT INTO support_event
            (id, support_id, sequence, type, channel, actor_id, municipality, source_record_id,
             occurred_at, recorded_at, amount_cop, corrects_event_id, reason, recovery_result)
            VALUES (?, ?, 2, 'corrected', 'institution', 'synthetic-agent', '66001', ?,
                    '2026-12-13T10:00:00Z', '2026-12-13T10:01:00Z', ?, ?, 'Synthetic correction', NULL)
        """, (str(uuid4()), support_id, source_id, corrected_amount, event_id))


def test_refresh_reconciles_deliveries_suppresses_cells_and_keeps_last_snapshot(pilot):
    with connect(pilot.sqlite_path) as connection:
        for index, merchant in enumerate(merchants(connection)):
            add_support(connection, merchant=merchant, corrected_amount=125 if index == 0 else None)
        for _ in range(4):
            add_support(connection, support_type="capacitacion", amount=50)
        support_id, case_id = str(uuid4()), str(uuid4())
        connection.execute(
            "INSERT INTO support VALUES (?, ?, ?, ?, ?, ?, 'approved')",
            (support_id, case_id, MERCHANT_ID, "reactivacion", "66001", "bono"),
        )

    engine = create_engine(f"sqlite:///{pilot.sqlite_path}")
    cutoff = datetime(2026, 12, 13, 12, 0, tzinfo=UTC)
    try:
        assert refresh_projection(engine, cutoff_at=cutoff) == 2
        summary = public_summary(engine)
        assert summary == {
            "cutoff_at": "2026-12-13T12:00:00Z",
            "simulated": True,
            "source": "Piloto local SQLite",
            "cells": [{
                "municipality": "66001", "period": "2026-12", "support_type": "bono",
                "count": 5, "amount_cop": 525,
            }],
        }
        assert refresh_projection(engine, cutoff_at=cutoff) == 2
        assert public_summary(engine) == summary

        with TestClient(create_app(pilot)) as client:
            response = client.get("/v1/public/summary")
            assert response.status_code == 200
            assert response.json() == summary
            for field in ("digest", "merchant_id", "external_id", "document", MERCHANT_ID):
                assert field not in response.text
            filters = {"municipality": "66001", "period": "2026-12", "support_type": "capacitacion"}
            for size in range(1, 4):
                for keys in combinations(filters, size):
                    params = {key: filters[key] for key in keys}
                    payload = client.get("/v1/public/summary", params=params).json()
                    assert payload == (summary | {"cells": []} if "support_type" in keys else summary)
            assert public_summary(engine, threshold=6)["cells"] == []
            assert client.get("/v1/public/summary?support_type=capacitacion").json()["cells"] == []
            assert client.get("/v1/public/summary?municipality=66001&period=2026-12").json() == summary
            assert client.get("/v1/public/summary?municipality=6600").status_code == 422

        with connect(pilot.sqlite_path) as connection:
            add_support(connection, amount=None)
        with pytest.raises(ValueError, match="no amount"):
            refresh_projection(engine, cutoff_at=datetime(2026, 12, 14, tzinfo=UTC))
        assert public_summary(engine) == summary
    finally:
        engine.dispose()


def test_d6_filters_cannot_reconstruct_either_hidden_group(pilot):
    from app.adapters.outbound.analytics import DuckDBGateway

    with connect(pilot.sqlite_path) as db:
        ids = merchants(db)
        for kind, buyers in {
            "visible": ids + ids[:1],
            "few_deliveries": ids,
            "few_merchants": ids[:4] + ids[:2],
        }.items():
            for merchant in buyers:
                add_support(db, support_type=kind, merchant=merchant)

    class InspectGateway(DuckDBGateway):
        def aggregate(self, deliveries):
            assert sorted(deliveries) == sorted(
                [("66001", "2026-12", "visible", 100, 5)] * 6
                + [("66001", "2026-12", "few_deliveries", 100, 5)] * 5
                + [("66001", "2026-12", "few_merchants", 100, 4)] * 6
            )
            return super().aggregate(deliveries)

    settings = pilot.model_copy(update={"suppression_threshold": 6})
    with TestClient(create_app(settings)) as client:
        engine = client.app.state.engine
        refresh_projection(engine, gateway=InspectGateway())
        assert [r["support_type"] for r in public_summary(engine, threshold=1)["cells"]] == [
            "few_deliveries", "visible"
        ]
        url = "/v1/public/summary"
        summary = client.get(url).json()
        assert set(summary) == {"cells", "source", "simulated", "cutoff_at"}
        assert summary["cells"] == [{
            "municipality": "66001", "period": "2026-12", "support_type": "visible",
            "count": 6, "amount_cop": 600,
        }]
        for kind in ("few_deliveries", "few_merchants"):
            filters = {"municipality": "66001", "period": "2026-12", "support_type": kind}
            for size in range(1, 4):
                for keys in combinations(filters, size):
                    params = {key: filters[key] for key in keys}
                    expected = summary | {"cells": []} if "support_type" in keys else summary
                    assert client.get(url, params=params).json() == expected


def test_merchant_minimum_from_environment_filters_existing_projection(pilot, monkeypatch):
    key = "TRANSPARENTES_SUPPRESSION_MIN_MERCHANTS"
    monkeypatch.delenv(key, raising=False)
    with connect(pilot.sqlite_path) as db:
        for merchant in merchants(db) + [MERCHANT_ID]:
            add_support(db, merchant=merchant)

    def configured():
        return Settings(_env_file=None, database_path=pilot.sqlite_path, suppression_threshold=5)

    initial = configured()
    assert initial.suppression_min_merchants == 5
    with TestClient(create_app(initial)) as client:
        refresh_projection(client.app.state.engine)
        summary = client.get("/v1/public/summary").json()
        assert summary["cells"][0]["count"] == 6
        assert "merchant_count" not in summary["cells"][0]

    monkeypatch.setenv(key, "6")
    with TestClient(create_app(configured())) as client:
        assert client.get("/v1/public/summary").json() == summary | {"cells": []}

    monkeypatch.setenv(key, "4")
    with pytest.raises(ValidationError, match="suppression_min_merchants"):
        configured()


def test_summary_without_successful_refresh_is_unavailable(pilot):
    with TestClient(create_app(pilot)) as client:
        assert client.get("/v1/public/summary").status_code == 503


def test_analytics_refresh_command_is_local_and_rebuildable(pilot):
    assert analytics_cli_main(["refresh"]) == 0
    engine = create_engine(f"sqlite:///{pilot.sqlite_path}")
    try:
        summary = public_summary(engine)
        assert summary is not None
        assert summary["simulated"] is True
        assert summary["source"] == "Piloto local SQLite"
        assert summary["cells"] == []
    finally:
        engine.dispose()


def test_failed_sqlite_publish_keeps_previous_snapshot(pilot):
    with connect(pilot.sqlite_path) as connection:
        for merchant in merchants(connection):
            add_support(connection, merchant=merchant)

    engine = create_engine(f"sqlite:///{pilot.sqlite_path}")
    try:
        cutoff = datetime(2026, 12, 13, 12, 0, tzinfo=UTC)
        refresh_projection(engine, cutoff_at=cutoff)
        previous = public_summary(engine)
        with connect(pilot.sqlite_path) as connection:
            add_support(connection)
            connection.execute("""
                CREATE TRIGGER fail_projection_metadata
                BEFORE INSERT ON public_summary_metadata
                BEGIN SELECT RAISE(ABORT, 'synthetic projection failure'); END
            """)

        with pytest.raises(IntegrityError):
            refresh_projection(engine, cutoff_at=datetime(2026, 12, 14, tzinfo=UTC))
        assert public_summary(engine) == previous
    finally:
        engine.dispose()


def test_seed_reconciles_before_and_after_delivery(settings, monkeypatch):
    monkeypatch.setattr("app.cli.DELIVERIES", "not-used-by-import-only-test.csv")
    assert main(["demo", "seed", "--city", "66001"], settings) == 0
    assert main(["analytics", "refresh"], settings) == 0
    with connect(settings.sqlite_path) as db:
        assert db.execute("SELECT count(*) FROM merchant").fetchone() == (10,)
        assert db.execute("SELECT count(*) FROM support").fetchone() == (15,)
        assert db.execute("SELECT count(*) FROM public_summary_cell").fetchone() == (0,)
        # Exercise a correction on one seeded case while fourteen others remain pending.
        support, source = db.execute("SELECT support_id, id FROM source_record LIMIT 1").fetchone()
        db.execute("UPDATE support SET status='delivered' WHERE id=?", (support,))
        delivery = str(uuid4())
        for seq, kind, event, amount, target in [
            (2, "delivered", delivery, 100, None),
            (3, "corrected", str(uuid4()), 125, delivery),
        ]:
            db.execute("""
                INSERT INTO support_event
                (id, support_id, sequence, type, channel, actor_id, municipality, source_record_id,
                 occurred_at, recorded_at, amount_cop, corrects_event_id, reason)
                VALUES (?, ?, ?, ?, 'institution', 'demo', '66001', ?,
                        '2026-12-12T14:30:00Z', '2026-12-12T14:31:00Z', ?, ?, ?)
            """, (event, support, seq, kind, source, amount, target, "demo" if target else None))
        db.execute("""
            INSERT INTO support_event
            (id, support_id, sequence, type, channel, actor_id, municipality, source_record_id,
             occurred_at, recorded_at, recovery_result)
            VALUES (?, ?, 4, 'recovery_reported', 'institution', 'demo', '66001', ?,
                    '2026-12-13T14:30:00Z', '2026-12-13T14:31:00Z', 'reactivated')
        """, (str(uuid4()), support, source))
    assert main(["analytics", "refresh"], settings) == 0
    with connect(settings.sqlite_path) as db:
        assert db.execute(
            "SELECT count, amount_cop, merchant_count FROM public_summary_cell"
        ).fetchall() == [(1, 125, 1)]
    with TestClient(create_app(settings)) as client:
        assert client.get("/v1/public/summary").json()["cells"] == []


def test_official_snapshots_keep_scope_and_public_payload_is_private(pilot):
    records = territory_context("66001", *build_providers(pilot))
    assert {r.geography_level for r in records} == {
        "municipality", "metropolitan_area", "chamber_jurisdiction"
    }
    assert all(r.provider and not r.simulated for r in records)
    with TestClient(create_app(pilot)) as client:
        # D11: each official indicator keeps the geography and period its source publishes.
        indicators = client.get("/v1/public/territories?municipality=66001").json()["indicators"]
        assert {
            (item["indicator"], item["geography_name"], item["geography_level"], item["period_type"], item["period"])
            for item in indicators
        } == {
            ("Tasa de Desocupación (TD)", "Pereira A.M.", "metropolitan_area", "rolling_quarter", "2026-10"),
            ("Índice de Pobreza Multidimensional (total)", "Pereira", "municipality", "census_year", "2018"),
            ("Privación por trabajo informal (IPM)", "Pereira", "municipality", "census_year", "2018"),
            ("Matrículas mercantiles activas de personas naturales",
             "Cámara de Comercio de Pereira (jurisdicción)", "chamber_jurisdiction", "month", "2026-12"),
        }
        assert all(
            item["simulated"] is False and item["dataset_url"].startswith("https://") and item["source_as_of"]
            for item in indicators
        )
        census = client.get("/v1/public/territories?period=2018").json()["indicators"]
        assert {item["period_type"] for item in census} == {"census_year"} and len(census) == 2
        monthly, = client.get("/v1/public/territories?period_type=month").json()["indicators"]
        assert monthly["geography_level"] == "chamber_jurisdiction" and monthly["value"] == 29118
        assert client.get("/v1/public/territories?period=2026-Q4").json() == {"indicators": []}
        assert client.get("/v1/public/territories?municipality=11001").json() == {"indicators": []}
        for invalid in ("period=2026-13", "period=18", "period_type=weekly"):
            assert client.get(f"/v1/public/territories?{invalid}").status_code == 422


@pytest.mark.parametrize(("city", "name", "chamber", "values"), [
    ("76001", "Cali", "camara-08", (9.7829, 11.9, 75.3, 107322)),
    ("17001", "Manizales", "camara-20", (8.0976, 13.9, 70.4, 27252)),
])
def test_public_territories_serves_selected_city_from_snapshot(pilot, city, name, chamber, values):
    settings = pilot.model_copy(update={"territory_source": "http"})
    route = "/v1/public/territories"
    with TestClient(create_app(settings)) as client:
        response = client.get(route, params={"municipality": city})
        assert response.status_code == 200
        indicators = response.json()["indicators"]
        assert len(indicators) == 4
        assert {
            (row["geography_code"], row["geography_name"], row["geography_level"],
             row["period"], row["period_type"], row["value"])
            for row in indicators
        } == {
            (city, f"{name} A.M.", "metropolitan_area", "2026-10", "rolling_quarter", values[0]),
            (city, name, "municipality", "2018", "census_year", values[1]),
            (city, name, "municipality", "2018", "census_year", values[2]),
            (chamber, f"Cámara de Comercio de {name} (jurisdicción)",
             "chamber_jurisdiction", "2026-12", "month", values[3]),
        }
        assert all(
            row["provider"] and row["dataset_url"].startswith("https://")
            and row["source_as_of"] and not row["simulated"]
            for row in indicators
        )
        filtered = client.get(route, params={"municipality": city, "period_type": "month"})
        assert filtered.json()["indicators"] == [row for row in indicators if row["period_type"] == "month"]


def test_public_territories_exposes_only_compatible_fields(pilot, monkeypatch):
    record = territory_context("66001", *build_providers(pilot))[0]
    example = record.model_copy(update={
        "geography_level": "municipality", "geography_code": "66001", "geography_name": "Pereira",
        "indicator": "example", "period": "2026-12", "provider": "fixture", "dataset": "example",
    })
    monkeypatch.setattr("app.analytics_routes.territory_context", lambda *args: [example])
    with TestClient(create_app(pilot)) as client:
        route = "/v1/public/territories?municipality=66001&period="
        item, = client.get(route + "2026-12").json()["indicators"]
        assert item["simulated"] is False and item["provider"] == "fixture"
        assert set(item) == {
            "geography_code", "geography_name", "geography_level", "provider", "dataset", "dataset_url",
            "indicator", "period", "period_type", "unit", "value", "source_as_of", "fetched_at", "simulated",
        }
        assert client.get(route + "2026-11").json()["indicators"] == []


@pytest.mark.parametrize(("period_type", "period", "valid"), [
    ("year", "2025", True), ("census_year", "2018", True), ("quarter", "2026-Q3", True),
    ("rolling_quarter", "2026-10", True), ("month", "2026-12", True),
    ("census_year", "2018-01", False), ("quarter", "2026-10", False),
    ("rolling_quarter", "2026-Q4", False), ("month", "2026", False),
])
def test_territory_period_must_match_its_type(pilot, period_type, period, valid):
    record = public_indicator(territory_context("66001", *build_providers(pilot))[0])
    fields = record.model_dump() | {"period_type": period_type, "period": period}
    if valid:
        assert TerritoryIndicator.model_validate(fields).period == period
    else:
        with pytest.raises(ValidationError, match="does not match period_type"):
            TerritoryIndicator.model_validate(fields)
