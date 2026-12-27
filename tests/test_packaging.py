"""Exercise the actual ZIP layout without using a host's global configuration."""
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
BUILD = runpy.run_path(str(ROOT / "tools/package_skill.py"))["build"]


class Packaging(unittest.TestCase):
    def test_market_and_skill_share_runtime(self):
        with tempfile.TemporaryDirectory(prefix="设计 插件 ") as folder:
            work = Path(folder)
            skill, package = work/"skill.zip", work/"market.zip"
            BUILD(skill)
            BUILD(package, marketplace=True)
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
                    self.assertTrue(spec["args"][-1].startswith(prefix+"/"))
                    argv = spec["args"][:-1]+[str(root/spec["args"][-1][len(prefix)+1:])]
                    calls = [("initialize",dict(protocolVersion="2025-11-25")),
                             ("tools/list",{}), ("tools/call",dict(name="get_browser_settings",arguments={}))]
                    payload = "".join(json.dumps(dict(jsonrpc="2.0",id=i,method=m,params=p))+"\n"
                                      for i,(m,p) in enumerate(calls))
                    env = dict(os.environ, HOME=folder, USERPROFILE=folder, DESIGN_SERIAL="1")
                    proc = subprocess.run([sys.executable,*argv], cwd=work, env=env, input=payload,
                                          capture_output=True, encoding="utf8", timeout=25, check=True)
                    info, inventory, result = [json.loads(l)["result"] for l in proc.stdout.splitlines()]
                    self.assertEqual(info["serverInfo"]["version"], meta["version"])
                    self.assertEqual(len(inventory["tools"]), 10)
                    self.assertEqual(result["structuredContent"]["mode"], "serial")
                    if host == "antigravity":
                        for tool in inventory["tools"]:
                            self.assertLessEqual(len(f"mcp_{root.name}_{name}_{tool['name']}"), 64)
