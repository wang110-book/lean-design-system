# Lean Design System

An Agent Skill (agentskills.io format) that lets an agent apply real
design systems accurately and efficiently, with low token cost, using
vendored open-source community tooling instead of hand-written rules.

## Install

Copy this folder into your agent's skills directory, e.g.
`~/.claude/skills/lean-design-system/` or `~/.codex/skills/`.
Requires python3. The `verify` command also needs a headless
Chromium/Chrome: it looks at `$DESIGN_CHROME`, then
`~/workspace/opt/chromium-headless/`, then the Playwright cache, then
`chromium`/`google-chrome` on PATH. On Windows, install Chrome and
set `DESIGN_CHROME` to its path if it is not on PATH.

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
