import json, pathlib, subprocess, sys, tempfile, unittest

from profile_fixture import setUpModule

ROOT = pathlib.Path(__file__).resolve().parents[1]
DESIGN = ROOT / "scripts" / "design.py"

def verify(html):
    with tempfile.TemporaryDirectory() as d:
        p = pathlib.Path(d) / "page.html"
        p.write_text(html, encoding="utf-8")
        r = subprocess.run([sys.executable, str(DESIGN), "verify", str(p)],
                           capture_output=True, text=True, timeout=120)
        return r.returncode, r.stdout + r.stderr

HEAD = ('<!doctype html><html lang="zh-CN"><head>'
        '<meta name="viewport" content="width=device-width">'
        '<title>t</title></head>')

class RealProjectVerify(unittest.TestCase):
    def test_blank_page_reported(self):
        rc, out = verify(HEAD + "<body><div></div></body></html>")
        self.assertEqual(rc, 1)
        self.assertIn("blank page", out)

    def test_module_spa_shell_not_ok_at_other_widths(self):
        rc, out = verify(HEAD + '<body><div id="root"></div>'
                         '<script type="module" src="./app.js"></script>'
                         "</body></html>")
        self.assertEqual(rc, 1)
        self.assertIn("blank page", out)
        self.assertIn("shell only", out)
        self.assertNotIn("768px: ok", out)

    def test_offscreen_left_sr_only_not_overflow(self):
        rc, out = verify(HEAD + """<body><h1>标题</h1>
        <label for="q" style="position:absolute;left:-9999px">搜索</label>
        <input id="q" style="min-height:44px">
        <button style="min-height:44px;min-width:44px">确定</button>
        </body></html>""")
        self.assertNotIn("overflow", out)

def system(query):
    r = subprocess.run([sys.executable, str(DESIGN), "system", query, "-p", "Probe"],
                       capture_output=True, text=True, timeout=60)
    return r.returncode, r.stdout, r.stderr

class ColorWarnings(unittest.TestCase):
    def test_primary_equals_destructive_warns(self):
        _, _, err = system("food delivery restaurant app")
        self.assertIn("same colour family", err)

    def test_primary_merging_into_dark_background_warns(self):
        _, _, err = system("photo portfolio website dark")
        self.assertIn("merge into the page", err)

    def test_near_neutral_foreground_not_saturated(self):
        _, _, err = system("chat messaging app")
        self.assertNotIn("Foreground #0F172A is saturated", err)

    def test_dual_brand_note_only_for_app(self):
        # Prompt-matrix guardrail: app dual-brand stays note-only.
        _, _, err = system("saas analytics dashboard")
        self.assertNotIn("competing brand colours", err)

    def test_dark_border_replacement_lightens(self):
        _, _, err = system("fitness tracking app dark")
        self.assertIn("Border #374151", err)
        self.assertNotIn("use #0B0F13", err)

class LongSession(unittest.TestCase):
    def test_verify_advisory_collapses_when_unchanged(self):
        html = HEAD + """<body><h1>标题</h1>
        <button style="min-height:30px;min-width:60px">确定</button><button style="min-height:32px;min-width:70px">取消</button><label for="q">搜索</label><input id="q" style="min-height:34px">
        </body></html>"""
        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d) / "page.html"; p.write_text(html)
            def run():
                r = subprocess.run([sys.executable, str(DESIGN), "verify", str(p)],
                                   capture_output=True, text=True, timeout=120)
                return r.stderr
            first, second = run(), run()
            self.assertIn("warning", first)
            self.assertIn("same", second)
            self.assertIn("unchanged", second)
            self.assertLess(len(second), len(first))

import importlib.util
_spec = importlib.util.spec_from_file_location(
    "update_corpus", ROOT / "scripts" / "update_corpus.py")
uc = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(uc)

