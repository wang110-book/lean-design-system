"""Run settings requests in a temporary profile without opening the user's browser."""
import subprocess
import sys
import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from profile_fixture import setUpModule, profile, environment

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("browser_settings", ROOT / "scripts/browser_settings.py")
settings = importlib.util.module_from_spec(spec)
spec.loader.exec_module(settings)


class Settings(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "test" / "browser-mode"

    def test_default_legacy_and_saved_precedence(self):
        with patch.object(settings, "preference_path", return_value=self.path), environment(DESIGN_SERIAL=None):
            self.assertFalse(settings.allow_parallel())
            self.assertFalse(self.path.parent.exists())
            os.environ["DESIGN_SERIAL"] = "0"
            with patch.object(os, "cpu_count", return_value=8):
                self.assertTrue(settings.allow_parallel())
                settings.save(self.path, "serial")
                self.assertFalse(settings.allow_parallel())
                settings.save(self.path, "parallel")
                self.assertTrue(settings.allow_parallel())
                self.path.write_bytes(b"parallel" + b" " * 512)
                self.assertFalse(settings.allow_parallel())
                self.assertEqual(settings.preference(self.path), ("serial", True))
            settings.save(self.path, "parallel")
            with patch.object(os, "cpu_count", return_value=2):
                self.assertFalse(settings.allow_parallel())

    def test_no_rewrite_or_partial_save(self):
        settings.save(self.path, "serial")
        with patch.object(os, "replace", side_effect=PermissionError):
            settings.save(self.path, "serial")
            with self.assertRaises(PermissionError):
                settings.save(self.path, "parallel")
        self.assertEqual(self.path.read_bytes(), b"serial\n")
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_stdio_settings_and_resource(self):
        calls = [("initialize", {"protocolVersion":"2025-11-25",
                                 "clientInfo":{"name":"ZCode Desktop","version":"4.2.0"}}),
                 ("tools/list", {}),
                 ("resources/list", {}),
                 ("resources/read", {"uri":"file:///not-allowed"}),
                 ("resources/read", {"uri":"ui://lean-design-system/settings.html"})]
        for mode in (None, "other", "parallel", None, "serial"):
            calls.append(("tools/call", dict(name="set_browser_mode" if mode else "get_browser_settings",
                                            arguments={"mode":mode} if mode else {})))
        payload = "".join(json.dumps(dict(id=i, jsonrpc="2.0", method=m, params=p))+"\n"
                          for i,(m,p) in enumerate(calls))
        home = str(self.path.parent.parent)
        env = dict(os.environ, **profile(home), DESIGN_SERIAL="1")
        r = subprocess.run([sys.executable,"-I","-X","utf8",str(ROOT/"scripts/mcp_server.py")],
                           cwd=home, env=env, input=payload, capture_output=True,
                           encoding="utf8", timeout=20, check=True)
        rows = [json.loads(line) for line in r.stdout.splitlines()]
        self.assertIn("resources",rows[0]["result"]["capabilities"])
        tools = {t["name"]: t for t in rows[1]["result"]["tools"]}
        entrypoints = tools["get_browser_settings"]["_meta"]["com.google.antigravity/ui"]["entrypoints"]
        self.assertIn({"type": "aux_pane", "title": "设计系统"}, entrypoints)
        self.assertIn({"type": "global", "title": "设计系统"}, entrypoints)
        for tool_name in ("get_browser_settings", "set_browser_mode", "check_plugin_update", "apply_plugin_update"):
            self.assertIn("app", tools[tool_name]["_meta"]["ui"]["visibility"])
        view = rows[4]["result"]["contents"][0]
        self.assertEqual(rows[2]["result"]["resources"][0]["uri"], view["uri"])
        self.assertEqual(view["_meta"]["ui"]["prefersBorder"], False)
        self.assertIn("ui/initialize", view["text"])
        self.assertIn("ui/notifications/host-context-changed", view["text"])
        self.assertIn("updateDialog", view["text"])
        self.assertIn("check_plugin_update", view["text"])
        self.assertIn("apply_plugin_update", view["text"])
        self.assertIn('version:"' + rows[0]["result"]["serverInfo"]["version"] + '"', view["text"])
        self.assertNotIn("@@PLUGIN_VERSION@@", view["text"])
        self.assertNotIn("fetch(", view["text"])
        self.assertEqual(rows[3]["error"]["code"], -32002)
        self.assertEqual(rows[6]["error"]["code"], -32602)
        self.assertEqual(rows[5]["result"]["structuredContent"]["source"]["kind"], "standalone")
        self.assertEqual(rows[5]["result"]["structuredContent"]["hostInfo"]["host"], "zcode")
        self.assertEqual([rows[i]["result"]["structuredContent"]["mode"] for i in (5,7,8,9)],
                         ["serial","parallel","parallel","serial"])
        legacy = Path(home) / ".config/lean-design-system/browser-mode"
        expected = legacy
        if os.name == "nt":
            self.assertFalse(legacy.exists())
            expected = Path(env["APPDATA"]) / "lean-design-system/browser-mode"
        self.assertEqual(expected.read_bytes(), b"serial\n")

    def test_saved_setting_overrides_legacy_without_modifying_it(self):
        with environment(**profile(self.path.parent)):
            legacy = settings._legacy_path()
            current = settings.preference_path()
            legacy.parent.mkdir(parents=True)
            legacy.write_bytes(b"parallel\n")
            self.assertEqual(settings.preference(current), ("parallel", False))
            settings.save(current, "serial")
            self.assertEqual(settings.preference(current), ("serial", False))
            if os.name == "nt":
                self.assertNotEqual(current, legacy)
                self.assertEqual(legacy.read_bytes(), b"parallel\n")
                self.assertTrue(current.is_relative_to(os.environ["APPDATA"]))


if __name__ == "__main__":
    unittest.main()
