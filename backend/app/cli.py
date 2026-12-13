"""Command line tools for the local pilot.

Usage: python -m app.cli demo seed --city 66001
"""

import argparse
import csv
import sys
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from getpass import GetPassWarning, getpass
from pathlib import Path
from uuid import UUID, uuid4
from warnings import catch_warnings, simplefilter

from sqlalchemy import text
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.exc import SQLAlchemyError

from app.config import BACKEND_DIR, Settings
from app.database import create_database_engine
from app.duplicates import DuplicateReview, pilot_duplicate_review
from app.errors import ApiError
from app.event_integrity import verify_event_chains
from app.imports import ImportResults, import_rows
from app.institution_auth import authenticate_institution
from app.support_models import EventInput, Source
from app.supports import append_event, support_for_institution
from app.unit_of_work import UnitOfWork

FIXTURES_DIR = BACKEND_DIR / "fixtures"
CITIES = {"66001": "pereira", "76001": "cali", "17001": "manizales"}
CATALOG = "programas.csv"
SOURCES = ("municipal.csv", "privada.csv")
DELIVERIES = "entregas.csv"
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


def seed_catalog(engine: Engine, rows: list[dict[str, str]], *, city: str | None = None) -> None:
    with UnitOfWork(engine).write() as connection:
        if city is not None:
            connection.execute(
                text("INSERT OR IGNORE INTO municipality (divipola, name) VALUES (:divipola, :name)"),
                {"divipola": city, "name": CITIES[city].title()},
            )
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


def seed_delivery(
    connection: Connection, row: dict[str, str], review: DuplicateReview, city: str,
) -> str:
    source = Source.model_validate({field: row.get(field) for field in SOURCE_FIELDS})
    params = {**source.model_dump(), "city": city}
    support_id = connection.execute(text("""
        SELECT sr.support_id FROM source_record AS sr
        JOIN support AS s ON s.id = sr.support_id
        WHERE sr.organization_id = :organization_id AND sr.system = :system
          AND sr.external_id = :external_id AND s.municipality = :city
    """), params).scalar_one_or_none()
    if support_id is None:
        raise ApiError(404, "not_found")

    stamp = row["delivered_at"]
    delivery = EventInput(type="delivered", occurred_at=stamp, amount_cop=int(row["amount_cop"]))
    correction_fields = [row.get(field) or "" for field in (
        "corrected_at", "corrected_amount_cop", "correction_reason",
    )]
    correction = None
    if any(correction_fields):
        corrected_at, corrected_amount, reason = correction_fields
        correction = EventInput(
            type="corrected", occurred_at=corrected_at, amount_cop=int(corrected_amount), reason=reason,
        )
        if not reason.strip():
            raise ValueError("Missing correction reason")

    actor = SeedActor(SEED_ACTOR, source.organization_id)
    support = support_for_institution(connection, support_id, actor.organization_id)
    if support["status"] in {"registered", "under_review"}:
        if support["status"] == "registered":
            append_event(connection, support, actor, EventInput(type="review_started", occurred_at=stamp), review)
            support = support_for_institution(connection, support_id, actor.organization_id)
        append_event(connection, support, actor, EventInput(type="approved", occurred_at=stamp), review)
        support = support_for_institution(connection, support_id, actor.organization_id)

    added = support["status"] != "delivered"
    if added:
        resolution = (row.get("duplicate_resolution") or "").strip()
        if resolution:
            for alert in review.check(connection, support_id).alerts:
                if alert.status == "pending":
                    review.resolve(connection, support_id, str(alert.alert_id), actor.actor_id, resolution)
        if append_event(connection, support, actor, delivery, review) is None:
            return "review_required"
        support = support_for_institution(connection, support_id, actor.organization_id)

    history = connection.execute(text("""
        SELECT id, occurred_at, amount_cop, reason, corrects_event_id FROM support_event
        WHERE support_id = :id AND type IN ('delivered', 'corrected') ORDER BY sequence
    """), support).mappings().all()
    if not history:
        raise ApiError(503, "unavailable")
    original, *corrections = history
    if (original["amount_cop"], datetime.fromisoformat(original["occurred_at"])) != (
        delivery.amount_cop, delivery.occurred_at,
    ):
        raise ApiError(409, "origin_conflict")
    if correction is not None:
        matching = any(
            previous["amount_cop"] == correction.amount_cop
            and datetime.fromisoformat(previous["occurred_at"]) == correction.occurred_at
            and previous["reason"] == correction.reason
            and previous["corrects_event_id"] == original["id"]
            for previous in corrections
        )
        if not matching:
            correction = correction.model_copy(update={"corrects_event_id": UUID(original["id"])})
            append_event(connection, support, actor, correction, review)
            return "corrected"
    return "delivered" if added else "unchanged"


