"""Optional Chromium smoke tests. Run from repository root with Playwright installed."""
from pathlib import Path
import os
from playwright.sync_api import sync_playwright


def verify(path):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM"))
        for width in (390, 1280):
            page = browser.new_page(viewport={"width": width, "height": 850})
            errors, requests = [], []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.on("request", lambda r: requests.append(r.url))
            page.goto(path.resolve().as_uri())
            read = lambda k: page.locator("#" + k).inner_text()
            upload = page.locator("#upload")
            assert "Synthetic" in read("heading")
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            upload.set_input_files("examples/vm.csv")
            page.wait_for_function("document.querySelector('#cpu').textContent==='96%'")
            assert read("rss") == "512" and read("jit") == "90%"
            page.select_option("#metric", "4")
            page.locator("#cursor").press("End")
            assert "vCPU 1 (%): 40" in read("detail") and "N/A" in read("detail")
            page.select_option("#metric", "2")
            page.locator("#chart").click(position={"x": 58, "y": 45})
            assert "#1 " in read("detail")
            upload.set_input_files("examples/host.csv")
            page.wait_for_function("document.querySelector('#rss').textContent==='110'")
            assert read("cpu") == "133.333%" and page.locator("option").count() == 3
            upload.set_input_files(dict(name="bad.csv", mimeType="text/csv", buffer=b"<bad>"))
            page.wait_for_selector("#error:not(:empty)")
            assert "retained" in read("error") and read("rss") == "110"
            capture = os.environ.get("WCSAMPLE_DEMO")
            if capture:
                upload.set_input_files(capture)
                page.wait_for_selector("#error:empty", state="attached")
                assert read("status").startswith("12 samples · Host process")
                assert read("jit") == "N/A" and float(read("rss")) > 0
                print(width, "Linux demo CSV import PASS")
            page.click("#demo")
            assert "Synthetic" in read("heading")
            assert not errors and requests == [path.resolve().as_uri()], (errors, requests)
            print(width, "PASS, no subrequests")
            page.close()
        browser.close()


if __name__ == "__main__":
    verify(Path("wcview/dashboard.html"))
