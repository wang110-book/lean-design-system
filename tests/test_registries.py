"""Merged registry directory: curated six + cached official directory."""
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
CLI = [sys.executable, "-I", "-X", "utf8", str(ROOT / "scripts/design.py")]


class Registries(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.cache = self.root / "registries-directory.json"
        entries = [{"name": f"@dir{i}", "homepage": f"https://example.com/{i}",
                    "url": "https://example.com/r/{name}.json",
                    "description": "chart widgets for dashboards"}
                   for i in range(30)]
        entries.append({"name": "@magicui", "homepage": "https://magicui.design",
                        "url": "https://magicui.design/r/{name}.json",
                        "description": "directory copy must not duplicate curated"})
        self.cache.write_text(json.dumps(
            {"fetched_at": time.time(), "source": "test", "entries": entries}),
            encoding="utf8")

    def cli(self, *args, cache=None, code=0):
        env = dict(os.environ, DESIGN_REGISTRIES_CACHE=str(cache or self.cache))
        r = subprocess.run(CLI + ["registries", *args], cwd=self.root,
                           capture_output=True, encoding="utf-8",
                           timeout=60, env=env)
        self.assertNotIn("Traceback", r.stderr)
        self.assertEqual(r.returncode, code, r.stdout + r.stderr)
        return r

    def test_corrupt_cache_is_refreshed_when_online(self):
        import importlib.util
        from unittest.mock import patch
        spec = importlib.util.spec_from_file_location("fetch", ROOT / "scripts/registries_fetch.py")
        fetch = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(fetch)
        self.cache.write_bytes(b"[]")
        entries = [dict(name="@demo", url="", description="", homepage="")]
        with patch.object(fetch, "fetch_directory", return_value=entries) as request:
            self.assertEqual(fetch.load_directory(self.cache), (entries, "fresh"))
            self.assertEqual(fetch.load_directory(self.cache), (entries, "cache"))
            request.assert_called_once()

    def test_corrupt_cache_falls_back_offline(self):
        for raw in ("[]", "null", "{}", "{", '{"entries": 7,"fetched_at":1}',
                    '{"entries":[{"name":"@dir"}],"fetched_at":NaN}',
                    '{"entries":[false],"fetched_at":1}'):
            with self.subTest(raw=raw):
                self.cache.write_text(raw, encoding="utf8")
                result = self.cli("--offline")
                self.assertIn("6 merged", result.stdout)
                self.assertIn("curated only", result.stdout)

    def test_merged_counts_and_curated_marked(self):
        r = self.cli()
        self.assertIn("36 merged", r.stdout)  # 6 curated + 30 directory
        self.assertIn("[* curated]", r.stdout)
        self.assertIn("+30 directory registries not listed", r.stdout)
        self.assertLessEqual(len(r.stdout.splitlines()), 9)
        self.assertEqual(r.stderr.strip(), "")

    def test_keyword_covers_directory_and_caps(self):
        r = self.cli("chart")
        self.assertIn("of 36 merged", r.stdout)
        self.assertIn("@dir0", r.stdout)
        self.assertIn("[directory]", r.stdout)
        self.assertIn("licence unknown", r.stdout)
        self.assertLessEqual(len(r.stdout.splitlines()), 23)
        self.assertRegex(r.stdout, r"\+\d+ more; narrow the keyword")
        self.assertEqual(r.stderr.strip(), "")

    def test_exact_namespace_and_no_duplicate_curated(self):
        r = self.cli("@magicui")
        self.assertEqual(r.stdout.count("@magicui"), 2)  # name line + install
        self.assertIn("[* curated]", r.stdout)
        r = self.cli("@dir7")
        self.assertIn("1 of 36 merged", r.stdout)

    def test_offline_no_cache_falls_back_to_curated_with_one_tip(self):
        missing = self.root / "no-cache.json"
        r = self.cli("--offline", cache=missing)
        self.assertIn("6 merged", r.stdout)
        self.assertIn("curated only", r.stdout)
        self.assertEqual(len([l for l in r.stderr.splitlines() if l.strip()]), 1)
        self.assertIn("curated six only", r.stderr)
        r = self.cli("chart", "--offline", cache=missing)
        self.assertIn("1 of 6 merged", r.stdout)

    def test_no_match_exit_1(self):
        r = self.cli("zzqxnomatch", code=1)
        self.assertIn("no registry matched", r.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
