"""Exercise repository boundaries without a national extract or a remote service."""

import json
import sys
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import db
from scripts import cenu
from scripts.ingestion import ingest, ingest_disaster, ingest_extra

ROOT = Path(__file__).resolve().parents[1]


def test_local_app_can_seed_and_serve_both_synthetic_and_reference_data(tmp_path, monkeypatch):
    # Set before importing the ASGI entry point, even if a developer has a real DATABASE_URL.
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path}/test.sqlite")
    monkeypatch.setenv("MATCH_SECRET", "x" * 32)
    monkeypatch.setenv("OPERATOR_KEY", "test-only")
    from app.main import create_app

    with TestClient(create_app()) as client:
        assert client.get("/healthz").json()["status"] == "ok"
        assert client.get("/").status_code == 200
        baseline = client.get("/api/v1/baseline").json()
        assert baseline == json.loads(db.CENU_BASELINE.read_text(encoding="utf-8"))
        assert set(baseline["cities"]) == {"76001", "66001", "17001"}
        features = client.get("/api/v1/zones.geojson?city=66001").json()["features"]
        assert features and all(f["properties"]["synthetic"] for f in features)
        assert "/api/v1/map/features" not in client.get("/openapi.json").json()["paths"]
        assert client.get("/api/v1/cases?city=66001").status_code == 401
        assert (
            client.get(
                "/api/v1/cases?city=66001", headers={"Authorization": "Bearer test-only"}
            ).status_code
            == 200
        )


def test_processed_paths_and_versioned_cenu_output(tmp_path, monkeypatch):
    assert ingest.BASE == ROOT / "data/processed"
    assert db.CENU_BASELINE == ingest.BASE / "cenu-2024.json"
    raw = {
        "departments": [
            {
                "id": code[:2],
                "municipalities": [
                    {"id": code, "name": name, "economic_units_count": 1},
                ],
            }
            for code, name in cenu.CITIES.items()
        ]
    }
    src = tmp_path / "stub.json"
    src.write_text(json.dumps(raw))
    output = tmp_path / "processed/test.json"
    monkeypatch.setattr(sys, "argv", ["cenu", "--file", str(src), "--output", str(output)])
    cenu.main()
    assert json.loads(output.read_text())["resolution"] == "municipality"


def test_ingestion_dry_run_uses_canonical_local_source(tmp_path, monkeypatch, capsys):
    assert ingest_extra.load is ingest_disaster.load is ingest.load
    monkeypatch.setattr(ingest, "BASE", tmp_path)
    (tmp_path / "metrics.jsonl").write_text('{"source":"fixture","value":1}\n')
    monkeypatch.setattr(sys, "argv", ["ingest", "--metrics", "--dry-run"])
    with patch.object(ingest, "load", side_effect=AssertionError("A dry run cannot load")):
        ingest.main()
    assert "Prepared 1 rows for source_metrics_v1" in capsys.readouterr().out


def test_legacy_csv_and_json_imports():
    assert ingest_extra.code("5001.0") == "05001"
    assert ingest_extra.get_path({"data": [{"id": 42}]}, "data.0.id") == 42
    assert ingest_disaster.hash_rows([{"x": 2}, {"x": 1}]) == ingest.hash_rows([{"x": 1}, {"x": 2}])


def test_deployment_allowlists():
    service = ROOT / "services/map_api"
    run_files = {"Dockerfile", "requirements.txt", "map_api.py"}
    for name, expected in [
        (".dockerignore", run_files),
        (".gcloudignore", run_files | {".dockerignore"}),
    ]:
        rules = [r for r in (service / name).read_text().splitlines() if r and not r.startswith("#")]
        assert rules[0] == "*"
        assert set(rules[1:]) == {"!" + p for p in expected}
        assert all((service / f).is_file() and not (service / f).is_symlink() for f in expected)
    assert "COPY . " not in (service / "Dockerfile").read_text()
