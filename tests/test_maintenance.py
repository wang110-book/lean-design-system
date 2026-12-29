"""Release regression checks using disposable profiles and stdlib only."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

from profile_fixture import setUpModule

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "upstream/ui-ux-pro-max/scripts"),
                str(ROOT / "tools")]
import core
import recommend
import retrieval
import stage_upgrade
import package_skill

PY = [sys.executable, "-I", "-B", "-X", "utf8"]


class Maintenance(unittest.TestCase):
    def cli(self, *args, env=None):
        r = subprocess.run(PY + [str(ROOT / "scripts/design.py"), *args],
                           capture_output=True, encoding="utf8", env=env, timeout=120)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def test_brand_persist_matches_direct_and_dtcg(self):
        with tempfile.TemporaryDirectory() as tmp:
            args = ["system", "dark settings", "-p", "Ink", "--tokens", "css"]
            folder = Path(tmp) / "design-system/ink"
            for seed in ("#ea4712", "#024"):
                query = args + ["--brand", seed]
                css = self.cli(*query)
                self.cli(*query, "--persist", "-o", tmp, "--page", "登录", "--page", "设置",
                         *([] if seed == "#ea4712" else ["--force"]))
                actual = (folder / "tokens.css").read_text("utf8")
                color = json.loads((folder / "tokens.json").read_text("utf8"))["color"]
                self.assertEqual(len(color["brand"]), 11)
                self.assertEqual(len(color["state"]), 4)
                for group in ("brand", "state"):
                    prefix = "brand-" if group == "brand" else ""
                    for k, obj in color[group].items():
                        decl = f"--color-{prefix}{k}: {obj['$value']};"
                        self.assertEqual(css.count(decl), 1)
                        self.assertEqual(actual.count(decl), 1)
                self.assertEqual(actual.count("design-generation:"), 1)
                self.assertEqual(sorted(re.findall(r"--[\w-]+: [^;]+;", actual)),
                                 sorted(re.findall(r"--[\w-]+: [^;]+;", css)))

    def test_destination_does_not_select_screen(self):
        for q, route in [
            ("日程视图，附带一个回官网的链接", "schedule"),
            ("用户偏好设置，带有指向官网的链接", "settings"),
            ("a monitoring dashboard with a link to the company homepage", "monitor"),
            ("a link back to the website, in the checkout", "checkout"),
            ("inventory dashboard with website URL in sidebar footer", "dashboard"),
            ("官网，附带前往合作方网站的链接，展示登录和工作台", "marketing"),
            ("Product landing page for an admin dashboard with a homepage link", "marketing"),
            ("不要官网，给内部员工做库存管理后台", "admin"),
        ]:
            with self.subTest(q=q):
                self.assertEqual(recommend.decide(q, q, lambda _: None)["route"], route)

    def test_exclusive_limits_and_exact_counts(self):
        for q in ("4 data points", "only 4 data points", "exactly 4 points", "仅4个数据点"):
            self.assertEqual(retrieval._query_quantities(q), [("=", 4, "point")])
        for q, expected in [
            ("only 4 data points trend over time", "Trend Over Time"),
            ("only 20 points correlation x y scatter plot", "Correlation / Distribution"),
            ("compare 15 categories amounts", "Compare Categories"),
            ("trend over time for 6 series", "Trend Over Time"),
            ("forecast over time with a confidence band", "Time-Series Forecast"),
            ("tree map hierarchical nested data", "Hierarchical / Nested Data"),
        ]:
            with self.subTest(q=q):
                self.assertEqual(retrieval.rank(core, q, "chart", 3)["results"][0]["Data Type"], expected)

    def test_incompatible_substitutes_are_not_returned(self):
        for q in ("compare 16 categories amounts", "compare 8 categories percentages for pie chart",
                  "time intervals between start and finish on parallel lanes",
                  "trend over time with 7 series", "trend over time without a time dimension",
                  "only 3 points trend over time", "19 points correlation scatter plot"):
            with self.subTest(q=q):
                self.assertEqual(retrieval.rank(core, q, "chart", 3)["results"], [])

    def test_optional_missing_cache_keeps_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = dict(os.environ, HF_HUB_CACHE=tmp, DESIGN_SEMANTIC_MODEL="missing/model",
                       DESIGN_RERANK_MODEL="missing/other")
            args = ["search", "phone touch spacing", "--domain", "ux", "--json"]
            normal = json.loads(self.cli(*args))
            data = json.loads(self.cli(*args, "--rerank", env=env))
            self.assertIn("semantic_note", data)
            self.assertEqual(normal["results"], data["results"])

    def test_noisy_import_and_failed_inference(self):
        script = """
from unittest.mock import patch
import sys, json
sys.path[:0] = ['scripts', 'upstream/ui-ux-pro-max/scripts']
import retrieval, semantic
def noisy(*a, **k):
    print("simulated import noise")
    raise RuntimeError("broken local dependency")
