"""Optional browser regression test. Run with python3 qa/browser_smoke.py.

Requires Playwright for Python with Chromium. Set CHROME_BIN and optionally
CHROME_ARGS to run with a local browser. Only temporary files are created.
"""
from __future__ import annotations

import json
import os
import shlex
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
cli = [sys.executable, str(root / "mirror_studio.py")]


def test_browser():
    with tempfile.TemporaryDirectory() as temp, sync_playwright() as pw:
        directory = Path(temp)
        report = directory / "MirrorMap.html"
        subprocess.run(cli + ["studio", "--out", str(report)], check=True)
        browser = pw.chromium.launch(executable_path=os.getenv("CHROME_BIN"),
                                     args=shlex.split(os.environ.get("CHROME_ARGS", "")))
        page = browser.new_page(viewport={"width": 1360, "height": 940}, accept_downloads=True)
        errors, external = [], []
        page.set_default_timeout(5000)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("request", lambda r: external.append(r.url) if r.url.startswith(("http:", "https:")) else None)
        page.goto(report.as_uri())
        assert page.inner_text("#title") == "پیراهن چپ‌وراست"
        assert page.inner_text("#fit .letter") == "M"
        assert page.locator("#labels button").count() == 6
        page.click("#guides")
        assert not page.locator("#overlay").is_visible()
        page.click("#guides")
        page.click('[data-guide="shoulder"]')
        assert page.locator("tr.highlight").count() == 1
        page.click("#sizes button:first-child")
        assert page.locator("#fit.issue").count() == 1
        page.click("#best")
        assert page.inner_text("#fit .letter") == "M"
        page.click('[data-detail="waist"]')
        assert page.locator("#dialog").is_visible()
        page.keyboard.press("Escape")
        page.click("#chart")
        page.fill("#chart_2_bust", "0")
        page.click("#chartForm .primary")
        assert page.inner_text("#invalid")
        page.fill("#chart_2_bust", "۱۲۰٫۵")
        page.click("#chartForm .primary")
        assert page.inner_text("#fit .letter") != "M"
        page.click("#language")
        assert page.inner_text("#title") == "Wrap dress"
        page.click("#edit")
        page.fill("#v_arm", "200")
        page.click("#measure .primary")
        assert page.inner_text("#invalid")
        page.fill("#v_arm", "۵۸")
        page.fill("#v_height", "۱۶۸٫۲۵")
        page.click("#measure .primary")
        assert "168.25" in page.inner_text("#height")
        for width in [320,375,430,768,820,1024,1360]:
            page.set_viewport_size({"width":width,"height":840})
            for i in [1,2,3,4]:
                page.click(f"#wardrobe button:nth-child({i})")
                assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), (width, i)
        page.click("#wardrobe button:first-child")
        page.check("#pair")
        assert "L" in page.inner_text("#pairresult")
        page.click("#sizes button:nth-child(3)")
        # An application screenshot is a local image fixture, free of personal data.
        image_path = directory / "fixture.png"
        page.locator("#canvas").screenshot(path=str(image_path))
        page.set_input_files("#photo", str(image_path))
        page.wait_for_selector("#picture", state="visible")
        assert not page.locator("#figure").is_visible()
        page.focus("#center_x_px")
        page.keyboard.press("Home")
        assert "outside" in page.inner_text("#photoStatus")
        page.click("#reset")
        page.click("#align")
        assert not page.locator("#adjust").is_visible()
        for button in ("JSON", "CSV", "Chart", "SVG"):
            page.click("#export")
            with page.expect_download() as downloaded:
                page.click("#save" + button)
            f = downloaded.value
            f.save_as(directory / f.suggested_filename)
        obj = json.loads((directory / "MirrorMap-report.json").read_text(encoding="utf-8"))
        assert len(obj["garments"]) == 2 and obj["profile"]["height_cm"] == 168.25
        assert "blob:" not in json.dumps(obj) and "fixture.png" not in json.dumps(obj)
        svg = ET.parse(directory / "MirrorMap-guides.svg")
        assert len(svg.findall(".//{*}circle")) == 10 and not svg.findall(".//{*}image")
        assert "120.5" in (directory / "garment_sizes.csv").read_text(encoding="utf-8")
        for name in ("ease_rules.csv","frames.csv"):
            (directory / name).write_bytes((root / "data" / name).read_bytes())
        replay = json.loads(subprocess.check_output(cli + ["report", "CUSTOM", "G01", "G04",
            "--size", "G01=M", "--json", "--data-dir", str(directory)]))
        assert replay["garments"] == obj["garments"]
        page.click("#align")
        page.click("#remove")
        assert page.locator("#figure").is_visible()
        page.select_option("#profile","0")
        page.click("#wardrobe button:nth-child(3)")
        page.click("#chart")
        page.click("#restore")
        page.click("#chartForm .primary")
        assert page.inner_text("#fit .letter") == "M"
        page.click("#language")
        assert page.locator("html").get_attribute("dir") == "rtl"
        assert not errors, errors
        assert not external, external
        browser.close()
        print("Browser checks passed. No HTTP(S) requests.")


if __name__ == "__main__":
    test_browser()
