"""Exercise the live panel, then observe the two schedulers in isolated copies.

Use the review Python runtime with Playwright installed. Pass a temporary
directory for screenshots. The user's own browser preference is never edited.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading

from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import browser_settings
from compare_io import stage, run


def check(output, temp, chrome):
    staged = temp / "lean-design-system"
    stage(ROOT, staged)
    path = staged / "scripts/test-mode"
    settings = {}
    os.environ.pop("DESIGN_SERIAL", None)
    os.environ["DESIGN_CHROME"] = chrome
    os.environ["DESIGN_REVIEW_PYTHON"] = sys.executable
    with browser_settings.panel(path) as server, sync_playwright() as pw:
        thread = threading.Thread(target=server.serve_forever, args=(.05,), daemon=True)
        thread.start()
        browser = pw.chromium.launch(executable_path=chrome, headless=True,
                                     args=["--disable-gpu", "--disable-background-networking",
                                           "--disable-gpu-shader-disk-cache", "--disk-cache-size=1"])
        try:
            page = browser.new_page(viewport={"width": 1100, "height": 780})
            errors = []
            page.on("pageerror", lambda exc: errors.append(str(exc)))
            page.goto(server.url)
            serial = page.locator('[value="serial"]')
            parallel = page.locator('[value="parallel"]')
            save = page.locator("#save")
            expect(serial).to_be_enabled()
            expect(serial).to_be_checked()
            expect(save).to_be_disabled()
            assert not path.exists()
            page.screenshot(path=str(output/"settings.png"), full_page=True, animations="disabled")
            parallel.check()
            assert not path.exists()
            save.click()
            expect(page.locator("#message")).to_contain_text("已保存")
            page.reload()
            expect(parallel).to_be_checked()
            assert path.read_bytes() == b"parallel\n"
            page.set_viewport_size({"width":390,"height":844})
            page.screenshot(path=str(output/"mobile.png"), full_page=True, animations="disabled")
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            settings["parallel"] = path.read_bytes()
            page.locator("#reset").click()
            expect(serial).to_be_checked()
            save.focus()
            page.keyboard.press("Enter")
            expect(page.locator("#message")).to_contain_text("已保存")
            settings["serial"] = path.read_bytes()
            assert settings["serial"] == b"serial\n"
            print("Default, editing, persistence, mobile layout and keyboard reset OK", flush=True)
            assert not errors, errors
        finally:
            browser.close()
            server.shutdown()
            thread.join(5)
    # Release the UI browser first. Replay exactly the bytes the panel saved.
    if "--ui-only" not in sys.argv:
        for mode, data in settings.items():
            path.write_bytes(data)
            for name, args, metric in (
                ("verify", ["verify", str(ROOT/"acceptance/landing-fix/blind/page-a.html")], "pool_submit"),
                ("review", ["review", str(ROOT/"acceptance/phase3/corrected/review.json"),
                            "--baseline", str(ROOT/"acceptance/phase3/after/report.json")], "overlapping_view")):
                counts = run(staged, ROOT, temp/"counts", args, False)
                assert (metric in counts) == (mode == "parallel" and (os.cpu_count() or 1) >= 4), counts
                print(mode, name, json.dumps(counts), flush=True)


if __name__ == "__main__":
    chrome = subprocess.check_output([sys.executable, "-I", "-X", "utf8", "-c",
        "import os,sys;sys.path.insert(0,os.path.abspath('scripts'));import design;print(design._find_chrome())"],
        cwd=ROOT, encoding="utf8").strip()
    with tempfile.TemporaryDirectory() as temp:
        check(Path(sys.argv[1]), Path(temp), chrome)
