from datetime import UTC, datetime
from pathlib import Path
from sqlite3 import connect
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from app.analytics import public_summary, refresh_projection, territory_snapshots
from app.analytics_cli import main as analytics_cli_main
from app.analytics_routes import TERRITORY_SNAPSHOTS
from app.config import Settings
from app.main import create_app
from conftest import MERCHANT_ID
from sqlalchemy.exc import IntegrityError


def add_support(connection, *, support_type="bono", amount=100, status="delivered", corrected_amount=None):
    support_id, case_id, source_id, event_id = (str(uuid4()) for _ in range(4))
    connection.execute(
        "INSERT INTO support VALUES (?, ?, ?, ?, ?, ?, ?)",
        (support_id, case_id, MERCHANT_ID, "reactivacion", "66001", support_type, status),
    )
    connection.execute(
        "INSERT INTO source_record VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (source_id, support_id, MERCHANT_ID, "municipal", "66001", "synthetic", event_id, "2026-12-12T14:00:00Z"),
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
        for index in range(5):
            add_support(connection, amount=100, corrected_amount=125 if index == 0 else None)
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
        for _ in range(5):
            add_support(connection)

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


def test_territory_provider_returns_only_contract_compatible_snapshot_rows(tmp_path, monkeypatch):
    snapshots = tmp_path / "indicadores.csv"
    snapshots.write_text(
        "geography_code,geography_level,provider,dataset,indicator,period,unit,value,fetched_at,simulated\n"
        "66001,municipality,fixture,synthetic,shops,2026-12,count,12,2026-12-13T12:00:00Z,true\n"
        "66001,metropolitan_area,fixture,synthetic,unemployment,2026-10,percent,9.6,2026-12-13T12:00:00Z,false\n"
        "66001,municipality,fixture,synthetic,census,2018,percent,15.1,2026-12-13T12:00:00Z,false\n",
        encoding="utf-8",
    )
    results = territory_snapshots(snapshots, municipality="66001", period="2026-12")
    assert results == [{
        "geography_code": "66001", "geography_level": "municipality", "provider": "fixture",
        "dataset": "synthetic", "indicator": "shops", "period": "2026-12", "unit": "count",
        "value": 12.0, "fetched_at": "2026-12-13T12:00:00Z", "simulated": True,
    }]

    monkeypatch.setattr("app.analytics_routes.TERRITORY_SNAPSHOTS", snapshots)
    with TestClient(create_app(Settings(_env_file=None, database_path=Path("data/missing.sqlite3")))) as client:
        response = client.get("/v1/public/territories?municipality=66001&period=2026-12")
        assert response.status_code == 200
        assert response.json()["indicators"] == results
        assert client.get("/v1/public/territories?period=2018").status_code == 422
