from collections import Counter
from csv import DictWriter
from shutil import copyfile
from sqlite3 import connect

from fastapi.testclient import TestClient

from app import cli
from app.main import create_app
from tests.test_imports import settings


def test_seed_deliveries_and_public_summary(settings, tmp_path, monkeypatch, capsys):
    directory = tmp_path / "pereira"
    directory.mkdir()
    fixtures = cli.FIXTURES_DIR / "pereira"
    copyfile(fixtures / cli.CATALOG, directory / cli.CATALOG)
    origins = {"MUN-PEI-0001", "MUN-PEI-0002", "MUN-PEI-0003", "MUN-PEI-0004",
               "FCD-2026-101", "FCD-2026-103"}
    for name in cli.SOURCES:
        rows = [row for row in cli.read_csv(fixtures / name) if row["external_id"] in origins]
        with (directory / name).open("w", encoding="utf-8", newline="") as handle:
            writer = DictWriter(handle, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    monkeypatch.setattr(cli, "FIXTURES_DIR", tmp_path)
    (directory / cli.DELIVERIES).write_text(
        "organization_id,system,external_id,delivered_at,amount_cop,"
        "duplicate_resolution,corrected_at,corrected_amount_cop,correction_reason\n"
        "alcaldia-pereira,piloto-municipal,MUN-PEI-0001,2026-11-20T10:00:00-05:00,"
        "100,Revisión municipal,2026-11-24T09:00:00-05:00,125,Corrección de prueba\n"
        + "".join(
            f"alcaldia-pereira,piloto-municipal,MUN-PEI-000{number},2026-11-20T10:00:00-05:00,100,,,,\n"
            for number in (2, 3, 4)
        )
        + "fondo-comercio-demo,crm-fondo,FCD-2026-103,2026-11-23T14:00:00-05:00,100,,,,\n"
        "fondo-comercio-demo,crm-fondo,FCD-2026-101,2026-11-23T14:00:00-05:00,100,,,,\n",
        encoding="utf-8",
    )

    command = ["demo", "seed", "--city", "66001"]
    assert cli.main(command, settings) == 0
    assert "entregas.csv: corrected=1, delivered=4, review_required=1" in capsys.readouterr().out
    with connect(settings.sqlite_path) as db:
        states = dict(db.execute("""
            SELECT sr.external_id, s.status
            FROM source_record AS sr JOIN support AS s ON s.id = sr.support_id
        """))
        assert states["FCD-2026-101"] == "approved"
        assert states["MUN-PEI-0001"] == "delivered"
        assert db.execute("""
            SELECT sr.external_id, da.resolution, da.resolved_by
            FROM duplicate_alert AS da JOIN source_record AS sr ON sr.support_id = da.support_id
            ORDER BY sr.external_id
        """).fetchall() == [
            ("FCD-2026-101", None, None),
            ("MUN-PEI-0001", "Revisión municipal", "demo-seed"),
        ]
        before = list(db.iterdump())

    assert cli.main(command, settings) == 0
    assert "entregas.csv: review_required=1, unchanged=5" in capsys.readouterr().out
    with connect(settings.sqlite_path) as db:
        assert list(db.iterdump()) == before

    assert cli.main(["analytics", "refresh"], settings) == 0
    with TestClient(create_app(settings)) as client:
        response = client.get("/v1/public/summary")
        assert response.status_code == 200
        assert response.json()["cells"] == [{
            "municipality": "66001", "period": "2026-11", "support_type": "bono",
            "count": 5, "amount_cop": 525,
        }]


def test_observatory_fixtures_match_public_summary(settings):
    directory = cli.FIXTURES_DIR / "pereira"
    expected_rows = cli.read_csv(directory / "celdas-esperadas.csv")

    command = ["demo", "seed", "--city", "66001"]
    assert cli.main(command, settings) == 0
    with connect(settings.sqlite_path) as db:
        before = list(db.iterdump())
    assert cli.main(command, settings) == 0
    with connect(settings.sqlite_path) as db:
        assert list(db.iterdump()) == before

    assert cli.main(["analytics", "refresh"], settings) == 0
    with connect(settings.sqlite_path) as db:
        assert set(db.execute("""
            SELECT municipality, period, support_type, count, merchant_count, amount_cop
            FROM public_summary_cell
        """)) == {
            (row["municipality"], row["period"], row["support_type"], int(row["count"]),
             int(row["merchant_count"]), int(row["amount_cop"]))
            for row in expected_rows
        }
    expected = [{
        "municipality": row["municipality"], "period": row["period"], "support_type": row["support_type"],
        "count": int(row["count"]), "amount_cop": int(row["amount_cop"]),
    } for row in expected_rows if row["published"] == "true"]
    with TestClient(create_app(settings)) as client:
        response = client.get("/v1/public/summary")
        assert response.status_code == 200
        assert response.json()["cells"] == expected


def test_three_city_demo_reconciles_deliveries_and_public_cells(settings, capsys):
    cities = (("66001", "pereira"), ("76001", "cali"), ("17001", "manizales"))
    expected_cells = []
    results_by_city = {}
    for city, directory in cities:
        fixtures = cli.FIXTURES_DIR / directory
        expected_cells.extend(cli.read_csv(fixtures / "celdas-esperadas.csv"))
        results_by_city[city] = cli.read_csv(fixtures / "resultados-esperados.csv")

    def seed(city, phase):
        assert cli.main(["demo", "seed", "--city", city], settings) == 0
        output = capsys.readouterr().out
        for source in cli.SOURCES:
            counts = Counter(
                row[phase] for row in results_by_city[city] if row["source_file"] == source
            )
            totals = ", ".join(f"{status}={counts[status]}" for status in sorted(counts))
            assert f"{source}: {totals}" in output.splitlines()

    seed("66001", "first_import")
    seed("76001", "first_import")
    seed("17001", "first_import")

    with connect(settings.sqlite_path) as db:
        assert db.execute("""
            SELECT target.external_id, candidate.external_id, a.reason_code, a.resolution
            FROM duplicate_alert AS a
            JOIN source_record AS target ON target.support_id = a.support_id
            JOIN source_record AS candidate ON candidate.support_id = a.candidate_id
            WHERE target.external_id IN ('MUN-CAL-0001', 'MUN-MAN-0001')
            ORDER BY target.external_id
        """).fetchall() == [
            ("MUN-CAL-0001", "MUN-MAN-0001", "possible_duplicate", None),
            ("MUN-MAN-0001", "MUN-CAL-0001", "possible_duplicate", None),
        ]
        assert db.execute("""
            SELECT sr.external_id, s.status, COUNT(a.id)
            FROM source_record AS sr
            JOIN support AS s ON s.id = sr.support_id
            LEFT JOIN duplicate_alert AS a ON a.support_id = s.id
            WHERE sr.external_id IN ('FON-CAL-0001', 'MUN-MAN-0001')
            GROUP BY sr.external_id, s.status ORDER BY sr.external_id
        """).fetchall() == [
            ("FON-CAL-0001", "delivered", 0),
            ("MUN-MAN-0001", "registered", 1),
        ]
        assert db.execute("""
            SELECT s.municipality, COUNT(*)
            FROM support_event AS e JOIN support AS s ON s.id = e.support_id
            WHERE e.type = 'delivered' GROUP BY s.municipality ORDER BY s.municipality
        """).fetchall() == [("17001", 7), ("66001", 13), ("76001", 7)]
        events_before = db.execute("SELECT * FROM support_event ORDER BY id").fetchall()
        alerts_before = db.execute("SELECT * FROM duplicate_alert ORDER BY id").fetchall()
        assert len(alerts_before) == 6

    for _ in range(2):
        for city, _ in cities:
            seed(city, "repeat_import")
        with connect(settings.sqlite_path) as db:
            assert db.execute("SELECT * FROM duplicate_alert ORDER BY id").fetchall() == alerts_before
            assert db.execute("SELECT * FROM support_event ORDER BY id").fetchall() == events_before

    assert cli.main(["analytics", "refresh"], settings) == 0
    with connect(settings.sqlite_path) as db:
        assert db.execute("SELECT * FROM support_event ORDER BY id").fetchall() == events_before
        assert set(db.execute("""
            SELECT municipality, period, support_type, count, merchant_count, amount_cop
            FROM public_summary_cell
        """)) == {
            (row["municipality"], row["period"], row["support_type"], int(row["count"]),
             int(row["merchant_count"]), int(row["amount_cop"]))
            for row in expected_cells
        }

    with TestClient(create_app(settings)) as client:
        for city, _ in cities:
            response = client.get("/v1/public/summary", params={"municipality": city})
            assert response.status_code == 200
            assert response.json()["cells"] == [
                {"municipality": city, "period": row["period"], "support_type": row["support_type"],
                 "count": int(row["count"]), "amount_cop": int(row["amount_cop"])}
                for row in expected_cells if row["municipality"] == city and row["published"] == "true"
            ]

    # Probe the delivery gate in a transaction that rolls back on close.
    engine = cli.create_database_engine(settings)
    try:
        with engine.connect() as connection:
            assert cli.seed_delivery(connection, {
                "organization_id": "alcaldia-manizales",
                "system": "piloto-municipal",
                "external_id": "MUN-MAN-0001",
                "delivered_at": "2026-11-20T10:00:00-05:00",
                "amount_cop": "150000",
            }, cli.pilot_duplicate_review(settings), "17001") == "review_required"
    finally:
        engine.dispose()
