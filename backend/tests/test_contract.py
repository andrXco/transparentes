from pathlib import Path

from fastapi.testclient import TestClient
from openapi_spec_validator import validate
from openapi_spec_validator.readers import read_from_filename

from app.main import create_app

CONTRACT = Path(__file__).resolve().parents[2] / "docs" / "arquitectura" / "openapi.yaml"
HTTP_METHODS = {"get", "post", "put", "patch", "delete", "head", "options", "trace"}


def test_openapi_contract_and_served_operations():
    contract, base_uri = read_from_filename(str(CONTRACT))
    validate(contract, base_uri=base_uri)
    served = create_app().openapi()

    assert "/health" in served["paths"]
    for path, methods in served["paths"].items():
        for method in methods.keys() & HTTP_METHODS:
            actual = methods[method]
            expected = contract["paths"][path][method]
            assert actual["operationId"] == expected["operationId"]
            assert actual.get("security", []) == expected.get("security", [])
            assert set(actual["responses"]) == set(expected["responses"])


def test_local_health_and_openapi_endpoints(pilot):
    with TestClient(create_app(pilot)) as client:
        health = client.get("/health")
        assert health.status_code == 200
        assert health.json() == {"status": "ok"}

        served = client.get("/openapi.json")
        assert served.status_code == 200
        assert served.json()["openapi"].startswith("3.")
        assert "/health" in served.json()["paths"]