with patch.object(semantic, "semantic_rank", noisy):
    retrieval.main()
"""
        args = dict(query="color contrast", domain="ux", limit=2, semantic=True, json=True)
        r = subprocess.run(PY + ["-c", script], input=json.dumps(args), cwd=ROOT,
                           capture_output=True, encoding="utf8", timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("simulated import noise", r.stderr)
        data = json.loads(r.stdout)
        self.assertIn("lexical", data["semantic_note"])
        self.assertTrue(data["results"])

    def test_semantic_timeout_retries_once_offline(self):
        script = """
import sys, subprocess, json
from unittest.mock import patch
sys.path.insert(0, "scripts")
import design
expected = subprocess.CompletedProcess([], 0, '{"results": [], "count": 0}', '')
with patch.object(design, 'run_capture', side_effect=[subprocess.TimeoutExpired([],60),expected]) as call:
    res = design._ranked_search("query","ux",1,True,semantic=True)
    assert [c.kwargs['use_site'] for c in call.call_args_list] == [True,False]
    assert '60s' in json.loads(res.stdout)['semantic_note']
"""
        r = subprocess.run(PY + ["-c", script], cwd=ROOT, capture_output=True, encoding="utf8", timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_versioned_stage_does_not_remove_live_worker(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            old = folder / "cache/0.9.0/worker.py"
            old.parent.mkdir(parents=True)
            old.write_text("legacy")
            bundle = folder / "bundle"
            for name, obj in package_skill.plugin_files("python").items():
                path = bundle / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(json.dumps(obj))
            scripts = bundle / "skills/lean-design-system/scripts"
            scripts.mkdir(parents=True)
            for name in ("browser_settings", "design", "mcp_server"):
                (scripts / f"{name}.py").write_text("pass")
            dest = stage_upgrade.stage(bundle, folder / "cache")
            self.assertEqual(dest.name, package_skill.VERSION)
            self.assertEqual(stage_upgrade.stage(bundle, folder / "cache"), dest)
            (scripts / "design.py").write_text("changed")
            with self.assertRaises(ValueError):
                stage_upgrade.stage(bundle, folder / "cache")
            self.assertEqual(old.read_text(), "legacy")

    def test_destination_relations_not_just_nearby_verbs(self):
        for q, want in (
            ("An open source landing page for a dashboard", "marketing"),
            ("A link management website with login", "marketing"),
            ("Dashboard with a button to the company homepage", "dashboard"),
            ("账户设置，附带官网超链接", "settings"),
            ("链接分析工具的落地页，含登录入口", "marketing"),
            ("Marketing site for a team scheduler, link to partner website", "marketing"),
        ):
            with self.subTest(query=q):
                self.assertEqual(recommend.decide(q, q, lambda _: None)["route"], want)

    def test_time_interval_role(self):
        for query in ("trend at regular time intervals", "line chart sampled at random time intervals",
                      "show measurements over time with unequal time intervals"):
            self.assertEqual(retrieval.rank(core, query, "chart", 3)["results"][0]["Data Type"],
                             "Trend Over Time", query)
        for query in ("timeline of overlapping tasks at fixed time intervals",
                      "start and finish times per employee on a timeline"):
            self.assertFalse(retrieval.rank(core, query, "chart", 3)["results"], query)

    def test_count_intervals_against_corpus(self):
        # Exercise all integer bounds around the threshold, both word orders.
        for constraint in ("Categories > 15", "more than 15 categories"):
            limit, = retrieval._numeric_constraints(constraint)
            for n in range(13, 18):
                for op, excluded in (("=", n > 15), (">=", n > 15), (">", n >= 15),
                                     ("<=", False), ("<", False)):
                    self.assertEqual(retrieval._excluded_count((op, n, "category"), limit), excluded)
        for q, op in (("不超过6个系列", "<="), ("不少于6条曲线", ">="),
                      ("no more than 6 time series", "<="), ("no fewer than 6 series", ">="),
                      ("≥6 series", ">="), ("≤6 series", "<=")):
            self.assertEqual(retrieval._query_quantities(q), [(op, 6, "series")])
        self.assertEqual(retrieval._query_quantities("12 quarterly readings and 8 data series"),
                         [("=", 12, "point"), ("=", 8, "series")])
        self.assertEqual(retrieval._query_quantities("2025, only 3 monthly observations"),
                         [("=", 3, "point")])

    def test_counts_apply_to_modified_units_and_replacements(self):
        for q in ("compare 16 product categories", "trend over time for 7 time series",
                  "hierarchical sunburst for 4 hierarchy levels", "line chart with 3 readings",
                  "compare 21 store categories, no hierarchy or distributions"):
            self.assertFalse(retrieval.rank(core, q, "chart", 3)["results"], q)
