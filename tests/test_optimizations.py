"""Equivalence tests for the performance paths, with no timing assertions."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from profile_fixture import setUpModule

ROOT = Path(__file__).resolve().parents[1]
CLI = [sys.executable, "-I", "-X", "utf8", str(ROOT / "scripts/design.py")]
spec = importlib.util.spec_from_file_location("search_core", ROOT / "upstream/ui-ux-pro-max/scripts/core.py")
core = importlib.util.module_from_spec(spec)
spec.loader.exec_module(core)


class Optimizations(unittest.TestCase):
    def test_synonym_gate_preserves_order_and_boundaries(self):
        def exhaustive(text):
            text = core._ARABIC_DIACRITICS_RE.sub("", text)
            for rule, replacement in core._SYNONYM_RULES:
                text = rule.sub(replacement, text)
            return text

        for term in core._SYNONYMS:
            for text in (term, term.upper(), f"A{term}_1", f"界面{term}页面", f"nav/{term} dark-mode"):
                self.assertEqual(core._normalize(text), exhaustive(text), text)

    def test_bm25_scores_are_exact_including_duplicates_and_ties(self):
        model = core.BM25()
        model.fit(["green blue", "green red blue", "blue green", "red", "", "blue blue"])
        for q in ("", "unknown", "unknown green", "blue red blue green", "red blue green red"):
            expected = []
            for i, tf in enumerate(model._term_freqs):
                score = 0
                for term in model.tokenize(q):
                    if term in model.idf:
                        freq = tf.get(term, 0)
                        denom = freq + model.k1*(1-model.b + model.b*model.doc_lengths[i]/model.avgdl)
                        score += model.idf[term]*(freq*(model.k1+1))/denom
                expected.append((i, score))
            expected.sort(key=lambda pair: pair[1], reverse=True)
            self.assertEqual(json.dumps(model.score(q)), json.dumps(expected))

    def invoke(self, *args, serial=None, code=0):
        env = os.environ.copy()
        if serial is None:
            env.pop("DESIGN_SERIAL", None)
        else:
            env["DESIGN_SERIAL"] = "1" if serial else "0"
        r = subprocess.run(CLI + list(args), cwd=ROOT, encoding="utf8",
                           capture_output=True, timeout=205, env=env)
        self.assertEqual(r.returncode, code, r.stdout + r.stderr)
        return r

    def test_token_warnings_match_markdown(self):
        args = ["system", "saas dashboard analytics", "-p", "Design", "--verbose"]  # in-role advisories inline
        md = self.invoke(*args)
        self.assertIn("warning:", md.stderr)
        css = self.invoke(*args, "--tokens", "css")
        dtcg = self.invoke(*args, "--tokens", "dtcg")
        self.assertEqual(md.stderr, css.stderr)
        self.assertEqual(md.stderr, dtcg.stderr)
        self.assertIn("--color-background", css.stdout)
        self.assertIn("duration", json.loads(dtcg.stdout))

    def test_multi_page_includes_workflow_and_unknown_page_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            args = ["system", "bakery", "-p", "Studio", "--persist", "-o", tmp,
                    "--page", "login", "--page", "seasonal", "--page", "设置"]
            self.invoke(*args)
            pages = Path(tmp) / "design-system/studio/pages"
            self.assertIn("Authentication", (pages/"login.md").read_text("utf8"))
            self.assertIn("Settings", (pages/"设置.md").read_text("utf8"))
            self.assertIn("**Generated:**", (pages/"seasonal.md").read_text("utf8"))
            contents = {p: p.read_bytes() for p in pages.iterdir()}
            for data in contents.values():
                self.assertNotIn(b"\r\r\n", data)
                self.assertEqual(data.count(b"<!-- design-generation:"), 1)
                self.assertEqual(data.count(b"<!-- design-page:"), 1)
            self.invoke(*args, code=1)
            self.assertEqual(contents, {p: p.read_bytes() for p in pages.iterdir()})

    def test_serial_and_parallel_findings_and_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/"sample.html").write_text(
                "<!doctype html><h1>Review</h1><p style='width:910px'>Overflow</p>"
                "<button onclick=\"this.textContent='OK'\">Go</button>", "utf8")
            plan = root/"case.json"
            plan.write_text(json.dumps({"widths": [768,390,1280], "pages": [{
                "path":"sample.html","flows":[{"name":"click","steps":[
                    {"click":"button"},{"expect":"button","text":"OK"}]}]}]}), "utf8")
            reports = []
            for serial in (True, False, None):
                r = self.invoke("review", str(plan), serial=serial, code=1)
                path = Path(r.stdout.splitlines()[1].removeprefix("Report: "))
                reports.append(json.loads(path.read_text("utf8")))
            self.assertEqual(reports[0], reports[1])
            self.assertEqual(reports[0], reports[2])
            self.assertEqual([v["width"] for v in reports[1]["views"]], [768,390,1280])
            self.assertTrue(all(flow["passed"] for flow in reports[1]["flows"]))
            self.assertEqual([i["width"] for i in reports[1]["issues"] if i["rule"]=="overflow"], [768,390])

    def test_verify_axe_is_active_by_default(self):
        r = self.invoke("verify", "acceptance/probe-eval/cases/c5-bad-contrast-tiny.html", code=1)
        self.assertIn("axe[serious] color-contrast", r.stdout + r.stderr)

    def test_verify_retries_busy_profiles_even_on_failure(self):
        r = subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", "-c", """
