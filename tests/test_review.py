"""Browser-level review contracts. Exercise only disposable local pages."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from profile_fixture import setUpModule

ROOT = Path(__file__).resolve().parents[1]
CLI = [sys.executable, "-I", "-X", "utf8", str(ROOT / "scripts/design.py"), "review"]


class Review(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="界面 验收 ")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.plan = self.root / "plan.json"
        self.page = self.root / "page.html"

    def save(self, plan):
        self.plan.write_text(json.dumps(plan, ensure_ascii=False), encoding="utf8")

    def run_review(self, code, *args):
        p = subprocess.run(CLI + [str(self.plan), *map(str, args)], cwd=self.root,
                           capture_output=True, encoding="utf8", timeout=200)
        self.assertNotIn("Traceback", p.stderr)
        self.assertEqual(code, p.returncode, p.stdout + p.stderr)
        if code == 2:
            self.assertNotIn("Review pass", p.stdout)
            return p.stderr
        report = Path(p.stdout.splitlines()[1].removeprefix("Report: "))
        self.assertTrue((report.parent / "index.html").is_file())
        self.assertTrue((report.parent / "feedback.txt").is_file())
        payload = json.loads(report.read_text("utf8"))
        for view in payload["views"] + payload["flows"]:
            shot = (report.parent / view["image"]).read_bytes()
            self.assertEqual(hashlib.sha256(shot).hexdigest(), view["sha256"])
        return report, payload

    def test_recovery_and_task_review(self):
        page = """<!doctype html><style>
        :root{--color-primary:#113355}body{background:white;color:black;font:16px Arial}
        button{margin-top:950px;background:#331155;color:white;width:140px;height:54px}
        </style><button id="go" onclick="missing();this.innerText='Done'">Start</button>"""
        self.page.write_text(page, "utf8")
        (self.root / "MASTER.md").write_text("- **Direction:** Welcoming <test>\n| `#113355` | `--color-primary` |", "utf8")
        plan = dict(recovery=True, widths=[390,1280], master="MASTER.md",
                    pages=[dict(path="page.html", primary="#go", flows=[dict(name="start", steps=[
                        {"click":"#go"}, {"expect":"#go","text":"Done"}])])])
        self.save(plan)
        old, broken = self.run_review(1)
        self.assertEqual(broken["recovery"]["state"], "repair")
        self.assertIn("Welcoming &lt;test&gt;", (old.parent/"index.html").read_text("utf8"))
        self.assertIn("task:first-screen", {i["rule"] for i in broken["aesthetics"]["advisories"]})
        for v in broken["views"]:
            axes = v["aesthetics"]["dimensions"]
            self.assertEqual(axes["brand"]["tokenComparison"], "different")
            self.assertEqual(axes["task"]["state"], "outside")
        self.page.write_text(page.replace("missing();", "").replace("950px","12px").replace("#331155","#113355"),"utf8")
        new, fixed = self.run_review(0, "--previous", old)
        self.assertEqual(fixed["recovery"]["state"], "verified")
        for v in fixed["views"]:
            axes = v["aesthetics"]["dimensions"]
            self.assertEqual(axes["brand"]["tokenComparison"], "matches")
            self.assertEqual(axes["task"]["state"], "visible")
        self.run_review(2, "--previous", new)
        self.save(dict(plan, widths=[390]))
        self.run_review(2)
        self.save(dict(plan, pages=[{"path":"page.html"}]))
        self.run_review(2)

    def test_invalid_plans_never_pass(self):
        self.page.write_text("<h1>Test</h1>", encoding="utf8")
        def flow(steps):
            return {"pages": [{"path": "page.html", "flows": [{"name": "test", "steps":steps}]}]}
        for plan in [{"pages":[]}, {"pages":[{"path":"../page.html"}]},
                     {"pages":[{"path":"missing.html"}]},
                     {"widths":[True], "pages":[{"path":"page.html"}]},
                     flow([{"click":"button"}, {"press":"Enter"}]),
                     flow([{"eval":"alert(0)"}, {"expect":"h1","text":"Test"}]),
                     flow([{"click":"button"}, {"expect":"h1","visible":"true"}])]:
            with self.subTest(plan=plan):
                self.save(plan)
                self.run_review(2)
        self.plan.write_text('{"pages":[],"pages":[]}', encoding="utf8")
        self.assertIn("Duplicate", self.run_review(2))

    def test_negative_controls(self):
        self.page.write_text("""<!doctype html><style>
        body{margin:0;color:black;background:white;font:16px Arial}
        button{width:136px;height:52px} #b{margin-left:-30px}
        h1{font:inherit; overflow:hidden; white-space:nowrap; width:50px}
        #poor{color:#aaa} #wide{width:520px} #second{margin-left:10px}
        #mask{position:absolute;inset:0 auto auto 0;width:100px;height:52px}
        </style><button id="a">A</button><button id="b">B</button><div id="mask"></div>
        <h1>Project settings</h1><p id="poor">Low contrast on a white surface</p>
        <div data-align="fields">First</div><div data-align="fields" id="second">Second</div>
        <div id="wide">Wide</div><img src="missing.png"><script>throw Error("broken")</script>""", encoding="utf8")
        self.save({"widths":[390], "pages":[{"path":"page.html"}]})
        _, report = self.run_review(1)
        found = {i["rule"] for i in report["issues"]}
        expected = {"overflow", "text-clipped", "alignment", "hierarchy", "covered-control", "overlap",
                    "text-contrast", "runtime", "broken-image"}
        self.assertFalse(expected-found, expected-found)

    def test_master_consistency_and_grouping(self):
        (self.root / "MASTER.md").write_text("| Primary | " + chr(96)+"#155747"+chr(96)+
                                             " | "+chr(96)+"--color-primary"+chr(96)+" |", encoding="utf8")
        for name, color, size in [("page", "#155747",8), ("diff", "#654321",20)]:
            (self.root / (name + ".html")).write_text(f"""<style>:root{{--color-primary:{color}}}
            .cta{{color:white;background:var(--color-primary);border-radius:{size}px}}</style>
            <button class="cta">Save</button>""", encoding="utf8")
        plan = {"pages":[{"path":"page.html"},{"path":"diff.html"}], "widths":[390],
                "components":{"save":".cta"}, "master":"MASTER.md"}
        self.save(plan)
        _, report = self.run_review(1)
        self.assertTrue(report["multi"])
        self.assertTrue(any(i["rule"].endswith("borderTopLeftRadius") for i in report["issues"]))
        self.assertTrue(any(i["rule"]=="master:--color-primary" for i in report["issues"]))
        plan["pages"][1]["group"] = "other-brand"
        del plan["master"]
        self.save(plan)
        _, separated = self.run_review(0)
        self.assertFalse(separated["multi"])

    def test_multipage_consistency_majority_nav_auto(self):
        # Reference page drifted, nav/active forked, undeclared
        # secondary button forked, shared key dropped on one page:
        # majority reference must blame the drifted pages only.
        css = (":root{--color-primary:#155747;--background:#ffffff}"
               "body{margin:0;font:14px Arial;background:var(--background)}"
               "nav a{padding:8px;color:#111}nav a.active{background:#155747;color:#fff}"
               ".btn-primary{background:var(--color-primary);color:#fff;border:0;"
               "padding:10px 16px;border-radius:8px;font-size:14px}"
               ".btn-secondary{background:#fff;color:#111;border:1px solid #999;"
               "padding:10px 16px;border-radius:8px;font-size:14px}"
               ".card{border:1px solid #999;border-radius:8px;padding:16px}")
        def page(active, extra="", nav=None, key=True):
            items = nav or [("a.html", "A"), ("b.html", "B"), ("c.html", "C")]
            links = "".join(
                f'<a href="{h}" class="{"active" if h == active else ""}"'
                f'{" aria-current=\"page\"" if h == active else ""}>{t}</a>'
                for h, t in items)
            return (f"<style>{css}{extra}</style><nav aria-label='Primary'>{links}</nav>"
                    f"<main><h1>Page</h1><div class='card'"
                    f"{' data-design-key=card' if key else ''}>Card text</div>"
                    "<button class='btn-primary'>Save</button>"
                    "<button class='btn-secondary'>Cancel</button></main>")
        (self.root / "a.html").write_text(
            page("a.html", ".btn-primary{background:#b91c1c}"), encoding="utf8")
        (self.root / "b.html").write_text(
            page("a.html", ".btn-secondary{border-radius:999px;color:#b91c1c}",
                 nav=[("b.html", "B"), ("a.html", "A")], key=False),
            encoding="utf8")
        (self.root / "c.html").write_text(
            page("c.html", ":root{--background:#fef3c7}"), encoding="utf8")
        self.save({"widths": [1280], "components": {"primary": ".btn-primary"},
                   "pages": [{"path": "a.html"}, {"path": "b.html"},
                             {"path": "c.html"}]})
        _, report = self.run_review(1)
        by_page = {}
        for i in report["issues"]:
            by_page.setdefault(i["page"], set()).add(i["rule"])
        # Poisoned reference blamed, correct pages not blamed for primary.
        self.assertTrue(any(r.startswith("component:component:primary")
                            for r in by_page.get("a.html", set())))
        self.assertFalse(any(r.startswith("component:component:primary")
                             for r in by_page.get("c.html", set())))
        # Nav items + wrong active + missing key + auto secondary on b.
        self.assertIn("nav:items", by_page.get("b.html", set()))
        self.assertIn("nav:active", by_page.get("b.html", set()))
        self.assertIn("component-missing:key:card", by_page.get("b.html", set()))
        self.assertTrue(any(r.startswith("component:auto:secondary")
                            for r in by_page.get("b.html", set())))
        # Extended shadcn token name drift on c, advisory level.
        token = [i for i in report["issues"]
                 if i["rule"] == "token:--background:value"]
        self.assertEqual([(i["page"], i["level"]) for i in token],
                         [("c.html", "review")])

    def test_baseline_and_retest(self):
        self.page.write_text("""<style>button{width:160px;height:48px;background:#155747;color:white}</style>
        <button onclick="this.textContent='Ready'">Start</button>""", encoding="utf8")
        plan = {"pages":[{"path":"page.html","flows":[{"name":"Activation", "steps":[
            {"press":"Tab"},{"expect":"button","focused":True},{"press":"Enter"},
            {"expect":"button","text":"Ready"}]}]}],"widths":[390]}
        self.save(plan)
        ref, report = self.run_review(0)
        self.assertTrue(report["flows"][0]["passed"])
        original = self.page.read_bytes()
        self.page.write_bytes(original.replace(b"155747",b"702010"))
        prior, changed = self.run_review(1, "--baseline", ref)
        self.assertEqual([i["rule"] for i in changed["issues"]], ["visual-change","visual-change"])
        self.page.write_bytes(original)
        _, fixed = self.run_review(0, "--previous", prior, "--baseline", ref)
        self.assertEqual(len(fixed["comparison"]["cleared"]), 2)
        self.assertFalse(fixed["comparison"]["new"])
        self.run_review(2, "--previous", prior)
        plan["widths"] = [768]
        self.save(plan)
        self.run_review(2, "--previous", ref)
        plan["widths"] = [390]
        self.save(plan)
        with tempfile.TemporaryDirectory() as clone:
            copy = Path(clone) / "copy"
            shutil.copytree(ref.parent, copy)
            (copy/report["views"][0]["image"]).write_bytes(b"broken screenshot")
            self.assertIn("screenshot changed", self.run_review(2, "--baseline", copy / "report.json"))

    def test_no_fake_interaction_pass(self):
        self.page.write_text("<button id='silent'>Submit</button><p>Idle</p>", encoding="utf8")
        self.save({"widths":[390], "pages":[{"path":"page.html", "flows":[
            {"name":"silent","steps":[{"click":"#silent","feedbackMs":100},{"expect":"p","text":"Idle"}]},
            {"name":"no change","steps":[{"click":"#silent"},{"expect":"p","text":"Done"}]},
            {"name":"bad selector","steps":[{"hover":"#silent"},{"expect":"#absent","visible":False}]}]}]})
        _, report = self.run_review(1)
        self.assertEqual([f["failed_step"] for f in report["flows"]], [1,2,2])

    def test_blank_and_external_assets(self):
        self.page.write_text("<!doctype html><body></body>", encoding="utf8")
        self.save({"widths":[390], "pages":[{"path":"page.html"}]})
        _, empty = self.run_review(1)
        self.assertIn("blank", {i["rule"] for i in empty["issues"]})
        self.page.write_text("<link rel='stylesheet' href='https://example.invalid/style.css'><p>Offline</p>", encoding="utf8")
        _, limited = self.run_review(1)
        self.assertEqual(limited["status"], "review")
        self.assertEqual(limited["untested"], ["page.html"])
        self.assertIn("offline", {i["rule"] for i in limited["issues"]})


if __name__ == "__main__":
    unittest.main(verbosity=2)
