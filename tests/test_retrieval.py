"""Unit tests for Stage 1 ranked retrieval, Draco-style constraints and MMR."""
from pathlib import Path
import sys
import unittest

from profile_fixture import setUpModule

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "upstream/ui-ux-pro-max/scripts")]

import core
import recommend
import retrieval


def top(query, domain, limit=3, raw=None):
    result = retrieval.rank(core, query, domain, limit, raw=raw or query)
    title = next(iter(retrieval.FIELDS[domain]))
    return [row[title] for row in result.get("results", [])]


class Retrieval(unittest.TestCase):
    def test_bm25f_and_morphology_ranking(self):
        self.assertIn("Productivity Tool", top("project management kanban board tasks", "product"))
        self.assertEqual(top("empty state first time user no data", "ux")[0], "Empty States")
        prop_hits = top("show proportions of 3 categories", "chart")
        self.assertTrue(prop_hits)
        self.assertIn(prop_hits[0], ("Part-to-Whole", "Proportional / Percentage"))
        self.assertNotEqual(prop_hits[0], "Compare Categories")
        self.assertEqual(top("minimalist interface no animation", "style")[0], "Minimalism & Swiss Style")

    def test_draco_style_chart_constraints(self):
        too_many_cats = top("compare 20 categories counts", "chart")
        self.assertNotIn("Compare Categories", too_many_cats)
        self.assertNotIn("Part-to-Whole", too_many_cats)

        too_many_series = top("8 series trend over time", "chart")
        self.assertNotIn("Trend Over Time", too_many_series)

        no_time = top("compare groups without time dimension", "chart")
        self.assertIn("Compare Categories", no_time)
        self.assertNotIn("Trend Over Time", no_time)

        self.assertEqual(top("overlapping tasks duration gantt schedule", "chart"), [])
        self.assertEqual(top("no time dimension exists", "chart"), [])

    def test_style_exclusions_and_exact_identity_guard(self):
        dark_excluded = retrieval.rank(core, "dark mode oled", "style", 3, raw="not dark")
        self.assertTrue(all(
            r.get("Dark Mode ✓") != "not-recommended"
            for r in dark_excluded.get("results", [])
        ))
        self.assertNotIn(
            "Dark Mode (OLED)",
            [r.get("Style Category") for r in dark_excluded.get("results", [])],
        )

        no_anim = top("motion-driven", "style", raw="motion-driven, no animation")
        self.assertNotIn("Motion-Driven", no_anim)
        self.assertNotIn("Kinetic Typography", no_anim)

        no_neon = top("cyberpunk ui", "style", raw="cyberpunk ui, no neon")
        self.assertNotIn("Cyberpunk UI", no_neon)

        no_grad = top("aurora ui", "style", raw="aurora ui, no gradient")
        self.assertNotIn("Aurora UI", no_grad)
        self.assertTrue(all("gradient" not in name.lower() and "aurora" not in name.lower() for name in no_grad))

    def test_mmr_diversity_and_recall_preservation(self):
        sched = top(
            "music festival event schedule artist lineup stage timetable personal itinerary conflicts",
            "product",
            limit=3,
        )
        self.assertEqual(sched[0], "Calendar & Scheduling App")
        self.assertEqual(len(sched), 3)

        self.assertEqual(top("compare categories counts", "chart")[0], "Compare Categories")
        self.assertEqual(top("team messaging", "product")[0], "Chat & Messaging App")

        saas = top("saas landing page", "style", limit=3)
        self.assertFalse("Minimalism & Swiss Style" in saas and "Exaggerated Minimalism" in saas)

    def test_low_confidence_abstention(self):
        for query, domain in (
            ("qwerty nonexistent", "product"),
            ("xyz chart", "chart"),
            ("xyz web user", "ux"),
            ("supplier records", "product"),
        ):
            with self.subTest(query=query, domain=domain):
                self.assertEqual(top(query, domain), [])

    def test_recommend_keeps_industry_lookup_with_visual_exclusions(self):
        def lookup(terms):
            result = retrieval.rank(core, terms, "product", 5, raw=terms)
            return tuple(row["Product Type"] for row in result.get("results", []))

        booking = recommend.decide(
            "hotel booking app, no animation",
            "hotel booking app, no animation",
            lookup,
        )
        self.assertEqual(booking["route"], "booking")
        self.assertIn("motion", booking["avoid"])
        self.assertIn("hotel", booking["seed"].lower())

        travel = recommend.decide(
            "travel agency landing page, no gradients",
            "travel agency landing page, no gradients",
            lookup,
        )
        self.assertEqual(travel["route"], "marketing")
        self.assertIn("gradient", travel["avoid"])
        self.assertNotEqual(travel["seed"].lower(), "saas")

    def test_chinese_search_terms_touch_and_proportion(self):
        import subprocess
        cli = [sys.executable, "-I", "-B", "-X", "utf8", str(ROOT / "scripts/design.py"), "search"]
        r_ux = subprocess.run(cli + ["触摸 目标 尺寸", "--domain", "ux", "-n", "3"],
                              capture_output=True, encoding="utf8", timeout=45)
        self.assertEqual(r_ux.returncode, 0, r_ux.stdout + r_ux.stderr)
        self.assertIn("Touch Target Size", r_ux.stdout)

        r_chart = subprocess.run(cli + ["占比 比例", "--domain", "chart", "-n", "3"],
                                 capture_output=True, encoding="utf8", timeout=45)
        self.assertEqual(r_chart.returncode, 0, r_chart.stdout + r_chart.stderr)
        self.assertTrue("Part-to-Whole" in r_chart.stdout or "Proportional / Percentage" in r_chart.stdout,
                        r_chart.stdout)
