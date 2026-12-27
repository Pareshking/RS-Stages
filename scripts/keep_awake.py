#!/usr/bin/env python3
"""Open the live site once in a real browser, so Streamlit does not put it to sleep.

Streamlit Community Cloud puts an app to sleep after 12 hours without a visit. Fetching the address alone never starts the
app's page, so this opens it in the Chrome already installed on GitHub's machine. If the site is asleep, it presses the wake button.

Exits 0 when the page has appeared, 1 when it shows an error or has not appeared in time (GitHub then reports the run as failed).
"""
from __future__ import annotations

import os
import sys
import time

URL = "https://pareshpatel.streamlit.app/"
LIMIT_SECONDS = 240


def state(page) -> str:
    """"ready", "error", "asleep" or "loading"."""
    for frame in page.frames:
        try:
            if frame.query_selector('[data-testid="stException"]'):
                return "error"
            if frame.query_selector(".ws-wordmark") and frame.query_selector("h1"):
                return "ready"
        except Exception:  # noqa: BLE001 - the frame was replaced while the page loads; look again
            continue
    return "asleep" if page.get_by_role("button", name="get this app back up").count() else "loading"


def main() -> int:
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        path = os.getenv("CHROME_PATH")
        browser = p.chromium.launch(executable_path=path) if path else p.chromium.launch(channel="chrome")
        page = browser.new_page()
        start, woken, now = time.monotonic(), False, "loading"
        page.goto(URL, wait_until="domcontentloaded", timeout=60_000)
        while time.monotonic() - start < LIMIT_SECONDS:
            now = state(page)
            if now in ("ready", "error"):
                break
            if now == "asleep" and not woken:
                page.get_by_role("button", name="get this app back up").first.click()
                woken = True
            page.wait_for_timeout(2000)
        browser.close()
    print(f"{URL} {now} after {time.monotonic() - start:.0f}s{', woken from sleep' if woken else ''}")
    return 0 if now == "ready" else 1


if __name__ == "__main__":
    sys.exit(main())
