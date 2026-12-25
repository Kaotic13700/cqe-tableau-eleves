"""Visit the public Streamlit session and fail visibly on a stale market row.

This runs outside ChatGPT and the teacher's PC. It never writes market data or
assumes that a successful HTTP health response means the Streamlit script ran.
"""

from __future__ import annotations

import os
import re
import time
from datetime import datetime, timedelta, timezone

PUBLIC_URL = os.environ.get("CQE_PUBLIC_URL", "https://cqe-btc-eth-eleves.streamlit.app/")
FRESH_MINUTES = 35
WAIT_SECONDS = 420
STAMP = re.compile(r"dernier relevé\s+(\d{2})/(\d{2})/(\d{4})\s+(\d{2}):\d{2}\s+Paris\s+\((\d{2}):(\d{2})\s+UTC\)")


def observed_age_minutes(text: str, now: datetime) -> float | None:
    match = STAMP.search(text)
    if not match:
        return None
    day, month, year, paris_hour, hour, minute = map(int, match.groups())
    observed = datetime(year, month, day, hour, minute, tzinfo=timezone.utc)
    # The page shows the date in Paris and the time in UTC. Just after midnight in
    # Paris, it is still the day before in UTC: without this, every check between
    # 22:00/23:00 and 00:15 UTC read a fresh row as one dated a day in the future.
    if paris_hour < hour:
        observed -= timedelta(days=1)
    return (now - observed).total_seconds() / 60.0


def main() -> None:
    from playwright.sync_api import sync_playwright
    from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        try:
            page = browser.new_page()
            page.goto(PUBLIC_URL, wait_until="domcontentloaded", timeout=90_000)
            # A woken app needs time to restart and run its first 15-minute collection.
            deadline = time.monotonic() + WAIT_SECONDS
            app_frame = page.frame_locator("iframe[src*='/~/+/']")
            while time.monotonic() < deadline:
                wake = page.get_by_text("Yes, get this app back up!", exact=False)
                if wake.count() and wake.first.is_visible():
                    wake.first.click()
                try:
                    text = app_frame.locator("body").inner_text(timeout=5_000)
                except PlaywrightTimeoutError:
                    page.wait_for_timeout(10_000)
                    continue
                age = observed_age_minutes(text, datetime.now(timezone.utc))
                if "FLUX HÉBERGÉ" in text and age is not None and -2 <= age <= FRESH_MINUTES:
                    print(f"Hosted feature observation age: {age:.1f} minutes")
                    if "SOURCES PARTIELLES" in text or "FLUX PARTIEL" in text:
                        # The site already shows partial providers to students;
                        # only a stale or unreachable feed is an outage worth an e-mail.
                        detail = re.search(r"Sources incomplètes[^\n]*", text)
                        print("::warning title=Source partielle::"
                              + (detail.group(0) if detail else "Une source hébergée est partielle."))
                    return
                page.wait_for_timeout(10_000)
            raise RuntimeError(
                f"No hosted market observation fresher than {FRESH_MINUTES} minutes after {WAIT_SECONDS // 60} minutes"
            )
        finally:
            browser.close()


if __name__ == "__main__":
    main()
