"""Palette near-collision tip + shared colour/tokeniser helpers.

Attack basis (2026-12-27): 16-category batch, cross-category
Primary hue collisions in 13/120 pairs; within one palette,
Primary vs Accent/CTA identical or <15 degrees in real queries
(dental, bakery, water, road trip, sustainable, sports) with no
warning. Secondary is analogous by design (164/194 upstream
rows) and must stay silent, as must a near-neutral dark Primary
with a blue Accent (ride-hailing).
"""
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import unittest

from profile_fixture import setUpModule

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "_shared", ROOT / "scripts/_shared.py")
shared = importlib.util.module_from_spec(spec)
spec.loader.exec_module(shared)


class AlternativeColour(unittest.TestCase):
    def test_alternative_meets_hue_and_contrast_bar(self):
        for hexv in ("0EA5E9", "92400E", "0891B2", "D97706",
                     "059669", "DC2626", "F97316", "2563EB",
                     "EC4899", "7C3AED", "F59E0B", "0D9488"):
            for bg in ("FFFFFF", "F0F9FF", "0F0F23", "1F2937"):
                hue = shared.hsl_of(hexv)[0]
                alt = shared.distinguishable_alternative(hexv, hue, bg)
                self.assertIsNotNone(alt, (hexv, bg))
                alt_hex, dist, ratio = alt
                actual = shared.hue_distance(
                    shared.hsl_of(alt_hex)[0], hue)
                self.assertGreaterEqual(actual, 40, (hexv, bg, alt))
                self.assertGreaterEqual(
                    shared.contrast_ratio(alt_hex, bg), 4.5,
                    (hexv, bg, alt))
                self.assertGreaterEqual(ratio, 4.5)


class SystemArgTokens(unittest.TestCase):
    def test_pages_rest_and_terminator(self):
        pages, rest, opts, pos, term, toks = shared.system_arg_tokens(
            ["saas dashboard", "-p", "X", "--page", "home",
             "--page=about", "--tokens", "css", "--", "--force"])
        self.assertEqual(pages, ["home", "about"])
        self.assertEqual(opts, {"project": "X", "tokens": "css"})
        self.assertEqual(pos, ["saas dashboard", "--force"])
        self.assertEqual(rest[term], "--")
        self.assertEqual([rest[i] for i in sorted(toks)],
                         ["--tokens", "css"])

    def test_value_flag_consumes_flag_like_value(self):
        pages, rest, opts, pos, term, toks = shared.system_arg_tokens(
            ["q", "--output-dir", "--tokens", "--persist"])
        self.assertEqual(opts["output"], "--tokens")
        self.assertEqual(toks, set())

    def test_refusals_keep_messages(self):
        for args, msg in (
                (["q", "-p", "A", "-p", "B"], "duplicate flag -p"),
                (["q", "--tokens"], "flag --tokens needs a value"),
                (["q", "--bogus"],
                 "flag not allowed through wrapper: --bogus. "
                 "See design.py --help")):
            with self.assertRaises(ValueError) as cm:
                shared.system_arg_tokens(args)
            self.assertEqual(str(cm.exception), msg)


class CollisionTipEndToEnd(unittest.TestCase):
    def system(self, query):
        env = dict(os.environ)
        env.pop("DESIGN_VERBOSE", None)
        r = subprocess.run(
            [sys.executable, "-I", "-X", "utf8",
             str(ROOT / "scripts/design.py"),
             "system", query, "-p", "Probe"],
            cwd=ROOT, capture_output=True, text=True,
            encoding="utf-8", timeout=100, env=env)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stderr

    def test_colliding_palette_prompts_once_with_alternative(self):
        err = self.system("dental practice website")
        lines = [l for l in err.splitlines() if "nearly collide" in l]
        self.assertEqual(len(lines), 1, err)
        self.assertIn("degrees from Primary", lines[0])
        self.assertIn("on Background #", lines[0])

    def test_non_colliding_palettes_stay_silent(self):
        for query in ("ride hailing transportation app",
                      "saas analytics dashboard",
                      "food delivery app"):
            self.assertNotIn("nearly collide", self.system(query),
                             query)


if __name__ == "__main__":
    unittest.main()
