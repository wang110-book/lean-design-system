"""Browser-level review contracts. Exercise only disposable local pages."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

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
