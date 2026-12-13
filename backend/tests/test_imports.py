from sqlite3 import connect

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy.exc import OperationalError

import app.imports
from app.analytics import refresh_projection
from app.cli import FIXTURES_DIR, SOURCES, import_row, main, read_csv, seed_catalog
from app.config import InstitutionalCredential
from app.database import create_database_engine
from app.imports import import_rows
from app.main import create_app

PEREIRA = FIXTURES_DIR / "pereira"
IDENTITY_KEY = "synthetic-import-key-" * 3
MUNICIPAL_TOKEN = "alcaldia-pereira-" * 3
PRIVATE_TOKEN = "fondo-comercio-demo-" * 3
TABLES = ("merchant", "support", "source_record", "support_event")


@pytest.fixture
def settings(pilot):
    credentials = [
        InstitutionalCredential(actor_id="agente-municipal", organization_id="alcaldia-pereira", token=MUNICIPAL_TOKEN),
        InstitutionalCredential(actor_id="agente-fondo", organization_id="fondo-comercio-demo", token=PRIVATE_TOKEN),
    ]
    configured = pilot.model_copy(update={
        "identity_key": SecretStr(IDENTITY_KEY), "institution_credentials": credentials,
    })
    with connect(configured.sqlite_path) as connection:
        connection.execute("DELETE FROM merchant")
    engine = create_database_engine(configured)
    seed_catalog(engine, read_csv(PEREIRA / "programas.csv"))
    engine.dispose()
    return configured


def counts(settings) -> dict[str, int]:
    with connect(settings.sqlite_path) as connection:
        return {table: connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] for table in TABLES}


def source(name: str) -> list[dict]:
    return [import_row(row) for row in read_csv(PEREIRA / name)]


def expected(column: str) -> dict[str, list[str]]:
    rows = read_csv(PEREIRA / "resultados-esperados.csv")
    return {name: [row[column] for row in rows if row["source_file"] == name] for name in SOURCES}


def actor_for(settings, organization_id):
    return next(c for c in settings.institution_credentials if c.organization_id == organization_id)


def test_pereira_sources_match_expected_results_and_counts(settings):
    engine = create_database_engine(settings)
    first, repeat = expected("first_import"), expected("repeat_import")
    organizations = {"municipal.csv": "alcaldia-pereira", "privada.csv": "fondo-comercio-demo"}
    try:
        support_ids = {}
        for name in SOURCES:
            results = import_rows(engine, actor_for(settings, organizations[name]), source(name), settings)
            assert [result.status for result in results.rows] == first[name]
            support_ids[name] = [result.support_id for result in results.rows]
        assert counts(settings) == {"merchant": 10, "support": 15, "source_record": 15, "support_event": 15}

        for name in SOURCES:
            results = import_rows(engine, actor_for(settings, organizations[name]), source(name), settings)
            assert [result.status for result in results.rows] == repeat[name]
            assert [result.support_id for result in results.rows] == support_ids[name]
        assert counts(settings) == {"merchant": 10, "support": 15, "source_record": 15, "support_event": 15}
    finally:
        engine.dispose()

    with connect(settings.sqlite_path) as connection:
        same_identity = connection.execute(
            "SELECT COUNT(DISTINCT merchant_id) FROM support WHERE id IN (?, ?)",
            (str(support_ids["municipal.csv"][0]), str(support_ids["privada.csv"][0])),
        ).fetchone()[0]
        stored = "".join(str(row) for row in connection.execute("SELECT * FROM merchant"))
    assert same_identity == 1
    assert "DEMO" not in stored.upper()


def test_seed_command_is_idempotent_and_keeps_identities_out_of_output(settings, capsys):
    assert main(["demo", "seed", "--city", "66001"], settings) == 0
    first = capsys.readouterr().out
    assert "municipal.csv: created=6" in first
    assert "privada.csv: created=9, rejected=1" in first
    assert "fila 4: rejected (invalid_request)" in first
    assert "entregas.csv: corrected=1, delivered=12" in first

    assert main(["demo", "seed", "--city", "66001"], settings) == 0
    second = capsys.readouterr().out
    assert "municipal.csv: unchanged=6" in second
    assert "privada.csv: rejected=1, unchanged=9" in second
    assert "entregas.csv: unchanged=13" in second
    assert counts(settings) == {"merchant": 10, "support": 15, "source_record": 15, "support_event": 55}
    for output in (first, second):
        assert "DEMO-" not in output.upper()
        assert IDENTITY_KEY not in output


def test_seed_command_requires_an_identity_key(settings, capsys):
    assert main(["demo", "seed", "--city", "66001"], settings.model_copy(update={"identity_key": None})) == 2
    assert "TRANSPARENTES_IDENTITY_KEY" in capsys.readouterr().err
    assert counts(settings)["support"] == 0


def test_api_reports_each_row_independently(settings):
    valid = source("municipal.csv")[0]
    rows = [
        valid,
        {**valid, "occurred_at": "2026-11-03T09:30:00"},
        {**valid, "source": {**valid["source"], "organization_id": "fondo-comercio-demo"}},
        {**valid, "program_id": "programa-inexistente",
         "source": {**valid["source"], "external_id": "MUN-PEI-9999"}},
        {**valid, "program_id": "fondo-reactiva-demo",
         "source": {**valid["source"], "external_id": "MUN-PEI-9998"}},
        {**valid, "unexpected": True},
    ]
    headers = {"Authorization": f"Bearer {MUNICIPAL_TOKEN}"}
    with TestClient(create_app(settings)) as client:
        response = client.post("/v1/imports", json={"rows": rows}, headers=headers)
        assert response.status_code == 200, response.text
        results = response.json()["rows"]
        assert [(r["row"], r["status"], r.get("error_code")) for r in results] == [
            (1, "created", None),
            (2, "rejected", "invalid_request"),
            (3, "rejected", "forbidden"),
            (4, "rejected", "not_found"),
            (5, "rejected", "forbidden"),
            (6, "rejected", "invalid_request"),
        ]

        repeated = client.post("/v1/imports", json={"rows": [valid]}, headers=headers).json()["rows"]
        assert repeated == [{"row": 1, "status": "unchanged", "support_id": results[0]["support_id"]}]
    assert counts(settings) == {"merchant": 1, "support": 1, "source_record": 1, "support_event": 1}


