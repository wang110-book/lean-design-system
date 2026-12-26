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
For the skill alone, copy `SKILL.md`, `skill.yaml`, `UPSTREAM.md`,
`scripts/`, `references/` and `upstream/` together to the skill directory.
Restart the client or start a fresh session after installing.

Run `python -I -X utf8 tests/test_runtime.py` in a full checkout for
CLI, concurrent persistence, recovery, browser and seven MCP tool checks.
Tests write only temporary projects and use the bundled HTML fixtures.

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
