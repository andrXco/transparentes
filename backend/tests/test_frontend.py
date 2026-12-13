import pytest
from fastapi.testclient import TestClient

from app.frontend import CONTENT_SECURITY_POLICY
from app.main import create_app


@pytest.fixture
def bundle(tmp_path):
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text('<!doctype html><script type="module" src="/assets/app.js"></script>')
    (dist / "assets" / "app.js").write_text("console.log('traza')")
    (tmp_path / "secret.txt").write_text("outside the bundle")
    return dist


@pytest.fixture
def client(pilot, bundle):
    with TestClient(create_app(pilot.model_copy(update={"frontend_dist_path": bundle}))) as client:
        yield client


def test_bundle_and_client_routes_share_the_api_origin(client):
    home = client.get("/")
    assert home.status_code == 200 and "assets/app.js" in home.text
    assert client.get("/observatorio").text == home.text
    asset = client.get("/assets/app.js")
    assert asset.status_code == 200 and "traza" in asset.text
    assert client.get("/health").json() == {"status": "ok"}


@pytest.mark.parametrize("path", ["/v1/unknown", "/v1", "/health/extra", "/openapi.json/x"])
def test_fallback_never_answers_api_paths_with_the_bundle(client, path):
    response = client.get(path)
    assert response.status_code == 404
    assert response.json() == {"error": {"code": "not_found"}}


def test_files_outside_the_bundle_are_not_served(client):
    for path in ("/../secret.txt", "/%2e%2e/secret.txt", "/assets/../../secret.txt"):
        response = client.get(path)
        assert "outside the bundle" not in response.text


def test_strict_security_headers_cover_the_bundle_and_the_api(client):
    for path in ("/", "/assets/app.js", "/health", "/v1/public/summary"):
        headers = client.get(path).headers
        assert headers["content-security-policy"] == CONTENT_SECURITY_POLICY
        assert headers["x-content-type-options"] == "nosniff"
        assert headers["referrer-policy"] == "no-referrer"
    policy = dict(part.split(" ", 1) for part in CONTENT_SECURITY_POLICY.split("; "))
    assert policy["default-src"] == "'self'" and policy["connect-src"] == "'self'"
    assert policy["frame-ancestors"] == "'none'"
    assert "unsafe-inline" not in CONTENT_SECURITY_POLICY and "unsafe-eval" not in CONTENT_SECURITY_POLICY


def test_without_a_bundle_the_service_stays_api_only(pilot, tmp_path):
    settings = pilot.model_copy(update={"frontend_dist_path": tmp_path / "missing"})
    with TestClient(create_app(settings)) as client:
        assert client.get("/").status_code == 404
        assert client.get("/health").headers["content-security-policy"] == CONTENT_SECURITY_POLICY
