"""Regression tests for resident-context slimming, first-screen priority,
output compression, focus-ring false-positive fixes, and overlay occlusion."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from profile_fixture import setUpModule

ROOT = Path(__file__).resolve().parents[1]
CLI = [sys.executable, "-I", "-B", "-X", "utf8", str(ROOT / "scripts/design.py")]
sys.path.insert(0, str(ROOT / "scripts"))
import recommend


def run_cli(*args, cwd=ROOT):
    return subprocess.run(CLI + list(args), cwd=cwd, capture_output=True,
                          encoding="utf-8", errors="replace", timeout=180)


class Next4Optimizations(unittest.TestCase):
    def test_skill_md_slim_budget_and_essentials(self):
        body = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        raw_bytes = len(body.encode("utf-8"))
        self.assertGreaterEqual(raw_bytes, 2500)
        self.assertLessEqual(raw_bytes, 6000, f"SKILL.md too large: {raw_bytes}B")
        for token in (
            "name: lean-design-system",
            "scripts/design.py",
            "Primary Task First",
            "prefers-reduced-motion",
            "focus-visible",
            "24px",
            "44px",
            "4.5:1",
            "references/craft-guide.md",
            "references/persist-guide.md",
            "references/review-guide.md",
            "references/integration.md",
            "references/prompt-quality.md",
            "scripts/mcp_server.py",
            "set_browser_mode",
            "自动视觉审查",
        ):
            self.assertIn(token, body)

    def test_booking_routing_and_first_screen_priority(self):
        plan = recommend.decide(
            "scheduling timetable reservation grid office rooms",
            "scheduling timetable reservation grid office rooms",
            lambda _q: "productivity tool",
        )
        self.assertEqual(plan["route"], "booking")
        self.assertEqual(set(recommend.FIRST_SCREEN), set(recommend.WORKFLOWS))
        sample_md = "## Pattern\n- **Name:** Test\n- **Sections:** A > B\n"
        tuned = recommend.tune_text(sample_md, plan)
        self.assertIn("- **First Screen:**", tuned)
        override = recommend.page_text("排期页", plan, None)
        self.assertIn("- **First Screen:**", override)

        r = run_cli("system", "office room booking timetable scheduling grid",
                    "-p", "SpaceGrid", "--lang", "zh-Hans")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("First Screen:", r.stdout)

    def test_system_output_compact_preserves_tokens_and_warnings(self):
        r = run_cli("system", "landing page marketing hero vibrant gradient",
                    "-p", "CompactLand")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        out_bytes = len(r.stdout.encode("utf-8"))
        self.assertLessEqual(out_bytes, 3600, f"system stdout too large: {out_bytes}B\n{r.stdout}")
        for expected in (
            "## Design System: CompactLand",
            "### Pattern",
            "First Screen:",
            "### Style",
            "### Colors",
            "--color-primary",
            "### Typography",
            "State (>=4.5:1):",
            "Chart (>=3:1):",
            "Craft: 120/180/280ms",
        ):
            self.assertIn(expected, r.stdout)
        self.assertNotIn("### Pre-Delivery Checklist", r.stdout)
        self.assertIn("recommendation:", r.stderr)
        self.assertIn("competing brand colours", r.stderr)

    def test_verify_focus_child_within_pseudo_and_true_failure(self):
        base_head = """<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Focus Test</title><style>
