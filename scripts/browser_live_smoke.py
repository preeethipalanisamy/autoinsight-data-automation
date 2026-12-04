"""Live Playwright smoke/responsive test for a running AutoInsight deployment.

Install optional browser dependencies with:
  pip install -e '.[browser]'
  playwright install chromium
Set AUTOINSIGHT_BASE_URL. Admin login is tested only when both admin env vars exist.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright


def main() -> int:
    base_url = os.getenv("AUTOINSIGHT_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
    email = os.getenv("AUTOINSIGHT_ADMIN_EMAIL", "")
    password = os.getenv("AUTOINSIGHT_ADMIN_PASSWORD", "")
    evidence = Path(os.getenv("AUTOINSIGHT_BROWSER_EVIDENCE_DIR", "evidence/live-browser"))
    evidence.mkdir(parents=True, exist_ok=True)
    results = {"base_url": base_url, "pages": {}, "responsive": {},
               "admin_login_tested": bool(email and password), "screenshots": []}

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1365, "height": 900}, device_scale_factor=1)
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("console", lambda message: errors.append(message.text) if message.type == "error" else None)

        for route, name in [("/", "marketplace"), ("/dashboard", "public_dashboard"), ("/admin", "admin")]:
            response = page.goto(base_url + route, wait_until="networkidle", timeout=90000)
            if response is None or response.status != 200:
                raise RuntimeError(f"{route} returned HTTP {response.status if response else 'no response'}")
            if name == "marketplace":
                page.wait_for_selector("#product-grid", timeout=20000)
                results["pages"][name] = {"http_status": response.status,
                    "product_cards": page.locator("#product-grid .product-card").count()}
            elif name == "public_dashboard":
                page.wait_for_selector("#public-source-description", timeout=20000)
                if page.locator("#admin-login-form").count():
                    raise RuntimeError("Public dashboard unexpectedly contains admin login form")
                page.wait_for_timeout(500)
                results["pages"][name] = {"http_status": response.status,
                    "single_synthetic_source": True,
                    "kpi_cards": page.locator("#public-kpi-grid .decision-kpi").count()}
            else:
                page.wait_for_selector("#admin-login-form", timeout=20000)
                results["pages"][name] = {"http_status": response.status, "login_form": True}
                if email and password:
                    page.locator('input[name="email"]').fill(email)
                    page.locator('input[name="password"]').fill(password)
                    page.locator("#admin-login-form button").click()
                    page.wait_for_selector("#dashboard-app:not(.hidden)", timeout=30000)
                    page.wait_for_selector("#scheduled-config-form", timeout=20000)
                    results["pages"][name]["authenticated_admin_workspace"] = True
            screenshot = evidence / f"{name}-desktop.png"
            page.screenshot(path=str(screenshot), full_page=True)
            results["screenshots"].append(str(screenshot))

        for route, name in [("/", "marketplace"), ("/dashboard", "public_dashboard"), ("/admin", "admin")]:
            response = page.goto(base_url + route, wait_until="networkidle", timeout=90000)
            if name == "admin" and email and password:
                if page.locator("#admin-login-form").count():
                    page.locator('input[name="email"]').fill(email)
                    page.locator('input[name="password"]').fill(password)
                    page.locator("#admin-login-form button").click()
                page.wait_for_selector("#dashboard-app:not(.hidden)", timeout=30000)
            page.set_viewport_size({"width": 390, "height": 844})
            page.wait_for_timeout(250)
            metrics = page.evaluate("({viewport:document.documentElement.clientWidth,scroll:document.documentElement.scrollWidth})")
            results["responsive"][name] = metrics
            if metrics["scroll"] > metrics["viewport"] + 2:
                errors.append(f"Horizontal overflow on {name}: {metrics}")
            screenshot = evidence / f"{name}-mobile.png"
            page.screenshot(path=str(screenshot), full_page=True)
            results["screenshots"].append(str(screenshot))

        browser.close()
    results["browser_errors"] = errors
    report = evidence / "browser_smoke_report.json"
    report.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(json.dumps(results, indent=2))
    if errors:
        return 1
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"BROWSER TEST FAILED: {exc}", file=sys.stderr)
        raise SystemExit(2)
