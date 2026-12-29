# Lean Design System

<p><strong>English</strong> · <a href="README.zh-CN.md">简体中文</a></p>

Stop guessing web UI — **lock in a real design system first, build task-first pages, and verify in a real browser.**

![Lean Design System Overview](assets/showcase.en.png)

## What It Solves

- **No more generic AI look**: Generates cohesive palettes, typography, spacing, radius, and motion tokens (including OKLCH tonal ramps derived from your brand color).
- **Catch mobile & accessibility defects early**: Runs headless Chromium across 390 / 768 / 1280px viewports to check contrast, touch targets, occlusion, and overflow.
- **Consistent multi-page apps**: Persists `MASTER.md` and CSS variables inside your repo so every new page follows the same design system.
- **Lean on context**: Searches design data and curated open-source component registries on demand instead of stuffing long style guides into every chat.

## How to Use

No commands to memorize. Just describe what you want in your frontend project:

- **New page**: *"Build a community appliance-repair booking page, light friendly theme, brand color `#2761D3`, responsive for mobile and desktop."*
- **Refactor / restyle**: *"Refactor this page's UI and interactions to stay consistent with our design system, then run a browser visual review."*
- **Audit & fix**: *"Check `index.html` for contrast, mobile layout, and interaction issues. Fix any hard defects and re-verify."*

## 3-Step Install (Download Release)

