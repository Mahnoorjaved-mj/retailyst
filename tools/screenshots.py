"""Take screenshots of the main Retailyst screens for the README and the FYP-1 report.

Needs the demo store (python tools/setup_demo.py) and both servers running:
    uvicorn core.backend.main:app        (terminal 1)
    npm run dev                          (terminal 2)
Then:
    python tools/screenshots.py

Uses Playwright with the Google Chrome already installed on the PC (no browser download).
With another browser: `playwright install chromium` and run with --browser chromium.
Pictures are saved in docs/screenshots/ (1440 x 900).
"""

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "screenshots"
DEMO_EMAIL = "owner@alnoor.demo"
DEMO_PASSWORD = "AlNoor-Demo-2027"  # demo store only, printed by setup_demo.py

# (file name, path, text to wait for)
PAGES = [
    ("01-home", "/", "Today's top actions"),
    ("02-upload", "/data/upload", "Upload"),
    ("03-upload-history", "/data/uploads", "Upload"),
    ("04-pos-webhook", "/settings/webhook", "POS"),
    ("05-assortment-overview", "/assortment", "Assortment"),
    ("06-assortment-bought-together", "/assortment/bought-together", "Bought together"),
    ("07-assortment-branches", "/assortment/branches", "Branch"),
    ("08-stock-overview", "/stock", "Stock"),
    ("09-stock-reorder", "/stock/reorder", "Reorder"),
    ("10-stock-forecast", "/stock/forecast", "Forecast"),
    ("11-stock-alerts", "/stock/alerts", "Alerts"),
    ("12-pricing-overview", "/pricing", "Pricing"),
    ("13-pricing-cost-alerts", "/pricing/cost-alerts", "Cost"),
    ("14-pricing-suggestions", "/pricing/suggestions", "suggestions"),
    ("15-assistant", "/assistant", "AI Assistant"),
    ("16-users", "/settings/users", "Users"),
]


def pick_product(page, text: str) -> None:
    """Type in the product search and pick the first result, so the chart is shown."""
    page.get_by_label("Product").fill(text)
    page.get_by_label("Product results").get_by_role("button").first.click()
    page.get_by_text("Loading...").first.wait_for(state="hidden", timeout=60_000)
    page.wait_for_timeout(1000)  # let the chart draw


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--url", default="http://localhost:5173", help="Frontend address")
    parser.add_argument("--email", default=DEMO_EMAIL)
    parser.add_argument("--password", default=os.getenv("DEMO_PASSWORD") or DEMO_PASSWORD)
    parser.add_argument("--browser", default="chrome", help="chrome (installed) or chromium")
    args = parser.parse_args()

    try:
        from playwright.sync_api import TimeoutError as PlaywrightTimeout
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("Playwright is missing. Run: pip install -r requirements/dev.txt")
        return 1

    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        channel = "chrome" if args.browser == "chrome" else None
        browser = p.chromium.launch(channel=channel)
        page = browser.new_page(viewport={"width": 1440, "height": 900})

        page.goto(f"{args.url}/login")
        page.screenshot(path=OUT / "00-login.png")
        page.get_by_label("Email").fill(args.email)
        page.get_by_label("Password").fill(args.password)
        page.get_by_role("button", name="Log in").click()
        page.wait_for_url(lambda url: "/login" not in url, timeout=30_000)

        failed = []
        for name, path, wait_text in PAGES:
            page.goto(f"{args.url}{path}")
            try:
                page.get_by_text(wait_text, exact=False).first.wait_for(timeout=30_000)
                page.wait_for_load_state("networkidle", timeout=30_000)
            except PlaywrightTimeout:
                failed.append(name)
            if name == "10-stock-forecast":
                pick_product(page, "Kenya Tea")
            page.screenshot(path=OUT / f"{name}.png")
            print(f"Saved {name}.png")
        browser.close()

    if failed:
        print(f"Check these (text not found in time): {', '.join(failed)}")
    print(f"Done: {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
