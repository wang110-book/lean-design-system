"""Run with the review interpreter to verify the saved evidence and viewer."""
from pathlib import Path
import hashlib
import json
import sys

from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parent
sys.path.insert(0, str(root.parents[1] / "scripts"))
import review


def check_files():
    for name, status, count, steps in (("before", "issues", 25, 15), ("after", "pass", 0, 18),
                                       ("examples", "pass", 0, 87)):
        folder = root / name
        report = json.loads((folder / "report.json").read_text("utf8"))
        assert report["status"] == status and len(report["issues"]) == count
        assert sum(x["completed"] for x in report["flows"]) == steps
        source = root.parents[1] / report["source"]
        plan = review.parse_plan(source)
        assert report["plan"] == review.digest(json.dumps(plan, sort_keys=True, ensure_ascii=False).encode())
        for result in report["views"] + report["flows"]:
            data = (folder / result["image"]).read_bytes()
            assert hashlib.sha256(data).hexdigest() == result["sha256"]
            if "source" in result:
                assert review.digest((source.parent / result["page"]).read_bytes()) == result["source"]
        assert review.report_html(report) == (folder / "index.html").read_text("utf8")
        if name == "after":
            assert len(report["comparison"]["cleared"]) == 25
            assert not report["comparison"]["new"] and not report["comparison"]["remaining"]


def inspect(browser, name, width):
    page = browser.new_page(viewport={"width": width, "height": 900})
    page.goto((root / name / "index.html").as_uri())
    assert page.evaluate("document.documentElement.scrollWidth") == width
    assert page.locator("figure a").evaluate_all("els=>els.every(e=>e.clientWidth>=44 && e.clientHeight>=44)")
    page.locator("button[data-filter=issues]").click()
    assert page.locator("article:visible").count() == (6 if name == "before" else 0)
    if name == "before":
        shot = page.locator("article:visible").first.locator("figure img")
        shot.scroll_into_view_if_needed()
        shot.evaluate("el=>el.decode()")
        assert shot.evaluate("""el=>el.naturalWidth === 390 &&
          Math.abs(el.parentElement.clientHeight-el.clientHeight)<2 &&
          el.parentElement.clientWidth===el.clientWidth""")
    page.locator("button[data-filter=flow]").click()
    page.locator("select").select_option("390")
    assert page.locator("article:visible").count() == (5 if name == "examples" else 2)
    page.close()
    print(name, width, "ok")


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Assertions must be enabled")
    check_files()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=sys.argv[1] if len(sys.argv)>1 else None,
                                     args=["--disable-gpu"])
        for width in (390, 768, 1280):
            for name in ("before","after","examples"):
                inspect(browser, name, width)
        browser.close()