body{margin:0;padding:16px;font:16px/1.6 sans-serif;background:#fff;color:#111}
button{min-width:48px;min-height:48px;border:1px solid #333;background:#fff;color:#111;cursor:pointer}
button:hover{background:#f3f4f6} button:active{transform:scale(.98)}
"""
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            # 1. Child focus ring + :focus-within + ::after should all pass
            good = d / "good-focus.html"
            good.write_text(base_head + """
.child-btn{outline:none}.child-btn:focus-visible .face{outline:2px solid #0b5fff;outline-offset:2px}
.wrap{padding:6px;display:inline-block}.wrap:focus-within{box-shadow:0 0 0 2px #0b5fff}
.within-btn{outline:none}
.pseudo-btn{position:relative;outline:none}.pseudo-btn::after{content:"";position:absolute;inset:-3px;border:2px solid transparent}
.pseudo-btn:focus-visible::after{border-color:#0b5fff}
</style></head><body><h1>Focus check</h1>
<button class="child-btn"><span class="face">Child ring</span></button>
<div class="wrap"><button class="within-btn">Within ring</button></div>
<button class="pseudo-btn">Pseudo ring</button>
</body></html>""", encoding="utf-8")
            r_good = run_cli("verify", str(good))
            self.assertEqual(r_good.returncode, 0, r_good.stdout + r_good.stderr)
            self.assertNotIn("no visible focus indicator", r_good.stdout)

            # 2. Truly stripped focus indicator on 5 buttons must fail and group
            bad = d / "bad-focus.html"
            btns = "".join(f'<button class="dead" id="b{i}">B{i}</button>' for i in range(5))
            bad.write_text(base_head + """
.dead,.dead:focus,.dead:focus-visible{outline:none!important;box-shadow:none!important}
</style></head><body><h1>No focus</h1>""" + btns + "</body></html>", encoding="utf-8")
            r_bad = run_cli("verify", str(bad))
            self.assertEqual(r_bad.returncode, 1, r_bad.stdout + r_bad.stderr)
            self.assertIn("no visible focus indicator (x5):", r_bad.stdout)
            self.assertIn("(+2 more)", r_bad.stdout)
            r_verb = run_cli("verify", str(bad), "--verbose")
            self.assertEqual(r_verb.returncode, 1)
            self.assertNotIn("(+2 more)", r_verb.stdout)
            self.assertGreaterEqual(r_verb.stdout.count("no visible focus indicator:"), 5)

    def test_verify_fixed_overlay_occlusion_and_mobile_fold_advisories(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            # Fixed overlay covering an interactive button must fail hard
            occ = d / "occluded.html"
            occ.write_text("""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Occluded</title><style>
body{margin:0;padding:16px;font:16px/1.6 sans-serif;background:#fff;color:#111}
button{min-width:120px;min-height:48px;background:#fff;color:#111;border:1px solid #333}
button:hover{background:#eee} button:active{background:#ddd} button:focus-visible{outline:2px solid #0b5fff}
.sheet{position:fixed;left:0;right:0;bottom:0;height:420px;background:#fff;border-top:2px solid #111}
</style></head><body><h1>Grid</h1>
<div style="margin-top:500px"><button id="slot">Slot</button></div>
<div class="sheet" id="confirm-sheet"><p>Confirm panel</p></div>
</body></html>""", encoding="utf-8")
            r_occ = run_cli("verify", str(occ))
            self.assertEqual(r_occ.returncode, 1, r_occ.stdout + r_occ.stderr)
            self.assertIn("fixed/sticky overlay", r_occ.stdout)
            self.assertIn("covers", r_occ.stdout)
            self.assertIn("initial mobile viewport", r_occ.stderr)

            # Aside pushing [role=grid] below 390px fold should warn (exit 0)
            pushed = d / "pushed.html"
            pushed.write_text("""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Pushed</title><style>
body{margin:0;padding:16px;font:16px/1.6 sans-serif;background:#fff;color:#111}
aside{height:760px;background:#f8fafc;border:1px solid #cbd5e1;margin-bottom:16px;padding:12px}
[role=grid]{padding:12px;border:1px solid #cbd5e1}
</style></head><body><h1>Schedule</h1>
<aside>Secondary panel</aside>
<div role="grid"><div role="row"><div role="gridcell">09:00</div></div></div>
</body></html>""", encoding="utf-8")
            r_push = run_cli("verify", str(pushed))
            self.assertEqual(r_push.returncode, 0, r_push.stdout + r_push.stderr)
            self.assertIn("pushes primary content below the initial mobile fold", r_push.stderr)

            # Normal hero page without aside/fixed overlay must not false-warn
            hero = d / "hero.html"
            hero.write_text("""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Hero</title><style>
body{margin:0;padding:24px;font:16px/1.6 sans-serif;background:#fff;color:#111}
button{min-width:120px;min-height:48px;background:#111;color:#fff;border:0}
button:hover{background:#333} button:active{transform:scale(.98)} button:focus-visible{outline:2px solid #0b5fff;outline-offset:2px}
</style></head><body><main><h1>Product</h1><p>Clear summary.</p><button>Start</button></main></body></html>""", encoding="utf-8")
            r_hero = run_cli("verify", str(hero))
            self.assertEqual(r_hero.returncode, 0, r_hero.stdout + r_hero.stderr)
            self.assertNotIn("mobile fold", r_hero.stderr)
            self.assertNotIn("initial mobile viewport", r_hero.stderr)

    def test_review_probe_scroll_clip_prevents_false_covered_control(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            page = d / "scroll.html"
            page.write_text("""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Scroll Clip</title><style>
body{margin:0;padding:16px;font:16px/1.6 sans-serif;background:#fff;color:#111}
.scroller{width:300px;height:120px;overflow:auto;border:1px solid #cbd5e1}
.spacer{height:360px}
button{width:120px;height:44px;background:#111;color:#fff;border:0}
#blocker{position:fixed;left:0;top:160px;width:200px;height:100px;background:#e2e8f0}
</style></head><body><h1>List</h1>
<div class="scroller"><div class="spacer"></div><button id="scrolled-out">Hidden below</button></div>
<div id="blocker">Covering box</div>
</body></html>""", encoding="utf-8")
            plan = d / "plan.json"
            plan.write_text(json.dumps({"widths": [390], "pages": [{"path": "scroll.html"}]}), encoding="utf-8")
            r = run_cli("review", str(plan), cwd=d)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            report = Path(r.stdout.splitlines()[1].removeprefix("Report: "))
            data = json.loads(report.read_text(encoding="utf-8"))
            self.assertFalse(any(i["rule"] == "covered-control" for i in data["issues"]))
            self.assertFalse(any(i["rule"] == "text-contrast" for i in data["issues"]))

            # Genuinely visible covered button must still report covered-control
            cov = d / "covered.html"
            cov.write_text("""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Covered</title><style>
body{margin:0;padding:16px;font:16px/1.6 sans-serif;background:#fff;color:#111}
button{width:120px;height:44px;background:#111;color:#fff;border:0}
#blocker{position:fixed;left:0;top:0;width:240px;height:120px;background:#e2e8f0;color:#111}
</style></head><body><button id="victim">Click</button><div id="blocker">Covering</div></body></html>""", encoding="utf-8")
            plan2 = d / "plan2.json"
            plan2.write_text(json.dumps({"widths": [390], "pages": [{"path": "covered.html"}]}), encoding="utf-8")
            r2 = run_cli("review", str(plan2), cwd=d)
            self.assertEqual(r2.returncode, 1, r2.stdout + r2.stderr)
            report2 = Path(r2.stdout.splitlines()[1].removeprefix("Report: "))
            data2 = json.loads(report2.read_text(encoding="utf-8"))
            self.assertTrue(any(i["rule"] == "covered-control" for i in data2["issues"]))


if __name__ == "__main__":
    unittest.main(verbosity=2)