class CorpusUpdate(unittest.TestCase):
    def _patch_case(self, new_core):
        td = tempfile.TemporaryDirectory(); d = pathlib.Path(td.name)
        root = d / "root"
        (root / "upstream/ui-ux-pro-max/scripts").mkdir(parents=True)
        for sub in ("old/scripts", "new/scripts"):
            (d / sub).mkdir(parents=True)
        (root / "upstream/ui-ux-pro-max/scripts/core.py").write_text(
            "a=1\n_SYNONYM_CANDIDATE_RE=1\nlocal_extra=9\n")
        (root / "upstream/ui-ux-pro-max/scripts/design_system.py").write_text("page_content=1\n")
        (d / "old/scripts/core.py").write_text("a=1\n")
        (d / "old/scripts/design_system.py").write_text("page_content=1\n")
        (d / "new/scripts/core.py").write_text(new_core)
        (d / "new/scripts/design_system.py").write_text("page_content=1\n")
        return td, root, d

    def test_newline_variants_apply_both_patches(self):
        for newline in (b"\n", b"\r\n"):
            with self.subTest(end=newline), tempfile.TemporaryDirectory() as tmp:
                work = pathlib.Path(tmp)
                local = work / "root/upstream/ui-ux-pro-max/scripts"
                for folder in (local, work / "old/scripts", work / "new/scripts"):
                    folder.mkdir(parents=True)
                    for name, marker in uc.PATCH_MARKERS.items():
                        body = f"a=1\n{marker if folder == local else 'b'}=2\nc=3\nd=4\n"
                        if folder == work / "new/scripts":
                            body += "upstream=5\n"
                        (folder / name).write_bytes(body.encode().replace(b"\n", newline))
                uc.apply_local_patches(work / "root", work / "old", work / "new", work)
                for name, marker in uc.PATCH_MARKERS.items():
                    self.assertEqual((work / "new/scripts" / name).read_bytes(),
                                     f"a=1\n{marker}=2\nc=3\nd=4\nupstream=5\n".encode())

    def test_marker_absorbed_but_local_extra_aborts(self):
        td, root, d = self._patch_case("a=1\n_SYNONYM_CANDIDATE_RE=2\n")
        with td, self.assertRaises(ValueError):
            uc.apply_local_patches(root, d / "old", d / "new", d)

    def test_patch_conflict_aborts(self):
        td, root, d = self._patch_case("a=999\ndifferent\n")
        with td, self.assertRaises(ValueError):
            uc.apply_local_patches(root, d / "old", d / "new", d)

    def _fake_swap(self, d, name):
        base = d / name
        (base / "upstream/ui-ux-pro-max").mkdir(parents=True)
        (base / "references").mkdir(parents=True)
        (base / "scripts").mkdir(parents=True)
        (base / "upstream/ui-ux-pro-max/marker.txt").write_text(name)
        (base / "references/quick-reference.md").write_text(name)
        (base / "UPSTREAM.md").write_text(
            "Commit: " + "a" * 40 + " (vendored 2026-01-01)\n")
        (base / "scripts/design.py").write_text(
            '"references/quick-reference.md": "' + "0" * 64 + '"\n'
            'EXPECTED_DATA_HASH = "' + "0" * 64 + '"\n')
        return base

    def test_swap_rollback_and_backup_collision(self):
        with tempfile.TemporaryDirectory() as td:
            d = pathlib.Path(td)
            root, stage = self._fake_swap(d, "root"), self._fake_swap(d, "stage")
            (root / "scripts/design.py").write_text("drifted\n")
            with self.assertRaises(ValueError):
                uc.swap_in(root, stage)
            self.assertEqual(
                (root / "upstream/ui-ux-pro-max/marker.txt").read_text(), "root")
            # Repair and swap twice in the same second.
            (root / "scripts/design.py").write_text(
                '"references/quick-reference.md": "' + "0" * 64 + '"\n'
                'EXPECTED_DATA_HASH = "' + "0" * 64 + '"\n')
            stage = self._fake_swap(d, "stage2")
            uc.swap_in(root, stage)
            stage = self._fake_swap(d, "stage3")
            uc.swap_in(root, stage)
            self.assertEqual(
                (root / "upstream/ui-ux-pro-max/marker.txt").read_text(), "stage3")

    def test_smoke_gate_blocks_broken_stage(self):
        with tempfile.TemporaryDirectory() as td:
            d = pathlib.Path(td); root = d / "root"
            (root / "upstream/ui-ux-pro-max").mkdir(parents=True)
            (root / "references").mkdir(parents=True)
            (root / "scripts").mkdir(parents=True)
            (root / "references/quick-reference.md").write_text("hdr\n")
            (root / "UPSTREAM.md").write_text(
                "Commit: " + "a" * 40 + " (vendored 2026-01-01)\n")
            (root / "scripts/design.py").write_text(
                "import sys; sys.exit(1)\n"
                '# "references/quick-reference.md": "' + "0" * 64 + '"\n'
                'EXPECTED_DATA_HASH = "' + "0" * 64 + '"\n')
            vendored = d / "vendored"; (vendored / "data").mkdir(parents=True)
            with self.assertRaises(ValueError):
                uc.stage_and_smoke(root, vendored, b"hdr\nnew\n",
                                   "b" * 40, d / "work")
            self.assertEqual(
                (root / "references/quick-reference.md").read_text(), "hdr\n")

class McpCliConsistency(unittest.TestCase):
    def _mcp(self, calls):
        lines = [json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize",
                             "params": {"protocolVersion": "2024-11-05",
                                        "capabilities": {},
                                        "clientInfo": {"name": "t", "version": "0"}}})]
        for i, (name, args) in enumerate(calls):
            lines.append(json.dumps({"jsonrpc": "2.0", "id": 10 + i,
                                     "method": "tools/call",
                                     "params": {"name": name, "arguments": args}}))
        r = subprocess.run([sys.executable, "-I", "-X", "utf8",
                            str(ROOT / "scripts/mcp_server.py")],
                           input="\n".join(lines), capture_output=True,
                           text=True, timeout=120)
        return [json.loads(ln) for ln in r.stdout.splitlines() if ln.strip()]

    def test_search_without_domain_matches_cli(self):
        cli = subprocess.run([sys.executable, str(DESIGN), "search",
                              "dashboard spacing"],
                             capture_output=True, text=True, timeout=60)
        resp = self._mcp([("search_design", {"query": "dashboard spacing"})])[1]
        text = resp["result"]["content"][0]["text"]
        self.assertIn(cli.stdout.strip()[:200], text)
        self.assertIn("no --domain given", text)
        self.assertIn("[exit 0]", text)

    def test_search_both_domain_stack_errors(self):
        resp = self._mcp([("search_design", {"query": "button",
                                             "domain": "ux",
                                             "stack": "shadcn"})])[1]
        self.assertTrue(resp["result"]["isError"])


if __name__ == "__main__":
    unittest.main()
