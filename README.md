# Lean Design System

An Agent Skill (agentskills.io format) that lets an agent apply real
design systems accurately and efficiently, with low token cost, using
vendored open-source community tooling instead of hand-written rules.

The purpose is a good-looking front end, not policing the agent: hard
rules cover only disaster/accessibility guardrails, the rest are
recommendations, each tool in its role. Default loop: generate,
screenshot at 390/1280px, self-review, fix, deliver — `verify` is a
compliance health check, not an aesthetic verdict. Query budget is
difficulty-adaptive: avoid duplicate queries, no fixed total cap;
no process reporting. External research or non-registry components are allowed with
source/licence noted in one line, no overwriting MASTER
tokens, and a passing verify plus screenshot self-review. Touch
targets: 24px is the hard WCAG AA floor; 44px is recommended.

## 快速安装（直接下载插件包）

前往 [GitHub Releases](https://github.com/wang110-book/lean-design-system/releases/latest) 下载对应压缩包并解压到稳定目录（**保留 `.agents` / `.codex-plugin` / `.zcode-plugin` 等隐藏目录**）：

| 包名 | 适用环境 | 说明 |
| --- | --- | --- |
| `lean-design-system-vX.Y.Z-windows-marketplace.zip` | Windows | 原生插件市场包（要求 `PATH` 中有 Python 3.10+ 的 `python`） |
| `lean-design-system-vX.Y.Z-unix-marketplace.zip` | macOS / Linux | 原生插件市场包（要求 `python3`） |
| `lean-design-system-vX.Y.Z-skill.zip` | 通用（Claude Code 等） | 独立 Skill 包（不含插件清单，需另行注册 MCP） |

安装步骤（装好后**重启或新开会话**即可使用）：

- **Antigravity**：安装解压根目录下的 `lean-design-system/` 子目录。
- **Codex**：添加包含 `.agents/plugins/marketplace.json` 的解压根目录作为本地市场，再安装 `lean-design-system`。
- **ZCode**：添加包含 `marketplace.json` 的解压根目录作为本地市场，再安装 `lean-design-system`。

设计生成、规范检索与基于 Chrome / Edge 的 `verify` 开箱即用；深度交互审查（`review_ui`）需另行按 [审查说明](references/review-guide.md) 安装可选的 Playwright + Pillow 环境。

## Use

From the skill root:

```sh
DESIGN="python3 -I -X utf8 scripts/design.py"
$DESIGN search "dashboard color palette" --domain ux   # Chinese auto-translates
$DESIGN system "saas dashboard analytics" -p MyApp      # generate a design system
$DESIGN system "saas dashboard" -p MyApp --persist --output-dir <project root>
$DESIGN registries 动效                                  # component libraries
$DESIGN reference craft                                  # one reference section
$DESIGN verify page.html                                 # compliance health check
$DESIGN validate                                         # self-check
$DESIGN report                                           # on-demand summary notes
```

Agents should read `SKILL.md` first; it is the operating manual.
In-role prompts that affect the current decision (translation,
recommendation, palette/verify advisories) print inline, one line
each; boilerplate/summary notes are recorded and pulled on demand via
`design.py report` / MCP `get_report`, or shown with `--verbose`. Query budget is difficulty-adaptive:
avoid duplicate queries, no fixed total cap; no process reporting.

## Repository Layout

| Path | Purpose |
| --- | --- |
| `SKILL.md`, `skill.yaml` | Agent Skill entry point (slimmed to 4,771 B) and metadata |
| `assets/logo.svg` | Shared 128×128 plugin brand icon (light/dark legible) |
| `scripts/` | Wrapper CLI (`design.py`), MCP server (`mcp_server.py`), intent routing (`recommend.py`), ranked retrieval (`retrieval.py`), optional offline semantic search (`semantic.py`), opt-in feedback log (`feedback.py`), OKLCH brand palette (`color_science.py`), visual aesthetics (`aesthetics.py`), browser review (`review.py`, `review_probe.js`), installer (`install.py`), corpus updater (`update_corpus.py`), registry cache (`registries_fetch.py`) |
| `references/` | On-demand guides (`craft-guide.md`, `persist-guide.md`, `review-guide.md`, `integration.md`, `prompt-quality.md`, `quick-reference.md`, `registries.json`, `zh-keywords.json`) |
| `tools/package_skill.py` | Builds clean `skill`, `--plugin`, and `--marketplace` ZIP archives for Antigravity, Codex, and ZCode |
| `tests/` | Automated regression suite (`unittest` discovery and `prompt_matrix.py`) |
| `upstream/` | Vendored MIT/MPL-2.0 design data & `axe-core` (see `UPSTREAM.md`) |
| `acceptance/` | Fixtures, hardened `score.py`, and archived verification summaries — see [acceptance/README.md](acceptance/README.md) |

## Matching a design to a brief

Name the screen first, then the industry and any explicit constraints.
For example, these are three different tasks.

```powershell
python -I -X utf8 scripts/design.py system "SaaS analytics dashboard" -p Metrics
python -I -X utf8 scripts/design.py system "Landing page for a SaaS dashboard" -p Metrics
python -I -X utf8 scripts/design.py system "Rhino 插件属性面板，浅色，禁用动画" -p Modeler
```

The first suggests filters, KPIs, trends and drill-down. The second
introduces the product to visitors. The third suggests grouped parameters,
preview and apply/reset actions. The recommendation on stderr explains
the workflow, related catalog query, style and appearance. A related
catalog supplies fonts and colors, not evidence of a native Rhino UI test.

The `system` command and MCP `generate_system` share these rules. Explicit
screen types override generic product defaults. Named styles take priority
over variance. A no-animation request overrides the motion dial and sets
duration tokens to zero. Named page overrides can choose another workflow
while inheriting the master palette. Raw `search` is still a keyword lookup.

A timetable, itinerary or overlapping time slots suggest a schedule with
aligned intervals and a chronological mobile list. Request a booking or
reservation to get availability and confirmation steps. A landing page
about a scheduler still gets a marketing layout. For a records workflow,
name both the data and the action, such as “edit supplier records”.

For supported workflows, requests such as “archive records” or
“permanently delete records” can add one relevant interaction guideline
from the local UX catalog to the Markdown output. The CLI and persisted
`MASTER.md` include the first-screen guidance. Token exports keep their
original format. Pass `--brand <#RRGGBB>` (or MCP `brand`) to derive a
harmonised OKLCH tonal ramp (`50..950`), interaction states and
WCAG-verified light/dark palette tokens from an existing brand colour.
Pass `--semantic` or `--rerank` on `search` to opt into local-cache-only
bi-encoder / cross-encoder ranking when optional ML packages are installed
(default remains stdlib BM25F). Use `design.py feedback <record|stats|clear>`
for opt-in local rating storage (never uploads). Concurrent writers and clear
operations share a process lock. A busy lock times out after 10 seconds.

With optional models enabled, JSON search results report completed model
stages in `semantic_stages` (counts of embedding hits and reranked candidates).
A `semantic_note` explains degraded execution. An exact lookup or a single
candidate can bypass model work. For an offline acceptance run set
HF_HUB_CACHE to an existing Hugging Face hub cache with both models,
HF_HUB_OFFLINE=1 and TRANSFORMERS_OFFLINE=1. The tests redirect HOME and
APPDATA. Install the optional dependencies in the interpreter environment,
or point PYTHONUSERBASE at the existing Python user base for the optional
worker. Run python -I -B -X utf8 -m unittest discover -s tests -p test_stage3.py -v.
A skip does not verify model execution.

For an unrecognized brief or conflicting constraints the generator can
exit 1 before writing. Clarify the target screen, choose one style and
one appearance, then retry. A catalog-only match needs manual layout
review. Matching is deterministic and rule-based. It does not understand
all negations or compound briefs. Give separate screens separate names.

Version 1.2.4 adds optional visual direction to the generated pattern
and MASTER. Include audience, content, tone, and any explicit style or
brand constraints in the brief. Generic words such as community and form
alone no longer select an industry for a booking page. A direction can
supply a default palette when the product is uncertain.

In a review plan, set a page's `primary` CSS selector to inspect its
position and fill at each width. The report separates hierarchy, brand,
typography, spacing and task evidence. After a truncated response the host
can stage a continuation and use `recovery: true` to check one targeted
repair. See the [recovery workflow](references/review-guide.md#continued-drafts).
The browser worker reads the project and writes evidence. The host owns edits.

The matching revision is part of the generation fingerprint. Read and
back up existing work before regenerating an older master. For a safe
comparison use a new project name. See [persist guide](references/persist-guide.md)
before using `--force`, which replaces the specified generated files.

## Review the running UI

`verify` is a compliance health check (accessibility/geometry), not
proof of beauty. The default aesthetic loop — screenshots at 390 and
1280px plus self-review before delivery — applies to single-page
deliveries too. For heavier screenshot review,
cross-page design rules and real browser interaction, install the optional
review worker once in the isolated runtime described in the
[review guide](references/review-guide.md). Then run

```powershell
python -I -X utf8 scripts/design.py review acceptance/ui-review.json
python -I -X utf8 scripts/design.py review acceptance/repair/review.json
```

The second fixture is deliberately broken. Expect exit 1. The HTML report
links to full-resolution evidence and repair notes. Give the AI the plan
and feedback, fix source files in a disposable copy, and rerun the unchanged
plan with `--previous <report.json>`. Use `--baseline` only for approved
screenshots. The same workflow is available via MCP `review_ui`. Reports
and screenshots stay under %LOCALAPPDATA%/lean-design-system/reviews/ on Windows
and otherwise under `~/.cache/lean-design-system/reviews/`.
Use only trusted local fixtures and test data. Browser actions are explicit.

## Install

Choose one installation method per host. A **local marketplace** includes
the skill and MCP tools together. The **skill-only** archive is for hosts
that only load Agent Skills or already have a separate MCP registration.
Avoid registering both copies of the same service.

### 本地插件市场与三平台标准打包

从干净的 Git 仓库构建三种分发包（`dist/` 已加入 `.gitignore`）：

```powershell
python -I -B -X utf8 tools/package_skill.py dist/skill.zip
python -I -B -X utf8 tools/package_skill.py --plugin dist/plugin.zip
python -I -B -X utf8 tools/package_skill.py --marketplace dist/market.zip
```

插件包同时包含三家官方规范清单与共享图标 `assets/logo.svg`：

- **Antigravity**：根目录 `plugin.json` + `.antigravity-plugin/plugin.json`（含 `displayName`、`logo`、3 条 `suggestedPrompts`）与 `mcp_config.json`（服务名 `ui`）。
- **Codex**：`.codex-plugin/plugin.json`（含 `license`、`keywords`、`interface` / `composerIcon` / `defaultPrompt`）与 `.codex-plugin/mcp.json`（服务名 `lean-ui`）。
- **ZCode**：`.zcode-plugin/plugin.json`（含 `description_i18n`、`license`）与 `.zcode-plugin/mcp.json`（服务名 `lean-ui`）。

将市场包解压到稳定的短路径并保留隐藏目录（需要 PATH 中存在 Python 3.10+ 的 `python`；检查依赖见[审查说明](references/review-guide.md)）：

| 宿主 | 选择的本地目录 |
| --- | --- |
| Codex | 添加包含 `.agents/plugins/marketplace.json` 的解压根目录，再安装 lean-design-system |
| Antigravity | 从解压根目录下的 `lean-design-system` 文件夹安装插件 |
| ZCode | 将包含 `marketplace.json` 的解压根目录添加为本地市场，再安装 lean-design-system |

更新后开启新会话。若以前已单独配置 MCP 和 Skill，请优先使用插件自己的服务。
Codex 与 ZCode 使用 `lean-ui`，Antigravity 使用 `ui`。设置面板会标明运行来源。
独立 MCP 仍可使用，验收原生插件时还需核对宿主的安装记录。
常规检查使用串行模式。宿主是否可展示设置面板取决于其 MCP Apps 支持情况。

### Skill only

Copy this folder into your agent's skills directory, e.g.
`~/.claude/skills/lean-design-system/` or `~/.codex/skills/`.
Requires Python 3.10+ (Windows tested with Python 3.12). The `verify`
command also needs Chromium. On Unix it looks at `$DESIGN_CHROME`, then
`~/workspace/opt/chromium-headless/`, then the Playwright cache, then
`chromium`/`google-chrome` on PATH.

### Windows (PowerShell)

From the skill folder, use the real Python interpreter on PATH. If
`python` opens the Microsoft Store, substitute `py -3` or the absolute
path to python.exe. Keep this directory named `lean-design-system`.

```powershell
python -I -X utf8 scripts/design.py validate
python -I -X utf8 scripts/design.py search "仪表盘 配色" --domain color
python -I -X utf8 scripts/design.py system "analytics dashboard" -p "示例" --density 9
python -I -X utf8 scripts/design.py verify "C:\Projects\My App\index.html"
```

Windows checks `DESIGN_CHROME`, the Playwright cache (including
`PLAYWRIGHT_BROWSERS_PATH`), standard Chrome and Edge installations,
then PATH. To override discovery, set
`$env:DESIGN_CHROME = 'C:\Program Files\Google\Chrome\Application\chrome.exe'`.
Use trusted HTML only. Full Windows Chrome/Edge runs the probe in a
fixed-size srcdoc frame to avoid minimum window sizes. Pages that need
top-level navigation or rely on their URL may behave differently.
Prefer Playwright's headless shell for these pages.

For MCP, set the example's `command` to the full path from
`(Get-Command python.exe).Source`, and the last argument to the absolute
path to `scripts/mcp_server.py`. Use forward slashes in JSON paths.
The skill-only ZIP contains a single `lean-design-system/` directory. Extract
that directory into the host's skills folder. The root `SKILL.md` is the
Agent Skill entry point. Register the optional stdio server separately
when the host supports MCP. No desktop setup or HTTP service is required.

### 检查设置

在 Agent 中请求「打开设计检查设置」。支持 MCP Apps 的宿主可以内嵌显示设置面板，
选择串行或并行后保存。普通 MCP 宿主可以通过对话调用同一组工具。
只加载 Skill 的宿主不会自动获得 MCP 面板。默认串行。

`get_browser_settings` returns the current preference. Only call
`set_browser_mode` with explicit user intent. Both return structured content.
See [the integration contract](references/integration.md) for embedding and automation.

For full regression coverage run `python -I -X utf8 -m unittest discover -s tests -v`
with Git and the review dependencies installed. Tests redirect user profiles
and caches to temporary folders. The packaging test builds a temporary
Git snapshot of the runtime files. A release still requires a clean diff
against the actual repository index. Tests include CLI,
persistence recovery, seven original MCP tools, the new browser review
tool, malformed plans, negative controls and image comparisons.

## MCP

`scripts/mcp_server.py` is a stdio MCP server (2025-06-18) exposing
the same tools. See `references/mcp-config.example.json` for a client
config snippet; adjust the path to where you installed the skill.

Latest consolidated verification summary: [acceptance/v1.1.1-20261228/SUMMARY.md](acceptance/v1.1.1-20261228/SUMMARY.md) (index: [acceptance/README.md](acceptance/README.md)). See [the acceptance criteria](ACCEPTANCE.md) for the evidence required for both design quality and cost. Run the additional prompt checks with `python -I -B -X utf8 tests/prompt_matrix.py`.

## Docs

- `SKILL.md` — agent operating manual and trigger description
- `ACCEPTANCE.md` — quality standard (beauty, efficiency, stability,
  security, craft) and pass thresholds
- `DESIGN-GUIDE.md` — how to design agent plugins like this one
- `UPSTREAM.md` — vendored sources, licences, update procedures
- `acceptance/` — acceptance evidence (baselines, blind judging,
  attack/defence records); not needed at runtime

## Licences

Local wrapper and docs are the author's. Vendored components keep
their own licences: ui-ux-pro-max (MIT) and axe-core (MPL-2.0), see
`UPSTREAM.md` and the LICENSE files under `upstream/`.
