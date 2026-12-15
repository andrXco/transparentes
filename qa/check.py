"""Local synthetic checks. Never print response bodies, tokens or raw logs."""
import json
import os
import sys
import time
import unittest
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

import requests
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

BASE = "http://api:8000"
ADMIN = os.environ["QA_TOKEN"]
STATE = Path("/state/session")
KEY = Path("/state/signing")
DOC = "DEMO-QA-83"
IMPORTED = "DEMO-PEREIRA-01"
IDENTITY = {"country": "CO", "document_type": "CC", "document_number": DOC}
private = [DOC, IMPORTED, ADMIN]


def call(path, token=None, status=200, method="GET", **kwargs):
    headers = {"Authorization": "Bearer " + token} if token else {}
    r = requests.request(method, BASE + path, headers=headers, timeout=15, **kwargs)
    if r.status_code != status:
        raise AssertionError(f"{method} {path.split('/')[2]} expected {status}, got {r.status_code}")
    if r.headers.get("content-type") == "application/pdf":
        return r.content
    assert not any(value in r.text for value in private)
    return r.json()


def post(path, token=None, body=None, status=201):
    return call(path, token, status, "POST", json=body)


def browser(cells):
    from selenium import webdriver
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support.ui import Select, WebDriverWait

    grid = "http://chrome:4444"
    for _ in range(60):
        try:
            if requests.get(grid + "/status", timeout=2).json()["value"]["ready"]:
                break
        except requests.RequestException:
            pass
        time.sleep(1)
    options = webdriver.ChromeOptions()
    options.add_argument("--headless=new")
    options.add_argument("--window-size=1400,1000")
    with webdriver.Remote(command_executor=grid, options=options) as driver:
        wait = WebDriverWait(driver, 25)
        driver.get(BASE)
        total = sum(c["amount_cop"] for c in cells)
        def visible(amount):
            return str(amount) in driver.find_element(By.TAG_NAME, "body").text.replace(".", "").replace(",", "")
        wait.until(lambda d: d.find_elements(By.CLASS_NAME, "impact-stats") and visible(total))
        driver.find_element(By.XPATH, "//button[contains(.,'Ver observatorio')]").click()
        wait.until(lambda d: len(d.find_elements(By.TAG_NAME, "select")) >= 3)
        Select(driver.find_element(By.TAG_NAME, "select")).select_by_value("66001")
        driver.find_element(By.XPATH, "//button[contains(.,'Aplicar filtros')]").click()
        subtotal = sum(c["amount_cop"] for c in cells if c["municipality"] == "66001")
        assert 0 < subtotal < total
        wait.until(lambda d: visible(subtotal))
        print("Chrome", driver.capabilities["browserVersion"], "01, 05 OK", total, subtotal)


class PendingScreens(unittest.TestCase):
    @unittest.skip("#78 merchant screens not integrated")
    def test_merchant(self): pass

    @unittest.skip("#79 institutional screens not integrated")
    def test_institution(self): pass

    @unittest.skip("#80 report form not integrated")
    def test_report(self): pass


