"""Exercise the actual ZIP layout without using a host's global configuration."""
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile

from profile_fixture import setUpModule, profile, environment

ROOT = Path(__file__).resolve().parents[1]


def build_snapshot(work):
    """Test the working files, including edits and extracted source archives.

    Use the real builder with a disposable Git index. Keep the release
    builder's dirty-tree check and the developer's index untouched.
    """
    source = work / "source"
    source.mkdir()
    for name in (*runpy.run_path(str(ROOT / "tools/package_skill.py"))["FILES"], "assets"):
        path = ROOT / name
        if path.is_dir():
            shutil.copytree(path, source / name, symlinks=True,
                            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        else:
            shutil.copy2(path, source / name)
    (source / "tools").mkdir()
    script = source / "tools/package_skill.py"
    shutil.copy2(ROOT / "tools/package_skill.py", script)
    shutil.copy2(ROOT / ".gitattributes", source)
    for command in (["init", "-q", "--template="], ["add", "-f", "."]):
        subprocess.run(["git", *command], cwd=source, check=True)
    return runpy.run_path(str(script))["build"]


class Packaging(unittest.TestCase):
    def test_market_and_skill_share_runtime(self):
        with tempfile.TemporaryDirectory(prefix="设计 插件 ") as folder:
            work = Path(folder)
            skill, package = work/"skill.zip", work/"market.zip"
            with environment(GIT_DIR=None, GIT_WORK_TREE=None, GIT_INDEX_FILE=None):
                build = build_snapshot(work)
                build(skill)
                build(package, marketplace=True)
            with zipfile.ZipFile(package) as market, zipfile.ZipFile(skill) as plain:
                for name in plain.namelist():
                    self.assertEqual(plain.read(name), market.read("lean-design-system/skills/" + name))
                self.assertFalse(any(n.endswith((".pyw", ".lnk", ".pyc")) for n in market.namelist()))
                market.extractall(work)
            for index in ("marketplace.json", ".agents/plugins/marketplace.json"):
                entry = json.loads((work/index).read_bytes())["plugins"][0]
                source = entry["source"]
                self.assertEqual(source if isinstance(source, str) else source["path"], "./lean-design-system")
            root = work/"lean-design-system"
            self.assertTrue((root/"assets/logo.svg").is_file())
            ag_allowed = {"name", "displayName", "version", "description", "author",
                          "repository", "homepage", "logo", "suggestedPrompts", "disabled"}
            ag_root = json.loads((root/"plugin.json").read_bytes())
            ag_dot = json.loads((root/".antigravity-plugin/plugin.json").read_bytes())
            self.assertEqual(ag_root, ag_dot)
            self.assertTrue(set(ag_root).issubset(ag_allowed))
            self.assertEqual(ag_root["logo"], "assets/logo.svg")
            self.assertEqual(len(ag_root["suggestedPrompts"]), 3)
            cx_meta = json.loads((root/".codex-plugin/plugin.json").read_bytes())
            self.assertEqual(cx_meta["license"], "MIT")
            self.assertTrue(cx_meta["keywords"])
            self.assertEqual(cx_meta["interface"]["displayName"], "Lean Design System")
            self.assertEqual(cx_meta["interface"]["composerIcon"], "./assets/logo.svg")
            self.assertEqual(len(cx_meta["interface"]["defaultPrompt"]), 3)
            zc_meta = json.loads((root/".zcode-plugin/plugin.json").read_bytes())
            self.assertEqual(zc_meta["license"], "MIT")
            self.assertIn("zh-CN", zc_meta["description_i18n"])
            self.assertEqual(zc_meta["skills"], "./skills")
            self.assertEqual(zc_meta["mcpServers"], "./.zcode-plugin/mcp.json")
            zc_surface = zc_meta["ui"]["surfaces"][0]
            self.assertEqual(zc_surface["server"], "lean-ui")
            self.assertEqual(zc_surface["resourceUri"], "ui://lean-design-system/settings.html")
            inst_mf = json.loads((root/".lean-design-system-installed-manifest.json").read_bytes())
            self.assertEqual(inst_mf["schemaVersion"], 1)
            self.assertEqual(inst_mf["version"], ag_root["version"])
            self.assertEqual(inst_mf["layout"], "plugin")
            self.assertIn("skills/lean-design-system/scripts/plugin_update.py", inst_mf["files"])
            formats = (("codex", ".codex-plugin/mcp.json", "."),
                       ("antigravity", "mcp_config.json", "${PLUGIN_ROOT}"),
                       ("zcode", ".zcode-plugin/mcp.json", "${ZCODE_PLUGIN_ROOT}"))
            for host, manifest, prefix in formats:
                with self.subTest(host=host):
                    meta = json.loads((root/f".{host}-plugin/plugin.json").read_bytes())
                    self.assertEqual(meta["name"], root.name)
                    if host != "antigravity":
                        self.assertEqual(meta["mcpServers"], "./"+manifest)
                    servers = json.loads((root/manifest).read_bytes())["mcpServers"]
                    [(name, spec)] = servers.items()
                    self.assertEqual(spec["command"], "python")
                    argv = spec["args"].copy()
                    self.assertTrue(argv[-3].startswith(prefix+"/"))
                    self.assertEqual(argv[-2:], ["--plugin-host",host])
                    argv[-3] = str(root/argv[-3][len(prefix)+1:])
                    calls = [("initialize",dict(protocolVersion="2025-11-25")),
                             ("tools/list",{}), ("tools/call",dict(name="get_browser_settings",arguments={}))]
                    payload = "".join(json.dumps(dict(jsonrpc="2.0",id=i,method=m,params=p))+"\n"
                                      for i,(m,p) in enumerate(calls))
                    env = dict(os.environ, **profile(folder), DESIGN_SERIAL="1")
                    proc = subprocess.run([sys.executable,*argv], cwd=work, env=env, input=payload,
                                          capture_output=True, encoding="utf8", timeout=25, check=True)
                    info, inventory, result = [json.loads(l)["result"] for l in proc.stdout.splitlines()]
                    self.assertEqual(info["serverInfo"]["version"], meta["version"])
                    self.assertEqual(len(inventory["tools"]), 13)
                    self.assertEqual(result["structuredContent"]["mode"], "serial")
                    self.assertEqual(result["structuredContent"]["hostInfo"]["host"], host)
                    source = result["structuredContent"]["source"]
                    self.assertEqual((source["kind"], source["host"], source["service"]),
                                     ("plugin", host, name))
                    self.assertNotEqual(name, root.name)
                    # A copied worker with no matching package must never claim native provenance.
                    spoof = work/"mcp_server.py"
                    spoof.write_bytes(Path(argv[-3]).read_bytes())
                    spoof.with_name("browser_settings.py").write_bytes(Path(argv[-3]).with_name("browser_settings.py").read_bytes())
                    spoof.with_name("plugin_update.py").write_bytes(Path(argv[-3]).with_name("plugin_update.py").read_bytes())
                    spoof.with_name("_shared.py").write_bytes(Path(argv[-3]).with_name("_shared.py").read_bytes())
                    argv[-3] = str(spoof)
                    replay = subprocess.run([sys.executable,*argv], cwd=work, env=env, input=payload,
                                            capture_output=True, encoding="utf8", timeout=25, check=True)
                    denied = json.loads(replay.stdout.splitlines()[-1])["result"]
                    self.assertEqual(denied["structuredContent"]["source"]["kind"], "unverified")
                    if host == "antigravity":
                        for tool in inventory["tools"]:
                            self.assertLessEqual(len(f"mcp_{root.name}_{name}_{tool['name']}"), 64)
