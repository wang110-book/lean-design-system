"""Incomplete source is not a compliance verdict. Repairs are transactional."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from profile_fixture import setUpModule

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "acceptance/delivery")]
import _shared
import repair


class Integrity(unittest.TestCase):
    def test_cutoff_and_optional_closings(self):
        for page in ('<main><img src="x', '<script>if (x)', '<style>.ok {',
                     '<!-- not closed', '<textarea>pending', '<div><div>one</div>'):
            self.assertTrue(_shared.incomplete_html(page), page)
        for page in ('<html><body><p>Text', '<ul><li>one<li>two</ul>',
                     '<script>const x = "<div>";</script><p>ok',
                     '<textarea><div></textarea>', '<input placeholder="a > b">',
                     '<svg><path d="M 0 0"/></svg>', '<!-- <main> -->'):
            self.assertIsNone(_shared.incomplete_html(page), page)

    def test_verify_and_review_reject_before_render(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp) / 'partial.html'
            p.write_text('<main><button>Click</button></main><script>let n =', 'utf8')
            for verb in ('verify', 'review'):
                r = subprocess.run([sys.executable, '-I', '-B', '-X', 'utf8',
                                    str(ROOT/'scripts/design.py'), verb, str(p)],
                                   encoding='utf8', capture_output=True, timeout=60)
                self.assertEqual(r.returncode, 2, r.stdout+r.stderr)
                self.assertIn('unfinished <script>', r.stderr)
                self.assertNotIn('px: ok', r.stdout)

    def test_missing_browser_results_are_never_green(self):
        # Importing the CLI changes argv and environment, so isolate this test.
        code = """
import sys,json
from unittest.mock import Mock
sys.path.insert(0,'scripts')
import design
run=Mock(returncode=0)
for payload in ['not json', '{}', 'null', '{"issues":[]}']:
    assert design._probe_result(run,Mock(group=lambda _:payload),390)[0] is None
def reply(width, issues):
    return Mock(group=lambda _:json.dumps(dict(width=width,issues=issues,warnings=[])))
assert design._probe_result(run,None,390)[0] is None
assert design._probe_result(run,reply(500,[]),390)[0] is None
for s in ('axe error: aborted','geometry check error: failed'):
    assert design._probe_result(run,reply(390,[s]),390)[0] is None
assert design._probe_result(run,reply(390,['contrast']),390)[0]['issues']==['contrast']
run.returncode=1
assert design._probe_result(run,reply(390,[]),390)[0] is None
"""
        r = subprocess.run([sys.executable, '-I', '-B', '-X', 'utf8', '-c', code],
                           cwd=ROOT, encoding='utf8', capture_output=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)


class Transaction(unittest.TestCase):
    def test_one_targeted_retry_with_independent_replay(self):
        def probe(html):
            return {w: dict(checks=[dict(name="submit", passed="saved" in html)],
                            errors=["undefined"] if "broken" in html else [],
                            viewport=dict(overflow=0)) for w in ["390","1280"]}
        calls = []
        def fix(html, report):
            calls.append(report)
            return '{"patches":[{"old":"broken","new":"saved"}]}'
        def run(fn, code=0):
            return repair.recover("<html><main>", "CONTINUE\nbroken</main></html>",
                                  incomplete=_shared.incomplete_html, probe=probe, fix=fn, verify=lambda _: code)
        html, history = run(fix)
        self.assertEqual(html, "<html><main>saved</main></html>")
        self.assertEqual(len(calls), 1)
        self.assertEqual(len(history), 2)
        self.assertIsNone(run(fix, 1)[0])
        self.assertIsNone(run(fix, 2)[0])
        self.assertEqual(len(calls), 2)
        self.assertIsNone(run(lambda *_: "NO_CHANGE")[0])
        self.assertIsNone(run(lambda *_: "invalid")[0])

    page = '<html><button>Open</button></html>'

    def apply(self, reply, *, draft=None):
        return repair.candidate(self.page if draft is None else draft, reply,
                                continuation=draft is not None, incomplete=_shared.incomplete_html)

    def test_strict_patches_and_literal_source(self):
        js = r"<script>const p=/\d+/;const s='\"';</script>"
        page, n = self.apply('<<<<<<< SEARCH\nOpen\n=======\n'+js+'\n>>>>>>> REPLACE')
        self.assertEqual((page, n), (self.page.replace('Open', js), 1))
        self.assertEqual(self.apply('NO_CHANGE'), (self.page, 0))
        self.assertEqual(self.apply('{"patches":[{"old":"Open","new":"Close"}]}')[1], 1)

    def test_bad_batch_is_rejected_in_full(self):
        first = dict(old='Open',new='Changed')
        for reply in (json.dumps(dict(patches=[first,dict(old='missing',new='x')])),
                      json.dumps(dict(patches=[first]*13)),
                      '{"patches":[],"patches":[]}', r'{"patches":[{"old":"Open","new":"\q"}]}',
                      '<<<<<<< SEARCH\nbutton\n=======\na\n>>>>>>> REPLACE',
                      '<<<<<<< SEARCH\nOpen\n=======\nEdit',
                      '<<<<<<< SEARCH\nOpen\n=======\n<script>\n>>>>>>> REPLACE'):
            with self.assertRaises(ValueError):
                self.apply(reply)

    def test_continuation_preserves_original_bytes(self):
        tail = '<html><main id="'
        fixed, n = self.apply('CONTINUE\ncontent">Saved</main></html>', draft=tail)
        self.assertTrue(fixed.startswith(tail))
        self.assertEqual(n, 1)
        for suffix in ('CONTINUE\n<html></html>', 'CONTINUE\nx', 'x"></main></html>'):
            with self.assertRaises(ValueError):
                self.apply(suffix, draft=tail)

    def test_no_silent_regressions(self):
        def view(a,b,overflow=0,errors=()):
            return {'390':dict(checks=[dict(name='one',passed=a),dict(name='two',passed=b)],
                               viewport=dict(overflow=overflow),errors=errors)}
        before = view(True,False)
        self.assertFalse(repair.regressions(before,view(True,True)))
        for after in ({},view(False,True),view(True,True,4),view(True,True,errors=['exception'])):
            self.assertTrue(repair.regressions(before,after))

