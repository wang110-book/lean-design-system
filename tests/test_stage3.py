"""Stage 3 tests: optional offline semantic/rerank retrieval and opt-in feedback log."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from profile_fixture import setUpModule, profile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "upstream/ui-ux-pro-max/scripts")]

import core
import retrieval
import semantic

CLI = [sys.executable, "-I", "-B", "-X", "utf8", str(ROOT / "scripts/design.py")]


class SemanticFallback(unittest.TestCase):
    def test_graceful_fallback_when_no_local_model(self):
        with patch.object(semantic, "_pick_model", return_value=None):
            hits, info = semantic.semantic_rank(
                [{"Product Type": "Calendar & Scheduling App"}],
                {"Product Type": 3},
                "calendar",
                domain="product",
            )
            self.assertEqual(hits, [])
            self.assertFalse(info["available"])

            res = retrieval.rank(core, "compare categories counts", "chart", 3, semantic=True)
            self.assertEqual(res["results"][0]["Data Type"], "Compare Categories")
            self.assertIn("semantic_note", res)


class SemanticOfflineIntegration(unittest.TestCase):
    def test_offline_semantic_and_rerank_with_cache(self):
        if importlib.util.find_spec("sentence_transformers") is None:
            self.skipTest("sentence_transformers not installed")
        if semantic._pick_model("DESIGN_SEMANTIC_MODEL", semantic.BIENCODER_CANDIDATES) is None:
            self.skipTest("no local bi-encoder model cached")
        with tempfile.TemporaryDirectory(prefix="sem cache ") as tmp:
            env = dict(os.environ, **profile(tmp), HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
            r1 = subprocess.run(
                CLI + ["search", "overlapping meeting times and personal agenda", "--domain", "product", "-n", "3", "--semantic", "--rerank", "--json"],
                env=env, capture_output=True, encoding="utf8", timeout=120,
            )
            self.assertEqual(r1.returncode, 0, r1.stdout + r1.stderr)
            payload = json.loads(r1.stdout)
            names = [row["Product Type"] for row in payload["results"]]
            self.assertTrue(any("Calendar" in n or "Scheduling" in n or "Event" in n for n in names), names)

            cache_files = list(Path(tmp).rglob("semantic-v1/*.npy"))
            self.assertTrue(cache_files, "expected .npy embedding cache under isolated profile")

            r_bad = subprocess.run(
                CLI + ["search", "qwerty zzzxxx nonexistent", "--domain", "product", "-n", "3", "--semantic", "--json"],
                env=env, capture_output=True, encoding="utf8", timeout=120,
            )
            self.assertEqual(r_bad.returncode, 1, r_bad.stdout + r_bad.stderr)


class FeedbackCLI(unittest.TestCase):
    def test_record_stats_invalid_and_clear(self):
        with tempfile.TemporaryDirectory(prefix="fb test ") as tmp:
            env = dict(os.environ, **profile(tmp))
            r0 = subprocess.run(CLI + ["feedback", "stats"], env=env, capture_output=True, encoding="utf8", timeout=30)
            self.assertEqual(r0.returncode, 0, r0.stderr)
            self.assertEqual(json.loads(r0.stdout)["total"], 0)

            r_bad = subprocess.run(
                CLI + ["feedback", "record", "--query", "q", "--domain", "ux", "--picked", "x", "--rating", "meh"],
                env=env, capture_output=True, encoding="utf8", timeout=30,
            )
            self.assertEqual(r_bad.returncode, 2)

            r1 = subprocess.run(
                CLI + ["feedback", "record", "--query", "team schedule", "--domain", "product",
                       "--picked", "Calendar & Scheduling App", "--rating", "good", "--route", "schedule"],
                env=env, capture_output=True, encoding="utf8", timeout=30,
            )
            self.assertEqual(r1.returncode, 0, r1.stderr)
            self.assertEqual(json.loads(r1.stdout)["rating"], "good")

            r2 = subprocess.run(CLI + ["feedback", "stats"], env=env, capture_output=True, encoding="utf8", timeout=30)
            stats = json.loads(r2.stdout)
            self.assertEqual(stats["total"], 1)
            self.assertEqual(stats["good"], 1)
            self.assertEqual(stats["by_domain"], {"product": 1})
            self.assertFalse(stats["ltr_ready"])

            r3 = subprocess.run(CLI + ["feedback", "clear"], env=env, capture_output=True, encoding="utf8", timeout=30)
            self.assertEqual(r3.returncode, 0, r3.stderr)
            self.assertIn("cleared", r3.stdout)
