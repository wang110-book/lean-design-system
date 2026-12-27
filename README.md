# Lean Design System

An Agent Skill (agentskills.io format) that lets an agent apply real
design systems accurately and efficiently, with low token cost, using
vendored open-source community tooling instead of hand-written rules.

## Install

Choose one installation method per host. A **local marketplace** includes
the skill and MCP tools together. The **skill-only** archive is for hosts
that only load Agent Skills or already have a separate MCP registration.
Avoid registering both copies of the same service.

### 本地插件市场

将 `lean-tools-windows.zip` 解压到稳定的短路径，保留隐藏目录。运行环境需要能在
PATH 中找到 Python 3.10+ 的 `python`。检查功能依赖见[审查说明](references/review-guide.md)。

| 宿主 | 选择的本地目录 |
| --- | --- |
| Codex | 添加包含 `.agents/plugins/marketplace.json` 的解压根目录，再安装 lean-design-system |
| Antigravity | 从解压根目录下的 `lean-design-system` 文件夹安装插件 |
| ZCode | 将包含 `marketplace.json` 的解压根目录添加为本地市场，再安装 lean-design-system |

更新后开启新会话。若以前已单独配置同名 MCP 和 Skill，请保留一种方式以免重复注册。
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

## Review the running UI

Keep `verify` for quick accessibility and geometry checks. For screenshots,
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
and screenshots stay under `~/.cache/lean-design-system/reviews/`.
Use only trusted local fixtures and test data. Browser actions are explicit.

### 检查设置

在 Agent 中请求「打开设计检查设置」。支持 MCP Apps 的宿主可以内嵌显示设置面板，
选择串行或并行后保存。普通 MCP 宿主可以通过对话调用同一组工具。
只加载 Skill 的宿主不会自动获得 MCP 面板。默认串行。

`get_browser_settings` returns the current preference. Only call
`set_browser_mode` with explicit user intent. Both return structured content.
See [the integration contract](references/integration.md) for embedding and automation.

For full regression coverage run `python -I -X utf8 -m unittest discover -s tests -v`
in a checkout with review dependencies installed. Tests include CLI,
persistence recovery, seven original MCP tools, the new browser review
tool, malformed plans, negative controls and image comparisons.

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

For an unrecognized brief or conflicting constraints the generator can
exit 1 before writing. Clarify the target screen, choose one style and
one appearance, then retry. A catalog-only match needs manual layout
review. Matching is deterministic and rule-based. It does not understand
all negations or compound briefs. Give separate screens separate names.

The matching revision is part of the generation fingerprint. Read and
back up existing work before regenerating an older master. For a safe
comparison use a new project name. See [persist guide](references/persist-guide.md)
before using `--force`, which replaces the specified generated files.

## Use

From the skill root:

```sh
DESIGN="python3 -I -X utf8 scripts/design.py"
$DESIGN search "dashboard color palette" --domain ux   # Chinese auto-translates
$DESIGN system "saas dashboard analytics" -p MyApp      # generate a design system
$DESIGN system "saas dashboard" -p MyApp --persist --output-dir <project root>
$DESIGN registries 动效                                  # component libraries
$DESIGN reference craft                                  # one reference section
$DESIGN verify page.html                                 # accessibility + craft smoke check
$DESIGN validate                                         # self-check
```

Agents should read `SKILL.md` first; it is the operating manual.
Default budget: one system generation, at most two searches, plus
verify.

## MCP

`scripts/mcp_server.py` is a stdio MCP server (2025-06-18) exposing
the same tools. See `references/mcp-config.example.json` for a client
config snippet; adjust the path to where you installed the skill.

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
