"""Local map contract tests. No ClickHouse client or live connection is needed."""

import json
import os
import unittest
from unittest.mock import Mock, patch

from fastapi.testclient import TestClient

from services.map_api import map_api


def block(n):
    return {
        "feature_id": f"{n:03d}",
        "name": f"Test {n}",
        "comuna_code": "01",
        "census_comuna_code": "02",
        "census_comuna_name": "CENTRO",
        "geometry_geojson": json.dumps({"type": "Point", "coordinates": [n, 1]}),
        "reference_period": "2018",
        "source_url": "https://example.invalid",
        "internet_yes": 80,
        "internet_no": 20,
    }


class GeographicContract(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(map_api.app)
        self.addCleanup(self.client.close)
        for cache in (map_api.metadata_cache, map_api.feature_cache, map_api.metric_cache):
            cache.clear()
            self.addCleanup(cache.clear)
        self.http = patch.object(
            map_api.requests, "post", side_effect=AssertionError("No external HTTP")
        )
        self.http.start()
        self.addCleanup(self.http.stop)

    def test_read_only_contract(self):
        paths = self.client.get("/openapi.json").json()["paths"]
        self.assertEqual(
            set(paths),
            {
                "/api/v1/municipalities/{code}/sources",
                "/api/v1/disaster/layers",
                "/api/v1/map/damage",
                "/api/v1/zones/{zone_id}/impact",
                "/api/v1/municipalities/{code}/impact",
                "/health",
                "/health/live",
                "/api/v1/territories",
                "/api/v1/layers",
                "/api/v1/map/features",
                "/api/v1/zones/{zone_id}/metrics",
            },
        )
        self.assertTrue(all(set(methods) == {"get"} for methods in paths.values()))
        self.assertEqual(self.client.get("/api/v1/territories").json()[0]["municipality_code"], "66001")
        self.assertEqual(self.client.post("/api/v1/map/features").status_code, 405)

    @patch.object(map_api, "select")
    def test_health_and_liveness_are_distinct(self, query):
        self.assertEqual(self.client.get("/health/live").headers["cache-control"], "no-store")
        query.assert_not_called()
        self.assertEqual(
            self.client.get("/health").json(), {"status": "ok", "database_access": "read_only"}
        )
        query.assert_called_once_with("SELECT 1 AS ok")

    @patch.dict(
        os.environ, {"CLICKHOUSE_HOST": "", "CLICKHOUSE_USERNAME": "", "CLICKHOUSE_PASSWORD": ""}
    )
    def test_missing_configuration(self):
        self.assertEqual(self.client.get("/health/live").status_code, 200)
        self.assertEqual(self.client.get("/health").status_code, 503)

    @patch.dict(
        os.environ,
        {
            "CLICKHOUSE_HOST": "example.invalid",
            "CLICKHOUSE_PORT": "8443",
            "CLICKHOUSE_USERNAME": "fake",
            "CLICKHOUSE_PASSWORD": "fake",
        },
    )
    def test_reader_uses_bound_parameters(self):
        with patch.object(map_api.requests, "post") as post:
            post.return_value.json.return_value = {"data": []}
            result = self.client.get("/api/v1/layers")
        self.assertEqual(result.json()["geographic_layers"], [])
        self.assertEqual(post.call_args.kwargs["params"], {"readonly": 1, "param_m": "66001"})
        self.assertIn(b"{m:String}", post.call_args.kwargs["data"])

    @patch.object(map_api, "select")
    def test_multiple_snapshots_require_a_choice(self, query):
        query.return_value = [{"snapshot_id": "one"}, {"snapshot_id": "two"}]
        base = "/api/v1/map/features"
        self.assertEqual(self.client.get(base).status_code, 409)
        self.assertEqual(self.client.get(base + "?snapshot_id=other").status_code, 404)
        self.assertEqual(self.client.get(base + "?snapshot_id=one&bbox=1,2,0,0").status_code, 422)
        self.assertEqual(query.call_count, 1)

    @patch.object(map_api, "select")
    def test_filter_before_paging_and_reuse_index(self, query):
        query.side_effect = [[{"snapshot_id": "a"}], [block(i) for i in range(20)]]
        endpoint = "/api/v1/map/features"
        params = {"bbox": "3,0,5,2", "limit": 2}
        first = self.client.get(endpoint, params=params).json()
        self.assertEqual(first["total_matching"], 3)
        self.assertEqual([row["id"] for row in first["features"]], ["003", "004"])
        self.assertEqual(first["features"][0]["properties"]["internet_exclusion_pct"], 20)
        second = self.client.get(endpoint, params={**params, "offset": first["next_offset"]}).json()
        self.assertEqual([row["id"] for row in second["features"]], ["005"])
        self.assertIsNone(second["next_offset"])
        all_rows = self.client.get(endpoint, headers={"accept-encoding": "gzip"})
        self.assertEqual(all_rows.headers["content-encoding"], "gzip")
        self.assertEqual(len(all_rows.json()["features"]), 20)
        self.assertEqual(query.call_count, 2)

    @patch.object(map_api, "select")
    def test_pilot_guard_is_not_a_silent_truncation(self, query):
        query.side_effect = [[{"snapshot_id": "s"}], [None] * 10_001, [block(1)]]
        response = self.client.get("/api/v1/map/features")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertEqual(self.client.get("/api/v1/map/features").json()["total_matching"], 1)

    @patch.object(map_api, "select")
    def test_barrio_does_not_expose_census_attributes(self, query):
        query.side_effect = [[{"snapshot_id": "b"}], [block(2)]]
        item = self.client.get("/api/v1/map/features?layer=barrio").json()["features"][0]
        self.assertEqual(item["properties"]["comuna_code"], "01")
        self.assertNotIn("internet_exclusion_pct", item["properties"])
        self.assertNotIn("attributes_json", item["properties"])

    @patch.object(map_api.time, "monotonic")
    def test_lru_and_expiry(self, clock):
        clock.return_value = 0
        cached = map_api.BoundedCache(2, 10)
        load = Mock(side_effect=[1, 2, 3, 4, 5])
        self.assertEqual([cached.get(k, load) for k in "abacb"], [1, 2, 1, 3, 4])
        clock.return_value = 10
        self.assertEqual(cached.get("b", load), 5)
