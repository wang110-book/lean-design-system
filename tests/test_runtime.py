"""End-to-end stdlib tests. Browser tests require Chromium or Chrome."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest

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
        self.assertIn("dashboard color palette", self.cli("search", "仪表盘 配色", "--domain", "color"))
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

    def test_all_seven_mcp_tools(self):
        calls = [
            ("validate_skill", {}, "local references ok"),
            ("search_design", {"query": "仪表盘 配色", "domain": "color"}, "dashboard color palette"),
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
        payload = "".join(json.dumps(dict(jsonrpc="2.0", **m), ensure_ascii=False) + "\n"
                          for m in messages)
        r = subprocess.run(MCP, cwd=self.root, input=payload, capture_output=True,
                           encoding="utf8", timeout=150, check=True)
        results = {m["id"]: m["result"] for m in map(json.loads, r.stdout.splitlines())}
        self.assertEqual({t["name"] for t in results[2]["tools"]}, {c[0] for c in calls})
        for i, (name, _, expected) in enumerate(calls, 3):
            with self.subTest(name=name):
                response = results[i]
                body = response["content"][0]["text"]
                self.assertFalse(response.get("isError"), body)
                self.assertIn(expected.lower(), body.lower())
        self.assertTrue((self.slug / "pages/设置.md").is_file())


if __name__ == "__main__":
    unittest.main(verbosity=2)
