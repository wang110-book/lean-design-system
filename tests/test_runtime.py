"""End-to-end stdlib tests. Browser tests require Chromium or Chrome."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest

from profile_fixture import setUpModule

ROOT = Path(__file__).resolve().parents[1]
PY = [sys.executable, "-I", "-X", "utf8"]
CLI = PY + [str(ROOT / "scripts/design.py")]
MCP = PY + [str(ROOT / "scripts/mcp_server.py")]
QUERY = "analytics dashboard operations metrics data visualization"


class Runtime(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="设计 项目 ")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.ds = self.root / "design-system"
        self.slug = self.ds / "中文-应用"
        self.master = self.slug / "MASTER.md"
        self.pending = self.ds / ".persist-中文-应用.pending"
        self.persist = ["system", QUERY, "-p", "中文 应用", "--persist", "-o", str(self.root)]

    def cli(self, *args, code=0):
        r = subprocess.run(CLI + list(args), cwd=self.root, capture_output=True,
                           encoding="utf-8", timeout=100)
        self.assertNotIn("Traceback", r.stderr)
        self.assertEqual(r.returncode, code, r.stdout + r.stderr)
        return r.stdout + r.stderr

    def test_chinese_and_invalid_input(self):
        self.assertIn("dashboard color palette", self.cli("search", "仪表盘 配色", "--domain", "color", "--verbose"))  # translation shown inline
        self.cli("system", QUERY, "--page", "home", code=2)
        self.cli(*self.persist, "--page", "NUL", code=2)
        self.assertFalse(self.ds.exists())

    def test_save_update_and_backup(self):
        args = [*self.persist, "--page", "首页", "--page", "配置", "--designmd"]
        self.cli(*args)
        design = self.root / "DESIGN.md"
        self.assertIn("中文", design.read_text("utf8"))
        design.write_text("手动修改", encoding="utf8")
        original = self.master.read_bytes()
        self.cli(*args, code=2)
        self.assertEqual(original, self.master.read_bytes())
        changed = [*args, "--density", "9"]
        self.cli(*self.persist, "--density", "9", code=2)
        self.assertEqual(original, self.master.read_bytes())
        self.cli(*changed, "--force")
        self.assertEqual(next(self.root.glob("DESIGN.md.bak-*")).read_text("utf8"), "手动修改")
        self.assertNotEqual(original, self.master.read_bytes())
        self.assertFalse(self.pending.exists())

    def test_tokens_and_no_overwrite(self):
        self.cli(*self.persist, "--tokens", "dtcg")
        self.assertTrue(json.loads((self.slug / "tokens.json").read_text("utf8")))
        self.master.write_text(self.master.read_text("utf8") + "\n人工编辑", encoding="utf8")
        self.cli(*self.persist, code=1)
        self.assertIn("人工编辑", self.master.read_text("utf8"))

    def test_concurrent_writer_and_interrupted_recovery(self):
        flags = ["--page", "first", "--page", "second", "--page", "third", "--tokens", "css"]
        proc = subprocess.Popen(CLI + self.persist + flags, cwd=self.root,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            deadline = time.monotonic() + 25
            while not self.pending.exists() and proc.poll() is None and time.monotonic() < deadline:
                time.sleep(.01)
            self.assertTrue(self.pending.exists())
            self.assertIn("another persist", self.cli(*self.persist, "--force", code=2))
            first = self.slug / "pages/first.md"
            while not first.exists() and proc.poll() is None and time.monotonic() < deadline:
                time.sleep(.01)
            self.assertTrue(first.exists())
            self.assertIsNone(proc.poll())
        finally:
            proc.kill()
            proc.communicate(timeout=15)
        self.assertTrue(self.pending.exists())
        self.cli(*self.persist, code=2)
        self.cli(*self.persist, "--force", code=2)
        self.cli(*self.persist, *flags, "--force")
        self.assertFalse(self.pending.exists())
        generation = (self.slug / ".generation").read_text("utf8").strip()
        self.assertTrue(generation)
        for path in [self.master, self.slug / "tokens.css",
                     *(self.slug / "pages" / f"{p}.md" for p in ("first", "second", "third"))]:
            self.assertIn(generation, path.read_text("utf8"))

    def test_directory_boundary(self):
        self.cli("system", QUERY, "-p", "Demo", "--persist", "-o", str(ROOT / "scripts"), code=2)
        target = self.root / "other"
        target.mkdir()
        if os.name == "nt":
            subprocess.run(["cmd.exe", "/d", "/c", "mklink", "/J", str(self.ds), str(target)],
                           check=True, capture_output=True)
        else:
            self.ds.symlink_to(target, target_is_directory=True)
        self.cli(*self.persist, code=2)
        self.assertEqual(list(target.iterdir()), [])

    def test_bad_mobile_page(self):
        bad = ROOT / "acceptance/probe-eval/cases/c4-bad-overflow.html"
        result = self.cli("verify", str(bad), code=1)
        self.assertIn("viewport 390px", result)
        self.assertIn("768px: ok", result)

    def test_abstain_before_writing(self):
        for query in ("qzhwupkkbzqp", "dark mode and light mode settings", "浅色赛博朋克后台"):
            with self.subTest(query=query):
                result = self.cli("system", query, *self.persist[2:], "--page", "first",
                                  "--page", "second", "--designmd", code=1)
                self.assertRegex(result, "no match|conflict")
                self.assertFalse(self.ds.exists())
                self.assertFalse((self.root / "DESIGN.md").exists())

    def test_workflow_overrides_and_exports(self):
        args = ["system", "深色 Rhino 插件参数面板，禁止动效", *self.persist[2:]]
        self.cli(*args, "--motion", "10", "--page", "设置", "--page", "登录",
                 "--tokens", "css")
        master = self.master.read_text("utf8")
        self.assertIn("Plugin Panel / Property Inspector", master)
        self.assertIn("Fluent 2", master)
        self.assertNotIn("transition: all", master)
        self.assertNotIn("### Motion", master)
        for name, pattern in (("设置", "Settings"), ("登录", "Authentication")):
            text = (self.slug / "pages" / (name + ".md")).read_text("utf8")
            self.assertIn(pattern, text)
            self.assertNotIn("Hero", text)
        tokens = json.loads((self.slug / "tokens.json").read_text("utf8"))
        self.assertEqual(tokens["duration"]["fast"]["$value"], "0ms")
        self.assertIn("--duration-slow: 0ms", (self.slug / "tokens.css").read_text("utf8"))
        self.cli(*args, "--motion", "10", "--page", "设置", "--page", "登录",
                 "--force", "--designmd")
        design = (self.root / "DESIGN.md").read_text("utf8")
        for expected in ("Plugin Panel", "Fluent 2", "Grouped parameters", "0ms"):
            self.assertIn(expected, design)
        self.assertNotIn("120/180/280ms", design)

    def test_constraints_win_over_dials(self):
        out = self.cli("system", "不要深色和玻璃拟态，扁平化的财务仪表盘，禁用动画",
                       "--variance", "10", "--density", "10", "--motion", "10",
                       "--verbose")  # recommendation shown inline
        self.assertIn("Flat Design", out)
        self.assertIn("Analytics Dashboard", out)
        self.assertIn("mode: light", out)
        self.assertIn("Static feedback", out)
        self.assertNotIn("### Motion", out)
        self.assertIn("Product Landing Page", self.cli("system", "ERP dashboard landing page",
                                                        "--density", "10"))

    def test_design_tools_and_settings_discovery(self):
        calls = [
            ("validate_skill", {}, "local references ok"),
            ("search_design", {"query": "仪表盘 配色", "domain": "color"}, "color"),  # translation prompt inline in result
            ("list_registries", {"keyword": "动效"}, "Magic UI"),
            ("get_reference", {"keyword": "craft"}, "craft"),
            ("generate_system", {"query": QUERY, "project_name": "中文 应用", "persist": True,
                                 "output_dir": str(self.root), "pages": ["首页", "设置"]}, "MASTER.md"),
            ("get_master_section", {"path": str(self.master), "section": "color"}, "#"),
            ("verify_page", {"path": str(ROOT / "acceptance/landing-fix/blind/page-a.html")}, "verify passed"),
        ]
        messages = [
            dict(id=1, method="initialize", params=dict(protocolVersion="2025-06-18",
                 capabilities={}, clientInfo=dict(name="smoke", version="1"))),
            dict(method="notifications/initialized"), dict(id=2, method="tools/list"),
        ]
        for i, (name, args, _) in enumerate(calls, 3):
            messages.append(dict(id=i, method="tools/call", params=dict(name=name, arguments=args)))
        messages.append(dict(id=11, method="tools/call", params=dict(name="review_ui", arguments={
            "path": str(ROOT / "acceptance/probe-eval/cases/c4-bad-overflow.html")})))
        messages.append(dict(id=10, method="tools/call", params=dict(
            name="generate_system", arguments={"query": "zzxqvxx", "project_name": "Reject",
                                               "persist": True, "output_dir": str(self.root)})))
        payload = "".join(json.dumps(dict(jsonrpc="2.0", **m), ensure_ascii=False) + "\n"
                          for m in messages)
        r = subprocess.run(MCP, cwd=self.root, input=payload, capture_output=True,
                           encoding="utf8", timeout=150, check=True)
        results = {m["id"]: m["result"] for m in map(json.loads, r.stdout.splitlines())}
        self.assertEqual({t["name"] for t in results[2]["tools"]},
                         {c[0] for c in calls} | {"review_ui", "get_browser_settings", "set_browser_mode",
                                                 "check_plugin_update", "apply_plugin_update", "get_report"})
        self.assertFalse(results[11]["isError"])
        state = results[11]["structuredContent"]
        self.assertEqual(state["status"], "findings")
        self.assertTrue(Path(state["reportPath"]).is_file())
        self.assertEqual(results[9]["structuredContent"]["status"], "pass")
        review = results[11]["content"][0]["text"]
        self.assertIn("overflow", review)
        self.assertIn("report.json", review)
        self.assertIn("[exit 1]", review)
        for i, (name, _, expected) in enumerate(calls, 3):
            with self.subTest(name=name):
                response = results[i]
                body = response["content"][0]["text"]
                self.assertFalse(response.get("isError"), body)
                self.assertIn(expected.lower(), body.lower())
        self.assertIn("Analytics Dashboard", self.master.read_text("utf8"))
        self.assertIn("Settings", (self.slug / "pages/设置.md").read_text("utf8"))
        self.assertTrue(results[10]["isError"])
        self.assertIn("no match", results[10]["content"][0]["text"])
        self.assertFalse((self.ds / "reject").exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
