"""Automated acceptance checks against the local synthetic build and offline PWA."""
import argparse
import os
import re
import shutil
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

SCREEN = Path(".local/screens")
BOOKMARK = "http://127.0.0.1:8000"


def start_browser(driver):
    executable = os.getenv("CHROMIUM_EXECUTABLE") or shutil.which("chromium") or shutil.which("brave-browser")
    return driver.chromium.launch(executable_path=executable, headless=True, args=["--disable-background-networking"])


def capture(page, name, full=True):
    page.evaluate("document.fonts.ready")
    page.screenshot(path=SCREEN / f"{name}.png", full_page=full, animations="disabled")
    width = page.evaluate("document.documentElement.scrollWidth")
    assert width <= page.viewport_size["width"], (name, width, page.viewport_size)


def run(url, basic=False):
    SCREEN.mkdir(parents=True,exist_ok=True)
    with sync_playwright() as driver:
        browser = start_browser(driver)
        print("Browser", browser.version, flush=True)
        context = browser.new_context(viewport={"width":1440,"height":1000}, locale="es-CO",
                                      timezone_id="America/Bogota", reduced_motion="reduce")
        page=context.new_page()
        page.set_default_timeout(7500)
        errors = []
        page.on("pageerror", lambda e: (errors.append(str(e)),print("page error",e, flush=True)))
        page.on("console",lambda m: print("browser",m.text[:220]) if m.type=="error" else None)
        page.goto(url,wait_until="networkidle")
        print(page.title(), page.locator("body").inner_text()[:180], flush=True)
        capture(page,"home")
        expect(page.locator("#geo")).to_be_visible()
        for width,height in [(1280,800),(1024,768),(860,940),(390,844),(320,740)]:
            page.set_viewport_size({"width":width,"height":height})
            capture(page,f"home-{width}")
        if basic:
            browser.close()
            return
        page.set_viewport_size({"width":390,"height":844})
        page.evaluate("navigator.serviceWorker.ready")
        page.reload(wait_until="networkidle")
        expect(page.locator(".zone-row")).to_have_count(5)
        for city in ("66001","17001","76001"):
            page.locator("#city").select_option(city)
            page.locator("#sector").select_option("food")
            expect(page.locator("#geo image")).to_have_attribute("href",f"/assets/{city}.svg")
            page.locator(".zone-row").first.click()
            expect(page.locator(".detail-amount")).to_be_visible()
            page.locator("[data-action=zoneMethod]").click()
            expect(page.locator("dialog")).to_contain_text("Lista municipal")
            page.keyboard.press("Escape")
            page.locator("[data-action=deselect]").click()
        print("✓ Cities and estimates",flush=True)
        page.locator("[data-action=verify]").first.click()
        dialog=page.locator("dialog")
        dialog.locator("[data-action=verifySample]").click()
        dialog.locator(".primary").click()
        expect(dialog).to_contain_text("Entrega confirmada")
        capture(page,"receipt-phone",False)
        page.keyboard.press("Escape")
        page.locator('nav [href="#casos"]').click()
        page.locator('.notice-bar [data-action=duplicateDemo]').click()
        capture(page,"duplicate-start",False)
        dialog.locator(".primary").click()
        dialog.locator("#submitClaim").click()
        expect(dialog).to_contain_text("Posible apoyo repetido")
        capture(page,"duplicate-phone",False)
        dialog.locator("[data-action=case]").click()
        expect(dialog).to_contain_text("Cruce por la misma pérdida")
        dialog.locator("[data-action=next]").click()
        dialog.locator('[type="checkbox"]').check()
        dialog.locator(".primary").click()
        expect(dialog).to_contain_text("Solicitud vinculada")
        page.keyboard.press("Escape")
        print("✓ Review and resolution",flush=True)
        page.locator('nav [href="#territorio"]').click()
        expect(page.locator('#geo')).to_be_visible()
        context.set_offline(True)
        page.reload(wait_until="domcontentloaded")
        expect(page.locator('#geo')).to_be_visible()
        expect(page.locator('#sync')).to_contain_text('Sin conexión')
        page.locator('.header-actions [data-action=register]').click()
        dialog.locator('[name=zone]').select_option(index=1)
        dialog.locator(".primary").click()
        dialog.locator("#submitClaim").click()
        expect(dialog).to_contain_text('Guardado en este dispositivo')
        capture(page,"offline-phone",False)
        page.keyboard.press("Escape")
        page.reload(wait_until="domcontentloaded")
        expect(page.locator('#sync')).to_contain_text('1 pendiente')
        context.set_offline(False)
        expect(page.locator('#sync')).to_contain_text('Ver códigos',timeout=15000)
        page.locator('#sync button').click()
        dialog.locator('[data-action=case]').first.click()
        expect(dialog).to_contain_text("Por verificar")
        capture(page,"evidence-phone",False)
        print("✓ Offline intake, reload and sync",flush=True)
        for expected in ['Verificado en campo','Reservado','Por confirmar','Entrega verificada','Seguimientos (1)']:
            dialog.locator('[data-action=next]').click()
            dialog.locator('[type=checkbox]').check()
            dialog.locator(".primary").click()
            expect(dialog).to_contain_text(expected)
        dialog.locator('[data-action=receipt]').click()
        expect(dialog).to_contain_text('Entrega confirmada')
        receipt=dialog.locator('.proof-code .mono').inner_text()
        print("✓ Delivery, receipt and follow-up",receipt,flush=True)
        page.keyboard.press("Escape")
        page.locator('nav [href="#entregas"]').click()
        page.locator('#deliverySearch').fill(receipt)
        expect(page.locator('.list-table tbody tr')).to_have_count(1)
        with page.expect_download() as download:
            page.locator('[data-action=exportDeliveries]').click()
        assert receipt in download.value.path().read_text()
        page.locator('#deliverySearch').clear()
        capture(page,"ledger-phone",False)
        page.locator('nav [href="#impacto"]').click()
        page.locator('[data-action=period][data-id="90"]').click()
        expect(page.locator("#impact")).to_contain_text("90 días")
        capture(page,"impact-phone")
        page.set_viewport_size({"width":1440,"height":1000})
        capture(page,"impact")
        page.locator('nav [href="#casos"]').click()
        expect(page.locator(".list-table")).to_be_visible()
        capture(page,"cases",False)
        page.locator('[data-action=planner]').click()
        expect(dialog).to_contain_text("Casos sugeridos")
        capture(page,"plan",False)
        print("✓ Ledger, CSV, recovery and budget simulation",flush=True)
        assert not errors, errors
        browser.close()


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--url", default=BOOKMARK)
    parser.add_argument("--basic",action="store_true")
    args=parser.parse_args()
    run(args.url,args.basic)
