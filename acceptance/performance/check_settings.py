"""Exercise the MCP Apps panel with a simulated host and real stdio calls, then observe the two schedulers in isolated copies.

Use the review Python runtime with Playwright installed. Pass a temporary
directory for screenshots. The user's own browser preference is never edited.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from compare_io import stage, run


def check(output, temp, chrome):
    staged = temp / "lean-design-system"
    stage(ROOT, staged)
    path = staged / "scripts/test-mode"
    settings = {}
    os.environ.pop("DESIGN_SERIAL", None)
    os.environ["DESIGN_CHROME"] = chrome
    os.environ["DESIGN_REVIEW_PYTHON"] = sys.executable
    def rpc(method, params):
        messages = [dict(id=1, method="initialize", params={"protocolVersion":"2025-11-25"}),
                    dict(id=2, method=method, params=params)]
        payload = "".join(json.dumps(dict(jsonrpc="2.0", **m))+"\n" for m in messages)
        r = subprocess.run([sys.executable,"-I","-X","utf8",str(staged/"scripts/mcp_server.py")],
                           input=payload, encoding="utf8", capture_output=True, timeout=20, check=True)
        return json.loads(r.stdout.splitlines()[-1])["result"]

    meta = next(t for t in rpc("tools/list", {})["tools"] if t["name"] == "get_browser_settings")
    uri = meta["_meta"]["ui"]["resourceUri"]
    html = rpc("resources/read", {"uri":uri})["contents"][0]["text"]
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=chrome, headless=True,
                                     args=["--disable-gpu", "--disable-background-networking",
                                           "--disable-gpu-shader-disk-cache", "--disk-cache-size=1"])
        try:
            page = browser.new_page(viewport={"width": 1100, "height": 780})
            errors = []
            page.on("pageerror", lambda exc: errors.append(str(exc)))
            page.expose_function("rpc", rpc)
            page.set_content("""<style>*{margin:0;border:0}iframe{width:100%;height:100vh}</style>
              <iframe sandbox="allow-scripts"></iframe><script>
              let textOnly=false;
              window.onmessage=async e=>{
                const {id,method,params}=e.data;
                const send=m=>e.source.postMessage({jsonrpc:"2.0",...m},"*");
                if(method==="ui/initialize")send({id,result:{protocolVersion:"2026-01-26"}});
                if(method==="ui/notifications/initialized"){
                  const state=await rpc("tools/call",{name:"get_browser_settings",arguments:{}});
                  if(textOnly)delete state.structuredContent;
                  textOnly=true;
                  send({method:"ui/notifications/tool-result",params:state});
                }
                if(method==="tools/call")send({id,result:await rpc(method,params)});
              }</script>""")
            def mount():
                page.evaluate("html=>document.querySelector('iframe').srcdoc=html", html)
            mount()
            frame = page.frame_locator("iframe")
            serial = frame.locator('[value="serial"]')
            parallel = frame.locator('[value="parallel"]')
            save = frame.locator("#save")
            expect(serial).to_be_enabled()
            expect(serial).to_be_checked()
            expect(save).to_be_disabled()
            assert not path.exists()
            page.screenshot(path=str(output/"settings.png"), full_page=True, animations="disabled")
            parallel.check()
            assert not path.exists()
            save.click()
            expect(frame.locator("#message")).to_contain_text("已保存")
            mount()
            expect(parallel).to_be_checked()
            assert path.read_bytes() == b"parallel\n"
            page.set_viewport_size({"width":390,"height":844})
            page.screenshot(path=str(output/"mobile.png"), full_page=True, animations="disabled")
            assert frame.locator("html").evaluate("el=>el.scrollWidth <= innerWidth")
            settings["parallel"] = path.read_bytes()
            frame.locator("#reset").click()
            expect(serial).to_be_checked()
            save.focus()
            page.keyboard.press("Enter")
            expect(frame.locator("#message")).to_contain_text("已保存")
            settings["serial"] = path.read_bytes()
            assert settings["serial"] == b"serial\n"
            print("Default, editing, persistence, mobile layout and keyboard reset OK", flush=True)
            assert not errors, errors
        finally:
            browser.close()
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
