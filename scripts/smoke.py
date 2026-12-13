from fastapi.testclient import TestClient

from app.main import app

with TestClient(app) as client:
    for path in ("/healthz","/api/v1/summary","/api/v1/catalog","/api/v1/cases?city=76001",
                 "/api/v1/recovery","/api/v1/deliveries?city=76001","/openapi.json"):
        r=client.get(path)
        r.raise_for_status()
        print(path, r.status_code, r.headers.get("content-length"), flush=True)
