"""Stage 2 tests: OKLCH brand palette science, --brand CLI/MCP, and real-page aesthetics."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from profile_fixture import setUpModule

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import color_science

PY = [sys.executable, "-I", "-B", "-X", "utf8"]
CLI = PY + [str(ROOT / "scripts/design.py")]
MCP = PY + [str(ROOT / "scripts/mcp_server.py")]


class ColorScience(unittest.TestCase):
    def test_oklch_round_trip_and_gamut_clamp(self):
        for hx in ("#155747", "#2563EB", "#D97706", "#DC2626", "#7C3AED", "#111827", "#FFFFFF", "#000000", "#FACC15"):
            with self.subTest(hex=hx):
                L, C, H = color_science.srgb_to_oklch(hx)
                back = color_science.oklch_to_srgb(L, C, H)
                r1, g1, b1 = color_science.hex_to_rgb(hx)
                r2, g2, b2 = color_science.hex_to_rgb(back)
                self.assertLessEqual(max(abs(r1 - r2), abs(g1 - g2), abs(b1 - b2)), 2)
        clamped = color_science.oklch_to_srgb(0.65, 0.55, 140.0)
        self.assertRegex(clamped, r"^#[0-9A-F]{6}$")

    def test_tonal_palette_monotonic_and_harmonize_bounded(self):
        ramp = color_science.tonal_palette("#155747")
        stops = ("50", "100", "200", "300", "400", "500", "600", "700", "800", "900", "950")
        self.assertEqual(tuple(ramp.keys()), stops)
        lums = [color_science.relative_luminance(ramp[s]) for s in stops]
        self.assertTrue(all(a > b for a, b in zip(lums, lums[1:])), lums)

        base_h = color_science.srgb_to_oklch("#DC2626")[2]
        harm = color_science.harmonize("#DC2626", "#2563EB", factor=0.35, max_shift=15.0)
        harm_h = color_science.srgb_to_oklch(harm)[2]
        self.assertLessEqual(color_science.hue_distance(base_h, harm_h), 15.5)
        self.assertGreater(color_science.hue_distance(base_h, harm_h), 1.0)

    def test_derive_brand_palette_wcag_sweep(self):
        seeds = ("#155747", "#2563EB", "#D97706", "#DC2626", "#7C3AED", "#111827", "#FACC15")
        for seed in seeds:
            for mode in ("light", "dark"):
                with self.subTest(seed=seed, mode=mode):
                    pal = color_science.derive_brand_palette(seed, mode=mode)
                    bg, card, muted = pal["background"], pal["card"], pal["muted"]
                    self.assertGreaterEqual(color_science.contrast_ratio(pal["primary"], bg), 4.5)
                    self.assertGreaterEqual(color_science.contrast_ratio(pal["on_primary"], pal["primary"]), 4.5)
                    self.assertGreaterEqual(color_science.contrast_ratio(pal["on_secondary"], pal["secondary"]), 4.5)
                    self.assertGreaterEqual(color_science.contrast_ratio(pal["on_accent"], pal["accent"]), 4.5)
                    self.assertGreaterEqual(color_science.contrast_ratio(pal["foreground"], bg), 7.0)
                    self.assertGreaterEqual(color_science.contrast_ratio(pal["muted_foreground"], muted), 4.5)
                    self.assertGreaterEqual(color_science.contrast_ratio(pal["on_destructive"], pal["destructive"]), 4.5)
                    self.assertGreaterEqual(color_science.contrast_ratio(pal["border"], bg), 1.3)
                    self.assertGreaterEqual(color_science.contrast_ratio(pal["ring"], bg), 3.0)
                    self.assertEqual(set(pal["states"]), {"primary_hover", "primary_active", "accent_hover", "surface_hover"})
                    self.assertEqual(len(pal["tonal"]), 11)


class BrandCLIAndMCP(unittest.TestCase):
    def test_brand_cli_tokens_validation_and_fingerprint(self):
        r_bad = subprocess.run(
            CLI + ["system", "saas dashboard", "-p", "BrandTest", "--brand", "not-a-color"],
            capture_output=True, encoding="utf8", timeout=60,
        )
        self.assertEqual(r_bad.returncode, 2)
        self.assertIn("invalid --brand", r_bad.stderr)

        r_css = subprocess.run(
            CLI + ["system", "saas dashboard", "-p", "BrandTest", "--brand", "#155747", "--tokens", "css"],
            capture_output=True, encoding="utf8", timeout=60,
        )
        self.assertEqual(r_css.returncode, 0, r_css.stderr)
        self.assertIn("brand: #155747", r_css.stderr)
        self.assertIn("--color-primary-hover:", r_css.stdout)
        self.assertIn("--color-brand-500:", r_css.stdout)

        r_dtcg = subprocess.run(
            CLI + ["system", "saas dashboard", "-p", "BrandTest", "--brand", "#155747", "--tokens", "dtcg"],
            capture_output=True, encoding="utf8", timeout=60,
        )
        self.assertEqual(r_dtcg.returncode, 0, r_dtcg.stderr)
        data = json.loads(r_dtcg.stdout)
        self.assertIn("brand", data["color"])
        self.assertIn("500", data["color"]["brand"])
        self.assertIn("state", data["color"])
        self.assertIn("primary-hover", data["color"]["state"])

        with tempfile.TemporaryDirectory() as tmp:
            base = CLI + ["system", "saas dashboard", "-p", "BrandFP", "--persist", "-o", tmp]
            r1 = subprocess.run(base + ["--brand", "#155747"], capture_output=True, encoding="utf8", timeout=90)
            self.assertEqual(r1.returncode, 0, r1.stderr)
            r2 = subprocess.run(base + ["--brand", "#2563EB"], capture_output=True, encoding="utf8", timeout=90)
            self.assertEqual(r2.returncode, 2)
            self.assertIn("different or unknown generation", r2.stderr)

    def test_mcp_generate_system_accepts_brand(self):
        requests = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {
                "name": "generate_system",
                "arguments": {"query": "saas dashboard", "project_name": "McpBrand", "brand": "#155747", "tokens": "css"},
            }},
        ]
        payload = "".join(json.dumps(req) + "\n" for req in requests)
        proc = subprocess.run(MCP, input=payload, capture_output=True, encoding="utf8", timeout=90, check=True)
        resp = json.loads(proc.stdout.splitlines()[-1])["result"]
        text = resp["content"][0]["text"]
        self.assertIn("[exit 0]", text)
        self.assertIn("brand: #155747", text)
        self.assertIn("--color-brand-500:", text)

    def test_reference_aesthetic_on_demand(self):
        for kw in ("审美", "anti-slop"):
            with self.subTest(kw=kw):
                r = subprocess.run(CLI + ["reference", kw], capture_output=True, encoding="utf8", timeout=30)
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertIn("Aesthetic critique and anti-slop", r.stdout)


class AestheticReview(unittest.TestCase):
    def test_slop_vs_refined_real_pages(self):
        pal = color_science.derive_brand_palette("#155747", mode="light")
        with tempfile.TemporaryDirectory(prefix="审美 对照 ") as tmp:
            root = Path(tmp)
            slop_html = root / "slop.html"
            refined_html = root / "refined.html"

            slop_html.write_text("""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>AI Slop</title>
