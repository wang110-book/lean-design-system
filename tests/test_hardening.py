"""Regression cases for installation and acceptance evidence."""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from profile_fixture import setUpModule

ROOT = Path(__file__).resolve().parents[1]
ACCEPT = ROOT / "acceptance/redo-20261227"
spec = importlib.util.spec_from_file_location("install", ROOT / "scripts/install.py")
install = importlib.util.module_from_spec(spec)
spec.loader.exec_module(install)


class Installer(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="安装 case ")
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.config = self.home / "config.toml"
        self.entry = install.mcp_entry(self.home, "py -3")

    def test_windows_paths_and_launcher(self):
        for exe in (r"C:\Python312\python.exe", r"C:\Program Files\中文\python.exe"):
            entry = install.mcp_entry(self.home, exe)
            self.assertEqual(entry["command"], exe)
            self.assertEqual(entry["args"][0], "-I")
        self.assertEqual(self.entry["command"], "py")
        self.assertEqual(self.entry["args"][:2], ["-3", "-I"])

    def test_quoted_headers_and_nested_tables(self):
        for key in ('"lean-design-system"', "'lean-design-system'", "lean-design-system"):
            with self.subTest(key=key):
                other = '# [mcp_servers.lean-design-system]\n[mcp_servers.other]\ncommand = "keep"\n'
                block = install.toml_block(self.entry).replace(
                    "[mcp_servers.lean-design-system]", f'[ "mcp_servers" . {key} ] # comment')
                text = block + f'[mcp_servers.{key}.env]\nMODE="local"\n' + other
                self.config.write_bytes(text.encode())
                self.assertTrue(install.register_toml(self.config, self.entry, False))
                self.assertEqual(self.config.read_bytes(), text.encode())
                self.assertTrue(install.register_toml(self.config, None, False))
                self.assertEqual(install.parse_toml(self.config.read_text("utf8")),
                                 install.parse_toml(other))

    def test_uninstall_keeps_the_other_tables_and_refuses_ambiguous_edits(self):
        other = '[mcp_servers.other]\ncommand="keep"\n'
        raw = (other + install.toml_block(self.entry)
               + '[profiles.default]\nmodel="preserved"\n')
        self.config.write_bytes(raw.encode())
        self.assertTrue(install.register_toml(self.config, None, False))
        self.assertEqual(install.parse_toml(self.config.read_text("utf8")),
                         {"mcp_servers": {"other": {"command": "keep"}},
                          "profiles": {"default": {"model": "preserved"}}})
        ambiguous = b'mcp_servers.lean-design-system.command="custom"\n'
        self.config.write_bytes(ambiguous)
        self.assertFalse(install.register_toml(self.config, None, False))
        self.assertEqual(self.config.read_bytes(), ambiguous)

    def test_conflicting_command_invalid_and_inline_refused(self):
        for raw in ("[broken", "mcp_servers = {}", "mcp_servers = 3",
                    install.toml_block(dict(self.entry, command="different")),
                    install.toml_block(dict(self.entry, args=["-V", self.entry["args"][-1]]))):
            self.config.write_bytes(raw.encode())
            self.assertFalse(install.register_toml(self.config, self.entry, False))
            self.assertEqual(self.config.read_bytes(), raw.encode())

    def test_failure_before_replace_keeps_original(self):
        raw = b'# [mcp_servers.lean-design-system]\r\nmodel="test"\r\n'
        self.config.write_bytes(raw)
        with patch.object(install._shared, "replace_with_retry", side_effect=PermissionError):
            self.assertFalse(install.register_toml(self.config, self.entry, False))
        self.assertEqual(self.config.read_bytes(), raw)
        self.assertFalse(list(self.home.glob(".design-tmp-*")))
        self.assertTrue(install.register_toml(self.config, self.entry, False))
        self.assertTrue(self.config.read_bytes().startswith(raw))

    def test_real_cli_reinstall_upgrade_launch_uninstall(self):
        # Run a real MCP executable from a path with spaces, including on Windows.
        subprocess.run([sys.executable, "-m", "venv", "--without-pip", str(self.home / "venv")],
                       check=True, timeout=60)
        exe = self.home / "venv" / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
        cmd = [sys.executable, "-I", "-X", "utf8", str(ROOT / "scripts/install.py"),
               "--platform", "codex", "--home", str(self.home), "--python", str(exe)]
        def run(*extra, code=0):
            result = subprocess.run(cmd + list(extra), capture_output=True, timeout=60)
            self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        config = self.home / ".codex/config.toml"
        skill = self.home / ".codex/skills/lean-design-system"
        run("--dry-run")
        self.assertFalse(config.exists())
        self.assertFalse(skill.exists())
        run()
        raw = config.read_bytes()
        run()
        self.assertEqual(config.read_bytes(), raw)
        marker = skill / "old"
        marker.touch()
        run("--force", "--python", "other", code=1)
        self.assertTrue(marker.exists())
        run("--force")
        self.assertFalse(marker.exists())
        self.assertTrue(any(skill.parent.glob("*.bak-*/old")))
        entry = install.parse_toml(raw.decode())["mcp_servers"][install.SKILL_NAME]
        reply = subprocess.run([entry["command"], *entry["args"]],
                               input=(b'{"jsonrpc":"2.0","id":0,"method":"initialize","params":{"protocolVersion":"2025-11-25"}}\n'
                                      b'{"jsonrpc":"2.0","id":1,"method":"tools/list"}\n'),
                               timeout=30, capture_output=True, check=True)
        initialized, tools = map(json.loads, reply.stdout.splitlines())
        self.assertIn("result", initialized)
        self.assertIn("result", tools)
        self.assertIn("generate_system", {tool["name"] for tool in tools["result"]["tools"]})
        run("--uninstall")
        run("--uninstall")
        self.assertFalse(skill.exists())
        self.assertEqual(install.parse_toml(config.read_text("utf8")), {})