def seed_deliveries(
    engine: Engine, path: Path, settings: Settings, city: str, imported_ids: set[str],
) -> tuple[list[str], bool]:
    review = pilot_duplicate_review(settings)
    unit = UnitOfWork(engine)
    totals = Counter()
    errors = []
    for number, row in enumerate(read_csv(path), start=1):
        try:
            with unit.write() as connection:
                status = seed_delivery(connection, row, review, city)
        except ApiError as error:
            errors.append(f"  fila {number}: {error.code}")
        except (KeyError, TypeError, ValueError):
            errors.append(f"  fila {number}: invalid_request")
        except SQLAlchemyError:
            errors.append(f"  fila {number}: unavailable")
        else:
            totals[status] += 1

    # Cases omitted from the delivery file can still have pending alerts.
    with unit.write() as connection:
        for support_id in sorted(imported_ids):
            review.check(connection, support_id)
    summary = ", ".join(f"{status}={totals[status]}" for status in sorted(totals))
    return [f"{path.name}: {summary}", *errors], bool(errors)


def seed_city(city: str, settings: Settings) -> tuple[list[str], bool]:
    directory = FIXTURES_DIR / CITIES[city]
    engine = create_database_engine(settings)
    try:
        seed_catalog(engine, read_csv(directory / CATALOG), city=city)
        report, retry = [], False
        imported_ids = set()
        for name in SOURCES:
            rows = read_csv(directory / name)
            organizations = {row["organization_id"] for row in rows}
            if len(organizations) != 1:
                raise ValueError(f"{name} must contain exactly one organization")
            actor = SeedActor(SEED_ACTOR, organizations.pop())
            results = import_rows(engine, actor, [import_row(row) for row in rows], settings)
            report.append(summarize(name, results))
            retry = retry or any(result.status == "retryable" for result in results.rows)
            imported_ids.update(str(result.support_id) for result in results.rows if result.support_id)
        if (directory / DELIVERIES).is_file():
            deliveries, failed = seed_deliveries(engine, directory / DELIVERIES, settings, city, imported_ids)
            report.extend(deliveries)
            retry = retry or failed
        return report, retry
    finally:
        engine.dispose()


def resolve_alert(settings: Settings, support_id: UUID, alert_id: UUID, reason: str) -> int:
    if not reason.strip():
        print("Indica un motivo de resolución.", file=sys.stderr)
        return 2

    try:
        with catch_warnings():
            simplefilter("error", GetPassWarning)
            token = getpass("Token institucional: ")
        actor = authenticate_institution(settings, token)
    except (EOFError, GetPassWarning, KeyboardInterrupt):
        print("La credencial requiere una terminal interactiva.", file=sys.stderr)
        return 2
    except ApiError as exc:
        print(exc.code, file=sys.stderr)
        return 1

    engine = create_database_engine(settings)
    try:
        with UnitOfWork(engine).write() as connection:
            support = support_for_institution(connection, str(support_id), actor.organization_id)
            if not pilot_duplicate_review(settings).resolve(
                connection, support["id"], str(alert_id), actor.actor_id, reason
            ):
                raise ApiError(404, "not_found")
    except ApiError as exc:
        print(exc.code, file=sys.stderr)
        return 1
    except SQLAlchemyError:
        print("unavailable", file=sys.stderr)
        return 1
    finally:
        engine.dispose()

    print("Alerta resuelta.")
    return 0