def test_api_requires_institution_and_a_bounded_batch(settings):
    row = source("municipal.csv")[0]
    with TestClient(create_app(settings)) as client:
        assert client.post("/v1/imports", json={"rows": [row]}).status_code == 401
        headers = {"Authorization": f"Bearer {MUNICIPAL_TOKEN}"}
        for body in ({"rows": []}, {"rows": [row] * 501}, {}):
            invalid = client.post("/v1/imports", json=body, headers=headers)
            assert invalid.status_code == 422
            assert invalid.json() == {"error": {"code": "invalid_request"}}


def test_reimport_rejects_changed_origin_content_without_writes(settings):
    original = source("municipal.csv")[0]
    original["occurred_at"] = "2026-11-03T09:30:00-05:00"
    equivalent = {**original, "occurred_at": "2026-11-03T14:30:00Z"}
    changed = [
        {**original, "program_id": "otro-programa"},
        {**original, "municipality": "66002"},
        {**original, "support_type": "otra-ayuda"},
        {**original, "occurred_at": "2026-11-03T14:30:01Z"},
        {**original, "identity": {**original["identity"], "document_number": "DEMO-OTRO"}},
    ]
    headers = {"Authorization": f"Bearer {MUNICIPAL_TOKEN}"}
    with TestClient(create_app(settings)) as client:
        def submit(rows):
            response = client.post("/v1/imports", headers=headers, json={"rows": rows})
            assert response.status_code == 200, response.text
            return response.json()["rows"]

        created, = submit([original])
        assert created["status"] == "created"
        with connect(settings.sqlite_path) as connection:
            before = list(connection.iterdump())
        assert submit([*changed, equivalent]) == [
            {"row": number, "status": "rejected", "error_code": "origin_conflict"}
            for number in range(1, 6)
        ] + [{"row": 6, "status": "unchanged", "support_id": created["support_id"]}]
        with connect(settings.sqlite_path) as connection:
            assert list(connection.iterdump()) == before


def test_imported_support_correction_preserves_history_and_projects_one_delivery(settings):
    original = source("municipal.csv")[0]
    headers = {"Authorization": f"Bearer {MUNICIPAL_TOKEN}"}
    with TestClient(create_app(settings)) as client:
        created = client.post("/v1/imports", headers=headers, json={"rows": [original]})
        support_id = created.json()["rows"][0]["support_id"]
        route = f"/v1/supports/{support_id}/events"

        def event(kind, **fields):
            return client.post(route, headers=headers, json={
                "type": kind, "occurred_at": original["occurred_at"], **fields,
            })

        assert event("review_started").status_code == 201
        assert event("approved").status_code == 201
        delivered = event("delivered", amount_cop=100)
        assert delivered.status_code == 201, delivered.text
        delivery_id = delivered.json()["id"]
        corrected = event("corrected", amount_cop=125, reason="Corrección ficticia",
                          corrects_event_id=delivery_id)
        assert corrected.status_code == 201, corrected.text
        assert corrected.json()["corrects_event_id"] == delivery_id
        refresh_projection(client.app.state.engine)

    with connect(settings.sqlite_path) as connection:
        assert connection.execute(
            "SELECT type, amount_cop, corrects_event_id FROM support_event ORDER BY sequence"
        ).fetchall() == [
            ("registered", None, None), ("review_started", None, None),
            ("approved", None, None), ("delivered", 100, None),
            ("corrected", 125, delivery_id),
        ]
        # Verify the summary projection before the public suppression threshold.
        assert connection.execute(
            "SELECT count, amount_cop, merchant_count FROM public_summary_cell"
        ).fetchall() == [(1, 125, 1)]


def test_failure_rolls_back_only_the_affected_row(settings, monkeypatch):
    original = app.imports.create_support

    def failing_second_row(connection, actor, data):
        if data.source.external_id == "MUN-PEI-0002":
            original(connection, actor, data)
            raise OperationalError("INSERT", {}, Exception("simulated failure"))
        return original(connection, actor, data)

    monkeypatch.setattr(app.imports, "create_support", failing_second_row)
    engine = create_database_engine(settings)
    actor = actor_for(settings, "alcaldia-pereira")
    try:
        results = import_rows(engine, actor, source("municipal.csv"), settings)
        assert [(r.status, r.error_code) for r in results.rows] == [
            ("created", None), ("retryable", "unavailable"), ("created", None), ("created", None),
            ("created", None), ("created", None),
        ]
        assert counts(settings) == {"merchant": 4, "support": 5, "source_record": 5, "support_event": 5}

        monkeypatch.setattr(app.imports, "create_support", original)
        retried = import_rows(engine, actor, source("municipal.csv"), settings)
        assert [r.status for r in retried.rows] == ["unchanged", "created", "unchanged", "unchanged", "unchanged", "unchanged"]
    finally:
        engine.dispose()
    assert counts(settings) == {"merchant": 5, "support": 6, "source_record": 6, "support_event": 6}
