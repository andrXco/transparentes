"""Command line tools for the local pilot.

Usage: python -m app.cli demo seed --city 66001
"""

import argparse
import csv
import sys
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.engine import Engine

from app.config import BACKEND_DIR, Settings
from app.database import create_database_engine
from app.imports import ImportResults, import_rows
from app.unit_of_work import UnitOfWork

FIXTURES_DIR = BACKEND_DIR / "fixtures"
CITIES = {"66001": "pereira"}
CATALOG = "programas.csv"
SOURCES = ("municipal.csv", "privada.csv")
SEED_ACTOR = "demo-seed"
IDENTITY_FIELDS = ("country", "document_type", "document_number")
SOURCE_FIELDS = ("organization_id", "system", "external_id")


@dataclass(frozen=True)
class SeedActor:
    actor_id: str
    organization_id: str


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def import_row(row: dict[str, str]) -> dict:
    nested = {field: value for field, value in row.items()
              if field not in IDENTITY_FIELDS + SOURCE_FIELDS}
    nested["identity"] = {field: row[field] for field in IDENTITY_FIELDS}
    nested["source"] = {field: row[field] for field in SOURCE_FIELDS}
    return nested


def seed_catalog(engine: Engine, rows: list[dict[str, str]]) -> None:
    with UnitOfWork(engine).write() as connection:
        for row in rows:
            connection.execute(
                text("INSERT OR IGNORE INTO organization (id, name, type) VALUES (:organization_id, :organization_name, :organization_type)"),
                row,
            )
            connection.execute(
                text("INSERT OR IGNORE INTO program (id, organization_id, name) VALUES (:program_id, :organization_id, :program_name)"),
                row,
            )


def summarize(name: str, results: ImportResults) -> str:
    counts = Counter(result.status for result in results.rows)
    totals = ", ".join(f"{status}={counts[status]}" for status in sorted(counts))
    lines = [f"{name}: {totals}"]
    for result in results.rows:
        if result.status in {"rejected", "retryable"}:
            lines.append(f"  fila {result.row}: {result.status} ({result.error_code})")
    return "\n".join(lines)


def seed_city(city: str, settings: Settings) -> tuple[list[str], bool]:
    directory = FIXTURES_DIR / CITIES[city]
    engine = create_database_engine(settings)
    try:
        seed_catalog(engine, read_csv(directory / CATALOG))
        report, retry = [], False
        for name in SOURCES:
            rows = read_csv(directory / name)
            organizations = {row["organization_id"] for row in rows}
            if len(organizations) != 1:
                raise ValueError(f"{name} must contain exactly one organization")
            actor = SeedActor(SEED_ACTOR, organizations.pop())
            results = import_rows(engine, actor, [import_row(row) for row in rows], settings)
            report.append(summarize(name, results))
            retry = retry or any(result.status == "retryable" for result in results.rows)
        return report, retry
    finally:
        engine.dispose()


def main(argv: Sequence[str] | None = None, settings: Settings | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    groups = parser.add_subparsers(dest="group", required=True)
    demo = groups.add_parser("demo", help="Herramientas del piloto local")
    commands = demo.add_subparsers(dest="command", required=True)
    seed = commands.add_parser("seed", help="Cargar los fixtures ficticios de una ciudad")
    seed.add_argument("--city", required=True, choices=sorted(CITIES), help="Código DIVIPOLA")
    analytics = groups.add_parser("analytics")
    analytics.add_argument("command", choices=["refresh"])
    arguments = parser.parse_args(argv)
    if arguments.group == "analytics":
        from app.analytics_cli import refresh

        return refresh(settings)

    configuration = settings or Settings()
    if configuration.identity_key is None:
        print("Configura TRANSPARENTES_IDENTITY_KEY antes de cargar los fixtures.", file=sys.stderr)
        return 2
    report, retry = seed_city(arguments.city, configuration)
    print("\n".join(report))
    return 1 if retry else 0


if __name__ == "__main__":
    sys.exit(main())