<style>
body{margin:0;font:16px/1.5 Arial,sans-serif;background:#f8fafc;color:#0f172a}
header{background:linear-gradient(135deg,#6366f1,#8b5cf6,#3b82f6);color:#fff;padding:28px 32px}
h1{font-size:18px;margin:8px 0}
.tinted{background:#dbeafe;padding:16px 32px}
.gray-note{color:#7a7f87;margin:0}
.ctas{display:flex;gap:12px;margin-top:12px}
.cta{background:#2563eb;color:#fff;border:0;border-radius:8px;padding:10px 18px;font-size:14px;cursor:pointer}
main{max-width:1180px;margin:20px auto;padding:0 24px}
.outer{background:#fff;border:1px solid #cbd5e1;border-radius:12px;padding:18px;margin-bottom:20px}
.inner{background:#f8fafc;border:1px solid #cbd5e1;border-radius:10px;padding:16px;margin-top:12px}
.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:14px}
.tile{background:#fff;border:1px solid #cbd5e1;border-radius:10px;padding:16px;min-height:92px}
.badge{width:32px;height:32px;border-radius:8px;background:#7c3aed;color:#fff;display:flex;align-items:center;justify-content:center;font-weight:700;margin-bottom:8px}
h2{font-size:16px;margin:0 0 6px}
</style></head><body>
<header>
  <div class="badge">A</div><h1>Generic AI Workspace</h1>
  <div class="ctas">
    <button class="cta">Get Started</button>
    <button class="cta">Start Free Trial</button>
    <button class="cta">Book Demo</button>
  </div>
</header>
<div class="tinted"><p class="gray-note">Secondary muted note in flat gray on tinted blue.</p></div>
<main>
  <div class="outer card">
    <div class="badge">B</div><h2>Outer Summary</h2>
    <div class="inner card">
      <div class="badge">C</div><h2>Nested Card Inside Card</h2>
      <p>Layered bordered boxes add unnecessary visual noise.</p>
    </div>
  </div>
  <div class="grid">
    <div class="tile"><h3>Item 1</h3><p>Same layout.</p></div>
    <div class="tile"><h3>Item 2</h3><p>Same layout.</p></div>
    <div class="tile"><h3>Item 3</h3><p>Same layout.</p></div>
    <div class="tile"><h3>Item 4</h3><p>Same layout.</p></div>
    <div class="tile"><h3>Item 5</h3><p>Same layout.</p></div>
    <div class="tile"><h3>Item 6</h3><p>Same layout.</p></div>
  </div>
</main></body></html>""", encoding="utf8")

            refined_html.write_text(f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Refined Studio</title>
<style>
:root{{--bg:{pal['background']};--card:{pal['card']};--fg:{pal['foreground']};--muted:{pal['muted_foreground']};--primary:{pal['primary']};--on-primary:{pal['on_primary']};--border:{pal['border']}}}
body{{margin:0;font:16px/1.6 Arial,sans-serif;background:var(--bg);color:var(--fg)}}
header{{max-width:1080px;margin:0 auto;padding:40px 28px 24px;border-bottom:1px solid var(--border);display:flex;justify-content:space-between;align-items:flex-end;gap:24px}}
h1{{font-size:36px;line-height:1.15;margin:0 0 8px}}
.lead{{margin:0;color:var(--muted);max-width:56ch}}
.actions{{display:flex;gap:14px;align-items:center}}
.primary{{background:var(--primary);color:var(--on-primary);border:0;border-radius:8px;padding:12px 20px;font:600 15px Arial,sans-serif;cursor:pointer}}
.link{{color:var(--primary);font-weight:600;text-decoration:underline;padding:12px 4px}}
main{{max-width:1080px;margin:0 auto;padding:28px;display:grid;grid-template-columns:1.6fr 1fr;gap:32px}}
h2{{font-size:20px;margin:0 0 10px}}
table{{width:100%;border-collapse:collapse;background:var(--card)}}
th,td{{text-align:left;padding:12px 14px;border-bottom:1px solid var(--border)}}
.note{{background:var(--card);border:1px solid var(--border);border-radius:10px;padding:20px}}
</style></head><body>
<header>
  <div><h1>Project Schedule</h1><p class="lead">Track milestones, dependencies and delivery owners in one calm view.</p></div>
  <div class="actions"><button class="primary">Create Task</button><a class="link" href="#summary">View Summary</a></div>
</header>
<main>
  <section>
    <h2>Active Milestones</h2>
    <table><thead><tr><th>Milestone</th><th>Owner</th><th>Status</th></tr></thead>
    <tbody><tr><td>Brand tokens</td><td>Design</td><td>Ready</td></tr><tr><td>Review checks</td><td>QA</td><td>In progress</td></tr></tbody></table>
  </section>
  <aside id="summary" class="note"><h2>Release Summary</h2><p class="lead">All primary controls meet WCAG contrast thresholds with zero nested boxes.</p></aside>
</main></body></html>""", encoding="utf8")

            def run_plan(html_path):
                plan = root / f"{html_path.stem}.json"
                plan.write_text(json.dumps({"widths": [1280], "pages": [{"path": html_path.name}]}), encoding="utf8")
                r = subprocess.run(CLI + ["review", str(plan)], cwd=root, capture_output=True, encoding="utf8", timeout=150)
                report_path = Path(r.stdout.splitlines()[1].removeprefix("Report: "))
                return r, json.loads(report_path.read_text("utf8")), (report_path.parent / "index.html").read_text("utf8")

            _, slop_rep, slop_ev = run_plan(slop_html)
            slop_rules = {a["rule"] for a in slop_rep["aesthetics"]["advisories"]}
            for expected in (
                "anti-slop:nested-cards",
                "anti-slop:purple-blue-gradient",
                "anti-slop:icon-badge-headings",
                "anti-slop:gray-on-tinted",
                "hierarchy:weak-heading-scale",
                "hierarchy:competing-ctas",
                "structure:repetitive-cards",
            ):
                self.assertIn(expected, slop_rules, slop_rules)
            self.assertIn("审美与视觉质量参考（非阻塞）", slop_ev)

            r_ref, ref_rep, _ = run_plan(refined_html)
            self.assertEqual(r_ref.returncode, 0, r_ref.stdout + r_ref.stderr)
            self.assertEqual(ref_rep["aesthetics"]["advisories"], [])
            self.assertNotIn("Aesthetics advisory", r_ref.stdout)
            metrics = ref_rep["views"][0]["aesthetics"]["metrics"]
            for key in ("whitespace_ratio", "edge_density", "chromatic_hues", "balance_x"):
                self.assertIn(key, metrics)
