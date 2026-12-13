import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from services.map_api import map_api


class MapApiTest(unittest.TestCase):
    def setUp(self):
        for cache in (map_api.metadata_cache, map_api.feature_cache, map_api.metric_cache):
            cache.clear()
        self.client = TestClient(map_api.app)

    @patch.object(map_api, "select")
    def test_metrics(self, q):
        q.side_effect = [
            [{"snapshot_id": "s", "records": 1}],
            [
                {
                    "feature_id": "a",
                    "reference_period": "2018",
                    "source_url": "https://example.org",
                    "population": 100,
                    "internet_yes": 30,
                    "internet_no": 70,
                    "mixed_use_units": 2,
                }
            ],
        ]
        response = self.client.get("/api/v1/zones/a/metrics")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["metrics"][2]["value"], 70)

    @patch.object(map_api, "select")
    def test_features_bbox(self, q):
        q.side_effect = [
            [{"snapshot_id": "s", "records": 1}],
            [
                {
                    "feature_id": "a",
                    "name": "",
                    "comuna_code": "",
                    "census_comuna_code": "15",
                    "census_comuna_name": "EL OSO",
                    "geometry_geojson": '{"type":"Polygon","coordinates":[[[0,0],[1,0],[1,1],[0,1],[0,0]]]}',
                    "reference_period": "2018",
                    "source_url": "https://example.org",
                    "internet_yes": 0,
                    "internet_no": 0,
                }
            ],
        ]
        response = self.client.get("/api/v1/map/features?bbox=0,0,2,2")
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.json()["features"][0]["properties"]["internet_exclusion_pct"])
        second = self.client.get("/api/v1/map/features?bbox=3,3,4,4")
        self.assertEqual(second.json()["total_matching"], 0)
        self.assertEqual(q.call_count, 2)
        self.assertEqual(response.headers["cache-control"], "private, max-age=300")

    @patch.object(map_api, "select")
    def test_liveness_no_db(self, q):
        self.assertEqual(self.client.get("/health/live").status_code, 200)
        q.assert_not_called()

    def test_invalid_municipality(self):
        self.assertEqual(self.client.get("/api/v1/layers?municipality=17001").status_code, 404)


if __name__ == "__main__":
    unittest.main()