def verify_integrity(settings: Settings) -> int:
    engine = create_database_engine(settings)
    try:
        with UnitOfWork(engine).read() as connection:
            failure = verify_event_chains(connection)
    except SQLAlchemyError:
        print("No se pudo verificar la base de datos.", file=sys.stderr)
        return 1
    finally:
        engine.dispose()
    if failure is not None:
        print(f"Fallo de integridad: {failure}", file=sys.stderr)
        return 1
    print("Cadenas de eventos verificadas.")
    return 0


def run_checkpoint(arguments: argparse.Namespace, settings: Settings) -> int:
    from app.adapters.outbound.checkpoint_store import LocalCheckpointStore
    from app.application.checkpoint import CheckpointStore
    from app.checkpoint import CheckpointError, authenticate_manifest, export_manifest, verify_checkpoint

    store: CheckpointStore = LocalCheckpointStore()
    engine = create_database_engine(settings)
    try:
        if arguments.checkpoint_command == "export":
            with UnitOfWork(engine).read() as connection:
                payload = export_manifest(connection)
            destination = arguments.output or (
                settings.sqlite_path.parent / "checkpoints" / f"checkpoint-{uuid4()}.json"
            )
            store.save(str(destination), payload)
            print(destination)
        else:
            manifest = authenticate_manifest(
                store.read(str(arguments.manifest)), store.read(str(arguments.signature)),
                settings.checkpoint_public_key,
            )
            with UnitOfWork(engine).read() as connection:
                verify_checkpoint(connection, manifest)
            print("Firma y prefijos certificados verificados.")
    except CheckpointError as exc:
        print(exc, file=sys.stderr)
        return 1
    except FileExistsError:
        print("El destino ya existe. Elige otro archivo para conservar el checkpoint anterior.", file=sys.stderr)
        return 1
    except (OSError, SQLAlchemyError):
        print("No se pudo acceder al archivo o a la base de datos.", file=sys.stderr)
        return 1
    finally:
        engine.dispose()
    return 0


def main(argv: Sequence[str] | None = None, settings: Settings | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    groups = parser.add_subparsers(dest="group", required=True)
    integrity = groups.add_parser("integrity", help="Integridad local de eventos")
    integrity_commands = integrity.add_subparsers(dest="command", required=True)
    integrity_commands.add_parser("verify")
    checkpoint = integrity_commands.add_parser("checkpoint")
    checkpoint_commands = checkpoint.add_subparsers(dest="checkpoint_command", required=True)
    export = checkpoint_commands.add_parser("export")
    export.add_argument("--output", type=Path)
    verify = checkpoint_commands.add_parser("verify")
    verify.add_argument("--manifest", required=True, type=Path)
    verify.add_argument("--signature", required=True, type=Path)
    demo = groups.add_parser("demo", help="Herramientas del piloto local")
    commands = demo.add_subparsers(dest="command", required=True)
    seed = commands.add_parser("seed", help="Cargar los fixtures ficticios de una ciudad")
    seed.add_argument("--city", required=True, choices=sorted(CITIES), help="Código DIVIPOLA")
    analytics = groups.add_parser("analytics")
    analytics.add_argument("command", choices=["refresh"])
    duplicates = groups.add_parser("duplicates", help="Revisión institucional de alertas")
    duplicate_commands = duplicates.add_subparsers(dest="command", required=True)
    resolve = duplicate_commands.add_parser("resolve", help="Resolver una alerta pendiente")
    resolve.add_argument("--support-id", type=UUID, required=True)
    resolve.add_argument("--alert-id", type=UUID, required=True)
    resolve.add_argument("--reason", required=True)
    arguments = parser.parse_args(argv)
    if arguments.group == "analytics":
        from app.analytics_cli import refresh

        return refresh(settings)

    configuration = settings or Settings()
    if arguments.group == "integrity":
        if arguments.command == "checkpoint":
            return run_checkpoint(arguments, configuration)
        return verify_integrity(configuration)
    if arguments.group == "duplicates":
        return resolve_alert(configuration, arguments.support_id, arguments.alert_id, arguments.reason)
    if configuration.identity_key is None:
        print("Configura TRANSPARENTES_IDENTITY_KEY antes de cargar los fixtures.", file=sys.stderr)
        return 2
    report, retry = seed_city(arguments.city, configuration)
    print("\n".join(report))
    return 1 if retry else 0


if __name__ == "__main__":
    sys.exit(main())
