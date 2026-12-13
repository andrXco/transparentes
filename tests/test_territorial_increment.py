import json
from unittest.mock import patch

import pytest
import requests
from fastapi.testclient import TestClient

from services.map_api import map_api as api


@pytest.fixture
def client():
    for cache in (api.metadata_cache, api.metric_cache, api.feature_cache):
        cache.clear()
    with patch.object(api.requests, "post", side_effect=AssertionError("No remote access")):
        with TestClient(api.app) as c:
            yield c


def catalog(role="damage"):
    return [
        {
            "layer_role": role,
            "snapshot_id": "d1",
            "product_id": "p1",
            "observed_at": "2026-08-11",
            "source_url": "https://example.invalid",
        }
    ]


def observation(i, category="Destroyed"):
    return dict(
        feature_id=str(i),
        product_id="p1",
        snapshot_id="d1",
        observed_at="2026-08-11",
        source_url="https://example.invalid",
        damage_category=category,
        geometry_geojson=json.dumps({"type": "Point", "coordinates": [i, 1]}),
    )


def test_disaster_paging_categories_and_cache(client):
    rows = [
        observation(i, c)
        for i, c in enumerate(["Destroyed"] * 76 + ["Damaged"] * 85 + ["Possibly damaged"] * 21)
    ]
    with patch.object(api, "select", side_effect=[catalog(), rows]) as query:
        result = client.get("/api/v1/map/damage?limit=76").json()
        assert result["total_matching"] == 182 and result["next_offset"] == 76
        assert len(result["features"]) == 76
        assert all(f["properties"]["damage_category"] == "Destroyed" for f in result["features"])
        rest = client.get("/api/v1/map/damage?offset=76&limit=106")
        assert rest.headers["content-encoding"] == "gzip"
        assert rest.headers["cache-control"] == "private, max-age=300"
        assert rest.json()["next_offset"] is None
        assert query.call_count == 2


@pytest.mark.parametrize(
    "role,count", [("transportation", 24), ("road_barrier", 11), ("area_of_interest", 1)]
)
def test_roles(client, role, count):
    with patch.object(
        api, "select", side_effect=[catalog(role), [observation(i, "") for i in range(count)]]
    ):
        response = client.get("/api/v1/map/damage", params={"role": role})
        assert response.json()["total_matching"] == count
        assert response.json()["features"][0]["properties"]["damage_category"] is None


def test_real_line_intersection_and_bbox(client):
    row = observation(0)
    row["geometry_geojson"] = json.dumps({"type": "LineString", "coordinates": [[0, 0], [10, 10]]})
    with patch.object(api, "select", side_effect=[catalog("transportation"), [row]]):
        assert (
            client.get("/api/v1/map/damage?role=transportation&bbox=0,8,2,10").json()["total_matching"]
            == 0
        )
        assert (
            client.get("/api/v1/map/damage?role=transportation&bbox=0,0,2,2").json()["total_matching"]
            == 1
        )
        assert client.get("/api/v1/map/damage?role=transportation&bbox=nan,0,2,2").status_code == 422


@pytest.mark.parametrize(
    "rows,releases,status",
    [
        ([], [], "crosswalk_unavailable"),
        ([], [{"match_status": "unmatched", "observations": 36}], "no_observations"),
        ([{"destroyed": 46}], [{"match_status": "matched", "observations": 176}], "observed"),
    ],
)
def test_zone_states(client, rows, releases, status):
    with patch.object(
        api, "select", side_effect=[[{"snapshot_id": "z"}], [{"feature_id": "01"}], releases, rows]
    ):
        r = client.get("/api/v1/zones/01/impact").json()
        assert r["status"] == status and r["assessment_coverage"] == "unknown"
        assert r["observations"] == rows
        assert "population" not in r


def test_unknown_zone(client):
    with patch.object(api, "select", side_effect=[[{"snapshot_id": "z"}], []]):
        assert client.get("/api/v1/zones/missing/impact").status_code == 404


def test_municipal_sources_and_resolution(client):
    with patch.object(
        api,
        "select",
        side_effect=[
            [{"snapshot_id": "r", "records": 1}],
            [{"value": 110931, "period": "2026-12-12", "source": "RUD_CONSOLIDATED"}],
        ],
    ) as q:
        r = client.get("/api/v1/municipalities/66001/impact").json()
        assert r["records"][0]["value"] == 110931 and r["next_offset"] is None
        assert "territory_level='municipality'" in q.call_args.args[0]
        assert q.call_args.kwargs["s"] == "RUD_CONSOLIDATED"
    with patch.object(
        api,
        "select",
        side_effect=[[{"snapshot_id": "c", "records": 1}], [{"value": 22778, "period": "2024"}]],
    ):
        r = client.get("/api/v1/municipalities/66001/impact?source=DANE_CENU").json()
        assert r["records"][0]["period"] == "2024"
    assert client.get("/api/v1/municipalities/66001/impact?source=DANE_GEIH").status_code == 422


def test_snapshots_never_summed(client):
    with patch.object(
        api,
        "select",
        return_value=[{"snapshot_id": "a", "records": 1}, {"snapshot_id": "b", "records": 1}],
    ):
        assert client.get("/api/v1/municipalities/66001/impact").status_code == 409


def test_timeout_is_retryable(client):
    with patch.dict(
        "os.environ",
        {
            "CLICKHOUSE_HOST": "example.invalid",
            "CLICKHOUSE_USERNAME": "reader",
            "CLICKHOUSE_PASSWORD": "test",
        },
    ):
        with patch.object(api.requests, "post", side_effect=requests.Timeout()):
            r = client.get("/health")
            assert r.status_code == 503 and r.headers["retry-after"] == "5"


def test_crosswalk_dry_validation_retains_unmatched():
    import importlib.util
    from pathlib import Path

    spec = importlib.util.spec_from_file_location(
        "persist_crosswalk", Path("scripts/analytics/persist_crosswalk.py")
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    rows = []
    for (role, layer, status), count in module.EXPECTED.items():
        for i in range(count):
            rows.append(
                dict(
                    municipality_code="66001",
                    method_version=module.METHOD,
                    disaster_snapshot_id=module.DAMAGE if role == "damage" else module.BARRIER,
                    observation_id=str(i) + status,
                    observation_role=role,
                    damage_category="Damaged" if role == "damage" else "",
                    zone_snapshot_id=module.BLOCK if layer == "census_block" else module.BARRIO,
                    zone_layer=layer,
                    zone_ids=["zone"] if status == "matched" else [],
                    match_status=status,
                )
            )
    result = module.validate(rows)
    assert len(result) == 386
    assert sum(r["match_status"] == "unmatched" for r in result.values()) == 36
    assert sum(r["match_status"] == "matched" for r in result.values()) == 350


def test_municipal_source_discovery(client):
    with patch.object(
        api, "select", return_value=[{"source": "DANE_CENU", "snapshot_id": "c", "records": 1}]
    ) as q:
        r = client.get("/api/v1/municipalities/76001/sources").json()
        assert r["base_map_available"] is False
        assert r["sources"][0]["snapshot_id"] == "c"
        assert q.call_args.kwargs["m"] == "76001"
    assert client.get("/api/v1/municipalities/99999/sources").status_code == 404
