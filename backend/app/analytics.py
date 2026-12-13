"""Local, rebuildable public aggregates computed with DuckDB."""

import re
from collections import defaultdict
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Engine

from app.adapters.outbound.analytics import DuckDBGateway
from app.application.analytics import AnalyticsGateway, Delivery
from app.analytics_models import SummaryCell
from app.config import SUPPRESSION_MIN_MERCHANTS, SUPPRESSION_THRESHOLD


SUMMARY_SOURCE = "Piloto local SQLite"


def current_deliveries(engine: Engine) -> list[Delivery]:
    """Return effective deliveries with the distinct merchant count of their cell.

    Identities, source IDs, case IDs, and event IDs stay inside the operational
    database and are never copied into the analytical store.
    """
    with engine.connect() as connection:
        rows = connection.execute(text("""
            WITH coverage AS (
                SELECT s.municipality, s.support_type, substr(d.occurred_at, 1, 7) AS period,
                       COUNT(DISTINCT s.merchant_id) AS merchant_count
                FROM support s JOIN support_event d ON d.support_id = s.id
                WHERE s.status = 'delivered' AND d.type = 'delivered'
                GROUP BY s.municipality, s.support_type, substr(d.occurred_at, 1, 7)
            )
            SELECT s.id AS support_id, s.municipality, s.support_type, c.merchant_count,
                   e.id AS event_id, e.type, e.sequence, e.occurred_at,
                   e.amount_cop, e.corrects_event_id
            FROM support AS s
            JOIN support_event AS e ON e.support_id = s.id
            LEFT JOIN coverage c ON e.type = 'delivered' AND c.municipality = s.municipality
                AND c.support_type = s.support_type AND c.period = substr(e.occurred_at, 1, 7)
            WHERE s.status = 'delivered' AND e.type IN ('delivered', 'corrected')
            ORDER BY s.id, e.sequence
        """)).mappings().all()

    by_support: dict[str, list[Any]] = defaultdict(list)
    for row in rows:
        by_support[row["support_id"]].append(row)

    deliveries: list[Delivery] = []
    for events in by_support.values():
        delivered = [event for event in events if event["type"] == "delivered"]
        if len(delivered) != 1:
            raise ValueError("Delivered support must have exactly one delivery event")

        effective = delivered[0]
        current_event_id = effective["event_id"]
        for event in events:
            if event["type"] == "corrected" and event["corrects_event_id"] == current_event_id:
                effective = event
                current_event_id = event["event_id"]

        if effective["amount_cop"] is None:
            raise ValueError("A delivered support has no amount for public reconciliation")

        period = delivered[0]["occurred_at"][:7]
        if not re.fullmatch(r"[0-9]{4}-(0[1-9]|1[0-2])", period):
            raise ValueError("Delivery event has an invalid timestamp")
        deliveries.append((
            events[0]["municipality"], period, events[0]["support_type"], effective["amount_cop"],
            delivered[0]["merchant_count"],
        ))
    return deliveries


def refresh_projection(
    engine: Engine, *, gateway: AnalyticsGateway = DuckDBGateway(), cutoff_at: datetime | None = None
) -> int:
    """Aggregate with DuckDB, then atomically publish into SQLite.

    The analytical input contains no identity or source identifiers. The SQLite
    transaction swaps the aggregate and cutoff together, preserving the last
    successful projection if any insert or validation fails.
    """
    deliveries = current_deliveries(engine)
    timestamp = (cutoff_at or datetime.now(UTC)).astimezone(UTC).isoformat(timespec="seconds")
    timestamp = timestamp.replace("+00:00", "Z")

    aggregated = gateway.aggregate(deliveries)
    for city, month, kind, count, amount, _ in aggregated:
        SummaryCell(municipality=city, period=month, support_type=kind, count=count, amount_cop=amount)

    with engine.begin() as connection:
        connection.exec_driver_sql("BEGIN IMMEDIATE")
        connection.execute(text("DELETE FROM public_summary_cell"))
        if aggregated:
            connection.execute(text("""
                INSERT INTO public_summary_cell
                    (municipality, period, support_type, count, amount_cop, merchant_count)
                VALUES (:municipality, :period, :support_type, :count, :amount_cop, :merchant_count)
            """), [
                {"municipality": row[0], "period": row[1], "support_type": row[2],
                 "count": row[3], "amount_cop": row[4], "merchant_count": row[5]}
                for row in aggregated
            ])
        connection.execute(text("DELETE FROM public_summary_metadata"))
        connection.execute(text("""
            INSERT INTO public_summary_metadata (singleton, cutoff_at, simulated, source)
            VALUES (1, :cutoff_at, 1, :source)
        """), {"cutoff_at": timestamp, "source": SUMMARY_SOURCE})
    return len(aggregated)


def public_summary(
    engine: Engine,
    *,
    threshold: int = SUPPRESSION_THRESHOLD,
    min_merchants: int = SUPPRESSION_MIN_MERCHANTS,
    municipality: str | None = None,
    period: str | None = None,
    support_type: str | None = None,
) -> dict[str, Any] | None:
    """Read only published cells. No marginal totals are generated."""
    with engine.connect() as connection:
        connection.exec_driver_sql("BEGIN")
        metadata = connection.execute(text("""
            SELECT cutoff_at, simulated, source
            FROM public_summary_metadata WHERE singleton = 1
        """)).fetchone()
        if metadata is None:
            return None

        filters = ["count >= :threshold", "merchant_count >= :min_merchants"]
        parameters: dict[str, Any] = {"threshold": threshold, "min_merchants": min_merchants}
        for column, value in (
            ("municipality", municipality), ("period", period), ("support_type", support_type)
        ):
            if value is not None:
                filters.append(f"{column} = :{column}")
                parameters[column] = value
        cells = connection.execute(text(f"""
            SELECT municipality, period, support_type, count, amount_cop
            FROM public_summary_cell
            WHERE {' AND '.join(filters)}
            ORDER BY municipality, period, support_type
        """), parameters).mappings().all()
    return {
        "cutoff_at": metadata[0],
        "simulated": bool(metadata[1]),
        "source": metadata[2],
        "cells": [
            {"municipality": row["municipality"], "period": row["period"],
             "support_type": row["support_type"], "count": row["count"],
             "amount_cop": row["amount_cop"]}
            for row in cells
        ],
    }
