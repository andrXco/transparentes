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