def run():
    page = requests.get(BASE, timeout=10)
    page.raise_for_status()
    headers = page.headers
    assert headers["X-Frame-Options"] == "DENY"
    assert headers["X-Content-Type-Options"] == "nosniff"
    assert headers["Referrer-Policy"] == "no-referrer"
    csp = headers["Content-Security-Policy"]
    for rule in ("script-src 'self'", "connect-src 'self'", "frame-ancestors 'none'"):
        assert rule in csp.split("; ")
    summary = call("/v1/public/summary")
    assert summary["simulated"] and len({c["municipality"] for c in summary["cells"]}) == 3
    for cell in summary["cells"]:
        assert set(cell) == {"municipality", "period", "support_type", "count", "amount_cop"}
    browser(summary["cells"])
    unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(PendingScreens))
    receipt = post("/v1/reports", body={"category": "seguimiento", "description": "QA ficticio",
                                         "municipality": "66001"})["receipt_id"]
    assert receipt in [r["receipt_id"] for r in call("/v1/reports", ADMIN)]
    case = sys.stdin.read().strip()
    proof = post(f"/v1/supports/{case}/merchant-claim", ADMIN)["code"]
    identity = dict(IDENTITY, document_number=IMPORTED)
    imported = post("/v1/merchants/claim", body=dict(identity, case_id=case, code=proof))["access_token"]
    private.extend([proof, imported])
    assert post(f"/v1/me/supports/{case}/lookup", imported, identity, 200)["status"] == "delivered"
    token = post("/v1/merchants", body=IDENTITY)["access_token"]
    private.append(token)
    request = {"municipality": "66001", "support_type": "insumos"}
    first = post("/v1/me/supports", token, request)
    assert first["status"] == "registered"
    own = "/v1/me/supports/" + first["case_id"]
    assert call(own, token)["case_id"] == first["case_id"]
    assert call(own, status=401) == call(own, ADMIN, 401)
    assert call(own, imported, 404) == call("/v1/me/supports/" + str(uuid4()), imported, 404)
    post("/v1/me/supports", token, request)
    items = call("/v1/supports", ADMIN)["items"]
    sid = next(item["id"] for item in items if item["case_id"] == first["case_id"])
    route = "/v1/supports/" + sid
    def event(kind, status=201, **extra):
        return post(route + "/events", ADMIN, dict(type=kind,
                    occurred_at=datetime.now(timezone.utc).isoformat(), **extra), status)
    event("review_started")
    event("approved")
    event("delivered", 409, amount_cop=100)
    alert, = post(route + "/duplicate-check", ADMIN, status=200)["alerts"]
    resolution = route + "/duplicate-alerts/" + alert["alert_id"] + "/resolution"
    assert post(resolution, ADMIN, {"reason": "QA compatible"}, 200)["status"] == "clear"
    delivery = event("delivered", amount_cop=100)
    upload = route + "/events/" + delivery["id"] + "/evidence"
    data = b"%PDF-1.7\n% DEMO\n%%EOF\n".ljust(5 * 1024 * 1024, b" ")
    def attach(payload, status):
        return call(upload, ADMIN, status, "POST", files={"file": ("demo.pdf", payload, "application/pdf")})
    attach(data + b" ", 413)
    evidence = attach(data, 201)
    assert evidence["sha256"] == sha256(data).hexdigest()
    download = upload + "/" + evidence["evidence_id"]
    assert call(download, ADMIN) == data
    STATE.write_text(json.dumps(dict(case=first["case_id"], token=token, secrets=private,
                                     download=download, digest=evidence["sha256"], receipt=receipt)))
    print("API, D5, D1, CSP, authorization, evidence OK")


def prepare_load():
    state = json.loads(STATE.read_text())
    state["deliveries"] = []
    for i in range(20):
        document = f"DEMO-LOAD-{i:03}"
        registration = post("/v1/merchants", body=dict(IDENTITY, document_number=document))
        state["secrets"].extend([document, registration["access_token"]])
        created = post("/v1/supports", ADMIN, {
            "merchant_id": registration["merchant_id"], "program_id": "reactivacion-pereira",
            "municipality": "66001", "support_type": "bono",
            "source": {"organization_id": "alcaldia-pereira", "system": "demo", "external_id": f"load-{i}"},
            "occurred_at": datetime.now(timezone.utc).isoformat(),
        })
        route = "/v1/supports/" + created["id"] + "/events"
        for stage in ("review_started", "approved"):
            post(route, ADMIN, {"type": stage, "occurred_at": datetime.now(timezone.utc).isoformat()})
        state["deliveries"].append(route)
    STATE.write_text(json.dumps(state))


def main(mode):
    if mode == "key":
        key = Ed25519PrivateKey.generate()
        KEY.write_bytes(key.private_bytes_raw())
        print(key.public_key().public_bytes_raw().hex())
    elif mode == "sign":
        key = Ed25519PrivateKey.from_private_bytes(KEY.read_bytes())
        sys.stdout.buffer.write(key.sign(sys.stdin.buffer.read()))
    elif mode == "run":
        run()
    elif mode == "prepare":
        prepare_load()
    elif mode == "restart":
        state = json.loads(STATE.read_text())
        assert call("/v1/me/supports/" + state["case"], state["token"])["status"] == "delivered"
        assert sha256(call(state["download"], ADMIN)).hexdigest() == state["digest"]
        assert state["receipt"] in [r["receipt_id"] for r in call("/v1/reports", ADMIN)]
        print("Database and evidence persisted")
    elif mode == "logs":
        logs = sys.stdin.read()
        markers = json.loads(STATE.read_text())["secrets"]
        assert "/v1/public/summary" in logs, f"missing request logs ({len(logs)} bytes)"
        assert "/v1/reports" not in logs
        assert not any(s in logs for s in markers), "synthetic marker found in API logs"
        print("No synthetic identity or token markers in API logs")


if __name__ == "__main__":
    main(sys.argv[1])