import os, sys
from unittest.mock import Mock, patch
sys.path.insert(0, os.path.abspath('scripts'))
import design
busy, ready = Mock(), Mock()
busy.cleanup.side_effect = [PermissionError(), None]
def probe(path, delayed):
    delayed.extend([busy, ready])
    raise SystemExit(2)
with patch.object(design, '_verify_page', probe), patch.object(design.time, 'sleep'):
    try:
        design.cmd_verify('sample.html')
    except SystemExit as exc:
        assert exc.code == 2
    else:
        raise AssertionError('lost failure')
assert busy.cleanup.call_count == 2
ready.cleanup.assert_called_once()
"""], cwd=ROOT, capture_output=True, encoding="utf8", timeout=20)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_catalog_rechecked_even_if_metadata_matches(self):
        # The CLI sets process-wide stream and import guards. Isolate it.
        r = subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", "-c", """
import os, sys, tempfile
from pathlib import Path
sys.path.insert(0, os.path.abspath('scripts'))
import design
with tempfile.TemporaryDirectory() as tmp:
    design.ROOT = tmp
    csv = Path(tmp) / 'upstream/ui-ux-pro-max/data/example.csv'
    csv.parent.mkdir(parents=True)
    csv.write_bytes(b'abc')
    batch = {}
    before = design._catalog_digest(batch)
    assert design._catalog_digest(batch) == before
    stamp = csv.stat()
    csv.write_bytes(b'xyz')
    os.utime(csv, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
    design._catalog_digest(batch, verify=True)
"""], cwd=ROOT, capture_output=True, encoding="utf8", timeout=20)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("catalog changed", r.stderr)

    def test_review_source_recheck_and_uncached_fallback(self):
        runtime = Path.home() / ".cache/lean-design-system/review-v1"
        worker = runtime / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        python = os.environ.get("DESIGN_REVIEW_PYTHON") or (str(worker) if worker.is_file() else sys.executable)
        r = subprocess.run([python, "-I", "-B", "-X", "utf8", "-c", """
import os, sys, tempfile
from pathlib import Path
sys.path.insert(0, os.path.abspath('scripts'))
from review import ReviewInputs
with tempfile.TemporaryDirectory() as tmp:
    page = Path(tmp).resolve() / 'index.html'
    for limit in (0, 10):
        page.write_bytes(b'first')
        stamp = page.stat()
        inputs = ReviewInputs(limit)
        assert inputs.load(page) == b'first'
        assert (page in inputs.assets) == bool(limit)
        page.write_bytes(b'other')
        os.utime(page, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
        try:
            if limit:
                assert inputs.load(page) == b'first'
                inputs.verify()
            else:
                inputs.load(page)
        except ValueError as e:
            assert 'Source changed' in str(e)
        else:
            raise AssertionError('accepted changed source')
"""], cwd=ROOT, capture_output=True, encoding="utf8", timeout=20)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