class Evidence(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.rows = [dict(task=task, build=build, skill_tokens=100 if build == "plugin" else 0,
                          command_output_tokens=50, file_read_tokens=60, screenshot_tokens=50,
                          output_tokens=2000, commands=5, iterations=2)
                     for task in ("H1", "H2", "H3") for build in ("plugin", "baseline")]

    def check(self, code, rows, scores="example-scores.json", run_id="demo"):
        costs = self.folder / "costs.json"
        costs.write_text(json.dumps(dict(costs=rows, run_id=run_id)), encoding="utf8")
        cmd = [sys.executable, "-B", "-I", "-X", "utf8", str(ACCEPT / "score.py")]
        if scores:
            path = self.folder / "scores.json"
            data = json.loads((ACCEPT / scores).read_bytes())
            path.write_text(json.dumps(dict(data, run_id="demo")), encoding="utf8")
            cmd.append(str(path))
        proc = subprocess.run(cmd + ["--costs", str(costs)], timeout=15,
                              encoding="utf8", capture_output=True)
        self.assertEqual(proc.returncode, code, proc.stdout + proc.stderr)
        self.assertEqual("B VERDICT: PASS" in proc.stdout, code == 0)
        self.assertNotIn("Traceback", proc.stderr)

    def test_empty_duplicate_missing_or_unmatched(self):
        for rows in ([], self.rows * 2, self.rows[:2], self.rows[:-1],
                     [dict(task=r["task"], build=r["build"]) for r in self.rows]):
            self.check(2, rows)
        self.check(2, self.rows, run_id="different")
        self.check(2, self.rows, run_id=None)

    def test_bad_counters(self):
        for value in (-1, False, 0.25, float("nan"), float("inf"), None):
            self.check(2, [dict(self.rows[0], commands=value), *self.rows[1:]])

    def test_section_a_and_cost_thresholds(self):
        self.check(0, self.rows)
        self.check(1, self.rows, scores=None)
        self.check(1, self.rows, scores="example-noisy-scores.json")
        # Baseline total is 2160 (overhead 160 + output 2000); 1.8x = 3888.
        # Plugin overhead is 260, so output_tokens 3628 hits exactly 1.8x (pass)
        # and 3629 exceeds 1.8x (fail).
        self.check(0, [dict(self.rows[0], output_tokens=3628), *self.rows[1:]])
        for change in (dict(commands=7), dict(iterations=3), dict(skill_tokens=6001),
                       dict(output_tokens=3629)):
            self.check(1, [dict(self.rows[0], **change), *self.rows[1:]])
