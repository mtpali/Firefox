"""Smoke test the fixture, not the Android app. Requires Playwright and Chromium."""
import os
from threading import Thread
from playwright.sync_api import sync_playwright, expect
from profile_probe import Probe, ThreadingHTTPServer, HOST, PORT


def check(page, expected):
    expect(page.locator("#a")).to_be_enabled()
    expect(page.locator("#report div")).to_have_count(5)
    assert page.locator("#report div").all_text_contents()[:3] == [
        f"{name} = {expected}" for name in ("Cookie", "localStorage", "IndexedDB")
    ]


def main():
    url = f"http://{HOST}:{PORT}/"
    with ThreadingHTTPServer((HOST, PORT), Probe) as server, sync_playwright() as playwright:
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            browser = playwright.chromium.launch(executable_path=os.environ.get("CHROMIUM"))
            a, b = browser.new_page(), browser.new_page()
            a.goto(url)
            check(a, "خالی")
            a.locator("#a").click()
            check(a, "A")
            b.goto(url)
            check(b, "خالی")
            b.locator("#b").click()
            check(b, "B")
            for page, marker in ((a, "A"), (b, "B")):
                page.reload()
                check(page, marker)
                page.locator("#reset").click()
                check(page, "خالی")
            assert a.request.get(url + "other").status == 404
            browser.close()
            print("Probe fixture passed with two independent Chromium contexts")
        finally:
            server.shutdown()


if __name__ == "__main__":
    main()