Download the archive for your platform from [GitHub Releases](https://github.com/wang110-book/lean-design-system/releases/latest) and extract it to a stable folder (**preserve hidden directories such as `.agents`, `.codex-plugin`, and `.zcode-plugin`**):

| Archive | Platform | Notes |
| --- | --- | --- |
| `lean-design-system-vX.Y.Z-windows-marketplace.zip` | Windows | Native plugin marketplace bundle (requires `python` 3.10+ on `PATH`) |
| `lean-design-system-vX.Y.Z-unix-marketplace.zip` | macOS / Linux | Native plugin marketplace bundle (requires `python3`) |
| `lean-design-system-vX.Y.Z-skill.zip` | Any (Claude Code, etc.) | Skill-only bundle (no plugin manifest; register MCP separately) |

After extracting (**restart or open a new session** after installing):

- **Antigravity**: Install the `lean-design-system/` subfolder inside the extracted root.
- **Codex**: Add the extracted root containing `.agents/plugins/marketplace.json` as a local marketplace, then install `lean-design-system`.
- **ZCode**: Add the extracted root containing `marketplace.json` as a local marketplace, then install `lean-design-system`.

Design generation, reference lookup, and Chrome/Edge-based `verify` work out of the box. For full interaction testing and screenshot regression (`review_ui`), install the optional Playwright + Pillow runtime described in [references/review-guide.md](references/review-guide.md).

---

## Use

From the skill root:

```sh
DESIGN="python3 -I -X utf8 scripts/design.py"
$DESIGN search "dashboard color palette" --domain ux   # Chinese queries auto-translate
$DESIGN system "saas dashboard analytics" -p MyApp      # generate a design system
$DESIGN system "saas dashboard" -p MyApp --persist --output-dir <project root>
$DESIGN registries motion                               # component libraries
$DESIGN reference craft                                 # one reference section
$DESIGN verify page.html                                # compliance health check
$DESIGN validate                                        # self-check
$DESIGN report                                          # on-demand summary notes
```

Agents should read `SKILL.md` first; it is the operating manual. In-role prompts that affect the current decision (translation, recommendation, palette/verify advisories) print inline, one line each; summary notes are recorded and pulled on demand via `design.py report` / MCP `get_report`, or shown with `--verbose`.

## Repository Layout

| Path | Purpose |
| --- | --- |
| `SKILL.md`, `skill.yaml` | Agent Skill entry point and metadata |
| `assets/logo.svg` | Shared 128×128 plugin brand icon (light/dark legible) |
| `scripts/` | Wrapper CLI (`design.py`), MCP server (`mcp_server.py`), intent routing (`recommend.py`), ranked retrieval (`retrieval.py`), optional offline semantic search (`semantic.py`), opt-in feedback log (`feedback.py`), OKLCH brand palette (`color_science.py`), visual aesthetics (`aesthetics.py`), browser review (`review.py`, `review_probe.js`), installer (`install.py`), corpus updater (`update_corpus.py`), registry cache (`registries_fetch.py`) |
| `references/` | On-demand guides (`craft-guide.md`, `persist-guide.md`, `review-guide.md`, `integration.md`, `prompt-quality.md`, `quick-reference.md`, `registries.json`, `zh-keywords.json`) |
| `tools/package_skill.py` | Builds clean `skill`, `--plugin`, and `--marketplace` ZIP archives for Antigravity, Codex, and ZCode |
| `tests/` | Automated regression suite (`unittest` discovery and `prompt_matrix.py`) |
| `upstream/` | Vendored MIT/MPL-2.0 design data & `axe-core` (see `UPSTREAM.md`) |
| `acceptance/` | Fixtures, hardened `score.py`, and archived verification summaries — see [acceptance/README.md](acceptance/README.md) |

## Matching a Design to a Brief

Name the screen first, then the industry and any explicit constraints. For example, these are three different tasks:

```powershell
python -I -X utf8 scripts/design.py system "SaaS analytics dashboard" -p Metrics
python -I -X utf8 scripts/design.py system "Landing page for a SaaS dashboard" -p Metrics
python -I -X utf8 scripts/design.py system "CAD plugin inspector panel, light mode, no animation" -p Modeler
```

The first suggests filters, KPIs, trends, and drill-down. The second introduces the product to visitors. The third suggests grouped parameters, preview, and apply/reset actions. The recommendation on stderr explains the workflow, related catalog query, style, and appearance.

`system` and MCP `generate_system` share these rules. Explicit screen types override generic product defaults. Named styles take priority over variance. A no-animation request overrides the motion dial and sets duration tokens to zero. Pass `--brand <#RRGGBB>` (or MCP `brand`) to derive a harmonized OKLCH tonal ramp (`50..950`), interaction states, and WCAG-verified light/dark palette tokens from an existing brand color.

Pass `--semantic` or `--rerank` on `search` to opt into local-cache-only bi-encoder / cross-encoder ranking when optional ML packages are installed (default remains stdlib BM25F). Use `design.py feedback <record|stats|clear>` for opt-in local rating storage (never uploads).

Version 1.2.4+ adds optional visual direction to the generated pattern and `MASTER.md`. Include audience, content, tone, and explicit style or brand constraints in the brief. In a review plan, set a page's `primary` CSS selector to inspect its position and fill at each width. See the [recovery workflow](references/review-guide.md#continued-drafts) for continued-draft verification after truncated responses. Read and back up existing files before regenerating with `--force`.

## Review the Running UI

`verify` is a compliance health check (accessibility/geometry), not proof of beauty. The default loop — screenshots at 390 and 1280px plus self-review before delivery — applies to single-page deliveries too. For heavier screenshot review, cross-page design rules, and real browser interaction, install the optional review runtime described in the [review guide](references/review-guide.md), then run:

```powershell
python -I -X utf8 scripts/design.py review acceptance/ui-review.json
python -I -X utf8 scripts/design.py review acceptance/repair/review.json
```

The second fixture is deliberately broken (expect exit 1). Fix source files in a disposable copy and rerun the unchanged plan with `--previous <report.json>`. Reports and screenshots are stored under `%LOCALAPPDATA%/lean-design-system/reviews/` on Windows and `~/.cache/lean-design-system/reviews/` elsewhere.

## Local Plugin Marketplace & Packaging

Build all three distribution archives from a clean Git checkout (`dist/` is gitignored):

```powershell
python -I -B -X utf8 tools/package_skill.py dist/skill.zip
python -I -B -X utf8 tools/package_skill.py --plugin dist/plugin.zip
python -I -B -X utf8 tools/package_skill.py --marketplace dist/market.zip
```

Each plugin bundle ships manifests for all three hosts plus the shared icon `assets/logo.svg`:

- **Antigravity**: root `plugin.json` + `.antigravity-plugin/plugin.json` (`displayName`, `logo`, 3 `suggestedPrompts`) and `mcp_config.json` (service name `ui`).
- **Codex**: `.codex-plugin/plugin.json` (`license`, `keywords`, `interface` / `composerIcon` / `defaultPrompt`) and `.codex-plugin/mcp.json` (service name `lean-ui`).
- **ZCode**: `.zcode-plugin/plugin.json` (`description_i18n`, `license`) and `.zcode-plugin/mcp.json` (service name `lean-ui`).

Start a new session after updating. If you previously installed standalone Skill + MCP copies, remove them so each host loads only the native plugin's MCP service (`lean-ui` on Codex/ZCode, `ui` on Antigravity).

## Browser Check Settings

Ask your agent to *"open design check settings"*. Hosts with MCP Apps support render the embedded settings panel to switch between **serial** (default) and **parallel** checks. Plain MCP clients can call `get_browser_settings` and `set_browser_mode` directly. Only change `set_browser_mode` on explicit user request. See [references/integration.md](references/integration.md).

## Skill Only & Windows Notes

- **Skill only**: Extract `lean-design-system/` from the skill-only ZIP into your host's skills directory (e.g., `~/.claude/skills/lean-design-system/`). Requires Python 3.10+ (Windows tested with Python 3.12) and Chromium/Chrome/Edge for `verify`.
- **Windows (PowerShell)**: If `python` opens the Microsoft Store, use `py -3` or the full path to `python.exe`. Override browser discovery with `$env:DESIGN_CHROME = 'C:\Program Files\Google\Chrome\Application\chrome.exe'`. Use trusted HTML only.
- **Full regression suite**: Run `python -I -B -X utf8 -m unittest discover -s tests -v` and `python -I -B -X utf8 tests/prompt_matrix.py`.

## MCP

`scripts/mcp_server.py` is a stdio MCP server (`2025-06-18`) exposing the same tools. See `references/mcp-config.example.json` for a standalone client config snippet.

Latest consolidated verification summary: [acceptance/v1.1.1-20261228/SUMMARY.md](acceptance/v1.1.1-20261228/SUMMARY.md) (index: [acceptance/README.md](acceptance/README.md)). See [ACCEPTANCE.md](ACCEPTANCE.md) for quality and cost criteria.

## Docs

- `SKILL.md` — agent operating manual and trigger description
- `ACCEPTANCE.md` — quality standard and pass thresholds
- `DESIGN-GUIDE.md` — how to design agent plugins like this one
- `UPSTREAM.md` — vendored sources, licences, and update procedures
- `acceptance/` — acceptance evidence (not needed at runtime)

## Licences

Local wrapper and docs are licensed under [LICENSE](LICENSE). Vendored components retain their own licences: `ui-ux-pro-max` (MIT) and `axe-core` (MPL-2.0) — see `UPSTREAM.md` and the LICENSE files under `upstream/`.
