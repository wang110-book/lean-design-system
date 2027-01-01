"""Tests for incremental GitHub updater (scripts/plugin_update.py) and MCP flow."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from profile_fixture import setUpModule, profile

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("plugin_update", ROOT / "scripts" / "plugin_update.py")
UPD = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(UPD)


def _sha(data):
    return UPD._sha256(data)


def _make_manifest(version, files_map, *, root="", notes="Bug fixes"):
    entries = {}
    for rel, raw in files_map.items():
        norm = UPD.normalized_content(raw, rel)
        entries[rel] = {"sha256": _sha(norm), "size": len(norm)}
    return {
        "schemaVersion": 1,
        "root": root,
        "version": version,
        "tag": f"v{version}",
        "generatedAt": "2027-01-01T00:00:00Z",
        "notes": notes,
        "files": entries,
    }


def _make_fake_fetch(tags, manifests, blobs):
    def fake_fetch(url, headers=None, timeout=20):
        if "/tags?" in url:
            body = json.dumps([{"name": t} for t in tags]).encode("utf-8")
            return {"ok": True, "status": 200, "headers": {}, "body": body}
        if url.endswith("/update-manifest.json"):
            for tag, mf in manifests.items():
                if f"/{tag}/" in url:
                    return {"ok": True, "status": 200, "headers": {}, "body": json.dumps(mf).encode("utf-8")}
            return {"ok": False, "status": 404, "headers": {}, "body": b""}
        for (tag, rel), data in blobs.items():
            if f"/{tag}/" in url and url.endswith("/" + rel):
                return {"ok": True, "status": 200, "headers": {}, "body": data}
        return {"ok": False, "status": 404, "headers": {}, "body": b""}
    return fake_fetch


def _seed_native_plugin(root, version="1.2.5", skill_files=None):
    skill_files = skill_files or {
        "SKILL.md": b"# skill v1\n",
        "README.md": b"# readme v1\n",
        "scripts/design.py": b"print('v1')\n",
        "scripts/obsolete.py": b"# untouched old\n",
        "scripts/user_edited.py": b"# original old\n",
    }
    logo = b"<svg>v1</svg>\n"
    readme = b"# readme v1\n"
    ag = {"name": "lean-design-system", "version": version}
    cx = {"name": "lean-design-system", "version": version, "mcpServers": "./.codex-plugin/mcp.json"}
    zc = {"name": "lean-design-system", "version": version, "mcpServers": "./.zcode-plugin/mcp.json"}
    mcp_ag = {"mcpServers": {"ui": {"command": "C:/custom/python.exe", "args": ["custom"]}}}
    mcp_cx = {"mcpServers": {"lean-ui": {"command": "C:/custom/python.exe", "args": ["custom"]}}}
    mcp_zc = {"mcpServers": {"lean-ui": {"command": "C:/custom/python.exe", "args": ["custom"]}}}

    for rel, data in (
        ("plugin.json", json.dumps(ag).encode()),
        (".antigravity-plugin/plugin.json", json.dumps(ag).encode()),
        (".codex-plugin/plugin.json", json.dumps(cx).encode()),
        (".zcode-plugin/plugin.json", json.dumps(zc).encode()),
        ("mcp_config.json", json.dumps(mcp_ag).encode()),
        (".codex-plugin/mcp.json", json.dumps(mcp_cx).encode()),
        (".zcode-plugin/mcp.json", json.dumps(mcp_zc).encode()),
        ("assets/logo.svg", logo),
        ("README.md", readme),
    ):
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)

    installed_files = {
        "assets/logo.svg": {"source": "assets/logo.svg", "sha256": _sha(logo), "size": len(logo)},
        "README.md": {"source": "README.md", "sha256": _sha(readme), "size": len(readme)},
    }
    for rel, data in skill_files.items():
        p = root / "skills" / "lean-design-system" / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
        installed_files[f"skills/lean-design-system/{rel}"] = {
            "source": rel, "sha256": _sha(data), "size": len(data),
        }
    (root / UPD.INSTALLED_MANIFEST).write_text(
        json.dumps({"schemaVersion": 1, "version": version, "tag": f"v{version}",
                    "layout": "plugin", "files": installed_files}, indent=2) + "\n",
        encoding="utf-8",
    )


class PluginUpdateTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_semver_and_path_safety(self):
        self.assertEqual(UPD.compare_semver("1.2.5", "1.2.5"), 0)
        self.assertEqual(UPD.compare_semver("1.10.0", "1.2.9"), 1)
        self.assertEqual(UPD.compare_semver("1.2.4", "1.2.5"), -1)
        with self.assertRaises(ValueError):
            UPD.compare_semver("v1.2.5", "1.2.5")

        for bad in ("../escape.py", "/abs.py", "a/../../b", "a\x00b", "C:/win.py", ""):
            self.assertIsNone(UPD.safe_rel(bad))
            with self.assertRaises(ValueError):
                UPD.safe_join(self.root, bad)

        bad_mf = {
            "schemaVersion": 1,
            "version": "1.3.0",
            "files": {"../evil.py": {"sha256": "a" * 64, "size": 1}},
        }
        self.assertIsNone(UPD.validate_manifest(bad_mf))

    def test_layout_detection_protects_source_repo(self):
        self.assertEqual(UPD.detect_plugin_layout(ROOT), "source")
        res = UPD.prepare_plugin_update(plugin_root=ROOT)
        self.assertTrue(res["ok"])
        self.assertFalse(res["updatable"])
        self.assertEqual(res["reason"], "source-repo")
        self.assertIsNone(res["planToken"])

        empty = self.root / "empty"
        empty.mkdir()
        self.assertEqual(UPD.detect_plugin_layout(empty), "unknown")

        skill = self.root / "skill"
        (skill / "scripts").mkdir(parents=True)
        (skill / "SKILL.md").write_text("# skill", encoding="utf-8")
        (skill / "scripts" / "design.py").write_text("# cli", encoding="utf-8")
        self.assertEqual(UPD.detect_plugin_layout(skill), "skill")

        native = self.root / "native"
        _seed_native_plugin(native)
        self.assertEqual(UPD.detect_plugin_layout(native), "plugin")

    def test_incremental_plan_crlf_and_kept_local(self):
        native = self.root / "plugin"
        _seed_native_plugin(native)
        # Modify user_edited.py locally (must be preserved in keptLocal)
        (native / "skills/lean-design-system/scripts/user_edited.py").write_bytes(b"# user custom\n")
        # Write CRLF variant of SKILL.md (must count as unchanged when remote is LF)
        (native / "skills/lean-design-system/SKILL.md").write_bytes(b"# skill v1\r\n")

        new_files = {
            "SKILL.md": b"# skill v1\n",
            "scripts/design.py": b"print('v2')\n",
            "scripts/new_mod.py": b"# brand new\n",
            "assets/logo.svg": b"<svg>v1</svg>\n",
            "README.md": b"# readme v2\n",
        }
        mf = _make_manifest("1.3.0", new_files, notes="Added new_mod")
        blobs = {("v1.3.0", k): v for k, v in new_files.items()}
        fake = _make_fake_fetch(["v1.2.5", "v1.3.0"], {"v1.3.0": mf}, blobs)

        prep = UPD.prepare_plugin_update(plugin_root=native, host_info={"host": "zcode"}, fetch_fn=fake)
        self.assertTrue(prep["ok"], prep)
        self.assertEqual(prep["status"], "update-available")
        self.assertEqual(prep["counts"]["added"], 1)
        # design.py + README.md (inside skills/ and root mirror)
        self.assertEqual(prep["counts"]["updated"], 3)
        self.assertEqual(prep["counts"]["deleted"], 1)
        self.assertEqual(prep["counts"]["keptLocal"], 1)
        self.assertTrue(prep["planToken"])

        applied = UPD.apply_prepared_update(prep["planToken"], host_info={"host": "zcode"})
        self.assertTrue(applied["ok"], applied)
        self.assertTrue(applied["applied"])
        self.assertEqual(applied["version"], "1.3.0")
        self.assertEqual(applied["hostName"], "ZCode")
        self.assertEqual((native / "skills/lean-design-system/scripts/design.py").read_bytes(), b"print('v2')\n")
        self.assertEqual((native / "skills/lean-design-system/scripts/new_mod.py").read_bytes(), b"# brand new\n")
        self.assertFalse((native / "skills/lean-design-system/scripts/obsolete.py").exists())
        self.assertEqual((native / "skills/lean-design-system/scripts/user_edited.py").read_bytes(), b"# user custom\n")
        self.assertEqual((native / "README.md").read_bytes(), b"# readme v2\n")

        # All native plugin manifests bumped; ZCode ui.surfaces added; MCP custom python preserved!
        for rel in UPD.NATIVE_MANIFEST_PATHS:
            self.assertEqual(json.loads((native / rel).read_bytes())["version"], "1.3.0")
        zc = json.loads((native / ".zcode-plugin/plugin.json").read_bytes())
        self.assertEqual(zc["ui"]["surfaces"][0]["resourceUri"], "ui://lean-design-system/settings.html")
        for mcp_rel, key in (("mcp_config.json", "ui"), (".codex-plugin/mcp.json", "lean-ui"), (".zcode-plugin/mcp.json", "lean-ui")):
            self.assertEqual(
                json.loads((native / mcp_rel).read_bytes())["mcpServers"][key]["command"],
                "C:/custom/python.exe",
            )

        # Replay of consumed token must be rejected
        replay = UPD.apply_prepared_update(prep["planToken"], host_info={"host": "zcode"})
        self.assertFalse(replay["ok"])
        self.assertEqual(replay["reason"], "invalid-token")

    def test_tampered_token_stale_plan_sha_mismatch_and_rollback(self):
        native = self.root / "plugin"
        _seed_native_plugin(native)
        new_files = {
            "SKILL.md": b"# skill v2\n",
            "scripts/design.py": b"print('v2')\n",
            "assets/logo.svg": b"<svg>v1</svg>\n",
            "README.md": b"# readme v1\n",
        }
        mf = _make_manifest("1.3.0", new_files)
        blobs = {("v1.3.0", k): v for k, v in new_files.items()}
        fake = _make_fake_fetch(["v1.3.0"], {"v1.3.0": mf}, blobs)

        # Tampered token
        bad = UPD.apply_prepared_update("abc.00000000000000000000000000000000")
        self.assertFalse(bad["ok"])
        self.assertEqual(bad["reason"], "invalid-token")

        # Stale plan when directory changes after check
        prep = UPD.prepare_plugin_update(plugin_root=native, fetch_fn=fake)
        (native / "skills/lean-design-system/scripts/design.py").write_bytes(b"# changed mid-flight\n")
        stale = UPD.apply_prepared_update(prep["planToken"])
        self.assertFalse(stale["ok"])
        self.assertEqual(stale["reason"], "plan-stale")

        # Reset and test SHA-256 mismatch
        (native / "skills/lean-design-system/scripts/design.py").write_bytes(b"print('v1')\n")
        bad_blobs = dict(blobs)
        bad_blobs[("v1.3.0", "scripts/design.py")] = b"CORRUPTED\n"
        bad_fetch = _make_fake_fetch(["v1.3.0"], {"v1.3.0": mf}, bad_blobs)
        prep2 = UPD.prepare_plugin_update(plugin_root=native, fetch_fn=bad_fetch)
        corrupt = UPD.apply_prepared_update(prep2["planToken"])
        self.assertFalse(corrupt["ok"])
        self.assertIn("SHA-256", corrupt["message"])
        self.assertEqual((native / "skills/lean-design-system/scripts/design.py").read_bytes(), b"print('v1')\n")

        # Atomic rollback when second write fails
        calls = {"n": 0}
        real_write = UPD._atomic_write_bytes

        def flaky_write(abs_path, data):
            calls["n"] += 1
            if calls["n"] == 2:
                raise OSError("disk full")
            real_write(abs_path, data)

        rb = UPD.apply_plugin_update(plugin_root=native, tag="v1.3.0", fetch_fn=fake, _write_fn=flaky_write)
        self.assertFalse(rb["ok"])
        self.assertTrue(rb["rolledBack"])
        # Original files intact
        self.assertEqual((native / "skills/lean-design-system/SKILL.md").read_bytes(), b"# skill v1\n")
        self.assertEqual((native / "skills/lean-design-system/scripts/design.py").read_bytes(), b"print('v1')\n")
        self.assertTrue((native / "skills/lean-design-system/scripts/obsolete.py").exists())

    def test_mcp_stdio_update_tools_source_and_bad_token(self):
        calls = [
            ("initialize", {"protocolVersion": "2025-11-25", "clientInfo": {"name": "Codex", "version": "1.0"}}),
            ("tools/call", {"name": "check_plugin_update", "arguments": {}}),
            ("tools/call", {"name": "apply_plugin_update", "arguments": {"planToken": "bad.token"}}),
        ]
        payload = "".join(
            json.dumps({"id": i, "jsonrpc": "2.0", "method": m, "params": p}) + "\n"
            for i, (m, p) in enumerate(calls)
        )
        env = dict(os.environ, **profile(self.root))
        r = subprocess.run(
            [sys.executable, "-I", "-X", "utf8", str(ROOT / "scripts/mcp_server.py")],
            cwd=self.root, env=env, input=payload, capture_output=True, encoding="utf8", timeout=20, check=True,
        )
        rows = [json.loads(ln) for ln in r.stdout.splitlines()]
        chk = rows[1]["result"]["structuredContent"]
        self.assertTrue(chk["ok"])
        self.assertFalse(chk["updatable"])
        self.assertEqual(chk["reason"], "source-repo")
        bad = rows[2]["result"]["structuredContent"]
        self.assertFalse(bad["ok"])
        self.assertEqual(bad["reason"], "invalid-token")


if __name__ == "__main__":
    unittest.main()
