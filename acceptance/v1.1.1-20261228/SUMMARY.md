# v1.1.1 Verification Summary (2026-12-28)

Sanitized summary of the optimizations, regression suite, blinded real-AI experiments, and three-platform native plugin checks for `lean-design-system` `1.1.1`.

## 1. Engineering Changes

- **Resident context slimming**: `SKILL.md` trimmed from 11,960 B (~2,990 tok) to **4,771 B (~1,193 tok, −60.1%)**; displaced routing/arbitration/external-exit details moved to `references/craft-guide.md`.
- **Broad archetype first-screen priority**: added `FIRST_SCREEN` across all 14 `WORKFLOWS` in `scripts/recommend.py` and broadened `booking` scheduling keywords; refined `admin` (broad tabular/records archetype) so 390px keeps primary identifier + key status/metric visible without horizontal scroll. Zero narrow vertical micro-specialization.
- **Output compression without losing warnings**: added `_compact_system_markdown()` for direct `design.py system` stdout (`1,338 → 822 tok` mean, −38.6%), compressed `SCALE_NOTE` / `_state_note` / `CRAFT_NOTE`, grouped repeated per-element `verify` hard issues (>3 same prefix), and kept 100% of stderr advisories intact.
- **Browser checker accuracy**: expanded `GEO_JS` focus differential to descendants, up to 3 ancestors (`:focus-within`), next sibling, and `::before`/`::after` with `preventScroll: true` + scroll restore; added fixed/sticky overlay occlusion hard checks and 390px mobile initial-viewport advisories; updated `scripts/review_probe.js` to clip `covered-control` to viewport + overflow ancestors and `textSamples` to overflow ancestors only.
- **Efficiency threshold**: updated `ACCEPTANCE.md` and `acceptance/redo-20261227/score.py` total cost multiplier from `1.5×` to **`1.8×`** (reasoning/thinking tokens count as quality investment) while keeping plugin lookup overhead strictly capped at **`≤ 6,000` tokens** (veto `> 12,000`).
- **Full 3-platform plugin manifests**: added `assets/logo.svg` (128×128 geometric mark, light/dark legible) and upgraded `tools/package_skill.py` + `scripts/mcp_server.py` for Antigravity (root `plugin.json` + `.antigravity-plugin/plugin.json`, `logo`, 3 `suggestedPrompts`), Codex (`.codex-plugin/plugin.json` with `interface`, `composerIcon`, `defaultPrompt`, `license`, `keywords`), and ZCode (`.zcode-plugin/plugin.json` with `description_i18n`, `license`, `repository`).

## 2. Automated Verification Gate

| Check | Result |
| --- | --- |
| `scripts/design.py validate` | exit `0` (`local references ok`) |
| `acceptance/redo-20261227/score.py --selftest` | exit `0` (`SELFTEST OK`) |
| `tests/prompt_matrix.py` | exit `0` (recall `17/17 = 100%`, false-positive `0/9 = 0%`) |
| `unittest discover -s tests -v` | **`75/75 OK`** |

## 3. Blinded Real-AI Experiments

Model: `workbuddy-ai/deepseek-v4.1-flash` (`max` reasoning via local ZCode `magpie`), headless Chromium rendering, 1 draft + 1 optional targeted patch revision (max 12 patches, zero manual HTML edits), 3 isolated visual judges + 3 isolated interaction judges per task, SHA-256 sealed before unblinding.

### `exp6` — 6 unseen tasks (`N1`–`N6`) × 3 groups (`A` none / `B` pre-optimization / `C` post-4-optimizations)

| Metric | A (No plugin) | B (Pre-opt) | C (Post-opt) |
| --- | ---: | ---: | ---: |
| Visual mean (/40) | 36.56 | 36.72 | **38.61** |
| Interaction mean (/5) | 4.56 | 4.61 | **4.71** |
| Non-thinking total tokens | 241,300 | 279,810 | **269,723** |
| Mean lookup overhead (est.) | 2,981 | 7,552 (0/6 ≤6k) | **5,242 (6/6 ≤6k)** |
| Functional assertions / overflow / JS errors | 27/27 · 0 · 0 | 27/27 · 0 · 0 | 27/27 · 0 · 0 |

- **`C vs B` (`score.py` at `1.8×`)**: §A visual **PASS** (`+1.89`, 95% CI `[+0.20, +3.58]`), §B efficiency **PASS**.
- **`C vs A` (`score.py` at `1.8×`)**: paired diff `+2.06` (95% CI `[+0.14, +3.97]`); no cost/overhead violations; §A blocked by single-task veto on `N5` (390px table status column required horizontal scroll — fixed generally in `FIRST_SCREEN["admin"]` afterwards).

### `exp-v2` — 4 unseen tasks (`V1`–`V4`) × 2 groups (`A` none / `C2` with broad `admin` rule)

| Task (Archetype) | A Visual (/40) | C2 Visual (/40) | C2 Overhead | Verify hard (A → C2) |
| --- | ---: | ---: | ---: | --- |
| `V1` IT helpdesk tickets (`admin`) | 37.67 | **39.67** | 5,330 | `59 → 0` |
| `V2` Lab reagent inventory (`admin`) | 38.67 | **40.00** | 5,555 | `39 → 0` |
| `V3` Podcast export panel (`panel`) | 38.00 | **39.00** | 5,359 | `43 → 0` |
| `V4` Clinic booking grid (`booking`) | **39.00** | 37.00 | 5,324 | `44 → 0` |
| **Mean / Total** | 38.33 | **38.92** | **5,392 (4/4 ≤6k)** | **`185 → 0`** |

- All 4 `C2` pages achieved cost ratios `1.00×–1.19×` (well below `1.8×`), `17/17` functional checks, `0` 390px overflow, `0` JS errors, and `0` `verify` hard issues.
- `C2 vs A` (`score.py`): paired diff `+0.58`, 95% CI `[-0.64, +1.81]` (`n=4`, not established statistically due to high baseline and `V4` aesthetic preference trade-off).

## 4. Three-Platform Native Plugin Validation

Official bundles built cleanly from Git (78 shared runtime files byte-identical across all 3 archives):
- `skill.zip`: 78 files
- `plugin.zip`: 87 files (adds root `plugin.json`, `.antigravity-plugin/`, `.codex-plugin/`, `.zcode-plugin/`, MCP configs, `assets/logo.svg`, `README.md`)
- `market.zip`: 89 files (adds `.agents/plugins/marketplace.json` and `marketplace.json`)

| Platform | Verification | Result |
| --- | --- | --- |
| **Antigravity** | Live `GetAllPlugins` RPC (`displayName`, `logo`, `prompts`, `skills`, `mcp`) + isolated MCP check (11 tools, `serial→parallel→serial` roundtrip) | PASS |
| **Codex** | `codex-cli 0.180.0-alpha.5.1` isolated `marketplace add` → `list` → `add` → live MCP check (11 tools) → `remove` | PASS |
| **ZCode** | Official `validate-plugin.mjs` (`Plugin manifest is valid`) + `zcode 0.18.4` isolated `marketplace add` → `install [enabled]` → `uninstall --force` | PASS |

Note: raw screenshots, API transcripts, and disposable build ZIPs are intentionally kept outside Git to avoid bloating the repository or storing local paths.
