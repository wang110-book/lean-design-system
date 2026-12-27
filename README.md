# Lean Design System

An Agent Skill (agentskills.io format) that lets an agent apply real
design systems accurately and efficiently, with low token cost, using
vendored open-source community tooling instead of hand-written rules.

## Install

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
For the skill alone, copy `SKILL.md`, `skill.yaml`, `UPSTREAM.md`, `检查设置.pyw`,
`scripts/`, `references/` and `upstream/` together to the skill directory.
Restart the client or start a fresh session after installing.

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

在 Windows 上双击 [检查设置.pyw](检查设置.pyw)，在浏览器中选择「串行检查」或「并行检查」，点击「保存设置」。
默认串行。需要切回时点击「恢复默认」再保存。当前 Windows 用户的各个安装副本共用设置，
从下一次快速检查和视觉审查开始生效，正在运行的任务不受影响。

Double-click `检查设置.pyw` to open the local settings panel. Choose serial
(default) or up to two parallel browser checks, then save. The next
`verify` or `review` uses the saved preference, including calls via MCP.
The panel stops after five minutes of inactivity. Reopen the launcher
to edit settings again. See the [review guide](references/review-guide.md).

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
