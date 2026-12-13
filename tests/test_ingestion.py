"""Exercises for the relocated CLIs. All inputs are bounded synthetic fixtures."""

import json
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

from scripts.ingestion import ingest, ingest_disaster, ingest_extra


@pytest.mark.parametrize("module", [ingest, ingest_extra, ingest_disaster])
def test_direct_cli_imports_from_another_directory(module, tmp_path):
    completed = subprocess.run(
        [sys.executable, "-B", str(Path(module.__file__).resolve()), "--help"],
        cwd=tmp_path,
        check=True,
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert "--dry-run" in completed.stdout


def dry_run(module, args, monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", [module.__name__, *args, "--dry-run"])
    with (
        patch.object(module, "load", side_effect=AssertionError("No database writes during dry run")),
        patch.object(ingest.requests, "get", side_effect=AssertionError("Expected local sources")),
    ):
        module.main()
    return capsys.readouterr().out


@pytest.mark.parametrize("extension", ["csv", "json", "xlsx"])
def test_municipal_filter_for_public_aggregates(extension, tmp_path, monkeypatch, capsys):
    path = tmp_path / f"sample.{extension}"
    options = []
    if extension == "csv":
        path.write_text("city,count\n66001,1\n76001,2\n")
    elif extension == "json":
        records = [{"city": "66001", "count": 1}, {"city": "76001", "count": 2}]
        path.write_text(json.dumps({"data": records}))
        options = ["--json-path", "data"]
    else:
        workbook = pytest.importorskip("openpyxl").Workbook()
        sheet = workbook.active
        sheet.append(["city", "count"])
        sheet.append([66001, 1])
        sheet.append([76001, 2])
        workbook.save(path)
        options = ["--sheet", sheet.title]
    args = [
        str(path),
        "--dataset",
        "sample",
        "--source-url",
        "https://example.invalid",
        "--municipality-field",
        "city",
        *options,
    ]
    report = dry_run(ingest_extra, args, monkeypatch, capsys)
    assert "Read 2; prepared 1;" in report
    assert "66001" in report and "76001" not in report


def test_geographic_and_disaster_inputs_are_local(tmp_path, monkeypatch, capsys):
    pytest.importorskip("geopandas")
    pytest.importorskip("pyogrio")
    pytest.importorskip("pyproj")
    path = tmp_path / "aoi.geojson"
    ring = [[-75.71, 4.8], [-75.7, 4.8], [-75.7, 4.81], [-75.71, 4.8]]
    feature = {
        "type": "Feature",
        "properties": {"block_id": "66001000001"},
        "geometry": {"type": "Polygon", "coordinates": [ring]},
    }
    path.write_text(json.dumps({"type": "FeatureCollection", "features": [feature]}))
    block_args = ["--mgn", str(path), "--code-field", "block_id"]
    report = dry_run(ingest, block_args, monkeypatch, capsys)
    assert "Prepared 1 rows for source_geometries_v1" in report
    disaster_args = [
        str(path),
        "--role",
        "assessment_extent",
        "--product-id",
        "EMSR916_AOI02_TEST",
        "--observed-at",
        "2026-08-11T00:00:00Z",
        "--id-field",
        "block_id",
    ]
    report = dry_run(ingest_disaster, disaster_args, monkeypatch, capsys)
    assert "Prepared 1 assessment_extent features" in report
