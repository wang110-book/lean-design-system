# Install lean-design-system

Two installation routes; pick **one per host** and do not register both
copies of the MCP service:

1. **Native plugin** (`tools/package_skill.py --plugin` or
   `--marketplace`): bundles the skill with host plugin manifests and a
   local marketplace index for Codex / Antigravity / ZCode. The host
   manages the MCP registration; service names are `lean-ui`
   (Codex/ZCode) and `ui` (Antigravity). See README "本地插件市场".
2. **Skill + MCP** (`scripts/install.py`, this document): copies the
   skill folder into the platform's skills directory and registers
   `scripts/mcp_server.py` in the platform's MCP config. Use this for
   Claude Code and any host without the plugin route, or when you want
   the plain files. Copying the folder alone does not register the MCP
   server; that is the step people miss, and then the tools never
   appear in the MCP list. The standalone MCP service name is
   `lean-design-system`.

If you previously installed one route and switch to the other, uninstall
the old route first (below) so the host does not load two copies.

## One command (skill + MCP route)

From this folder:

```sh
python3 scripts/install.py --platform all          # claude|codex|zcode|antigravity|all
python3 scripts/install.py --platform codex --dry-run
python3 scripts/install.py --platform all --force  # replace existing skill (backed up)
python3 scripts/install.py --platform all --uninstall
python3 scripts/install.py --platform all --home /tmp/test-home  # isolated test install
```

Windows: if `python` opens the Microsoft Store, use the `py` launcher.
Run the installer with `py -3 scripts\install.py ...` and pass
`--python "py -3"` so the registered MCP entry also uses it (or pass an
absolute `python.exe` path). Keep the directory named
`lean-design-system`.

`--home DIR` installs under DIR instead of your real home (testing).
Codex registration uses Python 3.11+ or the optional tomli package on
Python 3.10. It validates config.toml before copying the skill, including
on forced upgrades. Conflicting commands or arguments require manual
resolution. Other platforms still install if one config fails validation.
For JSON hosts a failed registration can leave the skill copy in place.
Correct the config and run the installer again.

The installer copies the skill (excluding `acceptance/` evidence,
`tests/` and `__pycache__`), registers the MCP server, backs up every
config it edits with a timestamp, is idempotent, and refuses to edit a
config it cannot parse. It never overwrites an existing skill folder
without `--force`.

## Dependencies

- Python 3.10+ on PATH (`python3`; Windows `python` or `py -3`).
- `verify` needs a headless Chromium/Chrome: it checks
  `$DESIGN_CHROME`, then `~/workspace/opt/chromium-headless/`, then
  the Playwright cache, then `chromium`/`google-chrome` on PATH. On
  Windows it also checks standard Chrome/Edge installs; set
  `DESIGN_CHROME` to `chrome.exe` if discovery fails.
- Optional browser review (`scripts/review.py`, MCP `review_ui`):
  Playwright + Pillow, pinned in `scripts/review-requirements.txt`.
  Install them in the isolated runtime described in
  `references/review-guide.md`; the installer does not install them,
  and everything except review works without them.
- `scripts/recommend.py` (workflow/constraint adapter) and the
  settings panel (`scripts/settings.html`, served by the MCP server to
  hosts with MCP Apps support; ask the agent to open 设计检查设置) need
  no extra dependencies. Plain MCP hosts use the same settings tools
  conversationally.

## Manual install per platform

Replace `<skill>` below with the installed skill folder's **absolute**
path. Merge the JSON snippets into your existing config; do not
replace the whole file, and create parent directories first.
MCP entry everywhere is the same command:
`python3 -I -X utf8 <skill>/scripts/mcp_server.py`
(Windows: `py -3 -I -X utf8 <skill>/scripts/mcp_server.py`, i.e.
command `py`, args `["-3", "-I", "-X", "utf8", ...]`).

### Claude Code

- Skill: `~/.claude/skills/lean-design-system/`
- MCP: `~/.claude/settings.json`, merge into `mcpServers`:

```json
{"mcpServers": {"lean-design-system": {"command": "python3",
  "args": ["-I", "-X", "utf8", "<skill>/scripts/mcp_server.py"]}}}
```

- Restart Claude Code. Verify: `/lean-design-system` invokes the
  skill; `/mcp` lists lean-design-system.

### Codex

- Skill: `~/.codex/skills/lean-design-system/`
- MCP: `~/.codex/config.toml` (note snake_case `mcp_servers`;
  `.mcp.json` is only for plugin-contributed servers):

```toml
[mcp_servers.lean-design-system]
command = "python3"
args = ["-I", "-X", "utf8", "<skill>/scripts/mcp_server.py"]
```

- Restart Codex (required to pick up config changes).
  Verify: Settings → MCP shows lean-design-system, or `codex mcp list`.

### ZCode

- Skill: `~/.zcode/skills/lean-design-system/`
- MCP: `~/.zcode/cli/config.json`, key `mcp.servers`
  (workspace scope: `<project>/.zcode/config.json`; the
  `~/.agents/mcp.json` `mcpServers` form is a compatibility fallback):

```json
{"mcp": {"servers": {"lean-design-system": {"command": "python3",
  "args": ["-I", "-X", "utf8", "<skill>/scripts/mcp_server.py"]}}}}
```

- Settings → Skills: refresh and enable. Settings → MCP Servers shows
  lean-design-system. Invoke in chat with `$lean-design-system`.

### Antigravity (App / IDE / CLI)

- Skill (global, all three surfaces):
  `~/.gemini/config/skills/lean-design-system/`
  Workspace alternative: `<project>/.agents/skills/lean-design-system/`.
  The IDE also reads legacy `~/.gemini/antigravity/skills/`.
- MCP: `~/.gemini/config/mcp_config.json`:

```json
{"mcpServers": {"lean-design-system": {"command": "python3",
  "args": ["-I", "-X", "utf8", "<skill>/scripts/mcp_server.py"]}}}
```

- Restart Antigravity or open a new conversation (CLI: `/skills reload`).
  Verify: skill listed under Customizations, invoke
  `/lean-design-system`; MCP tools appear in the MCP list. On this
  route it is a Skill plus MCP server, not a plugin, so it does not
  show in the plugin list.

## Verify any install

```sh
python3 -I -X utf8 <skill>/scripts/design.py validate   # exit 0
python3 -I -X utf8 <skill>/scripts/design.py search "仪表盘 配色" --domain ux
python3 -I -X utf8 <skill>/scripts/registries_fetch.py --offline
python3 -I -X utf8 <skill>/scripts/update_corpus.py --check
```

MCP smoke test (initialize + tools/list over stdio, Unix):

```sh
printf '%s\n%s\n' \
 '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"t","version":"0"}}}' \
 '{"jsonrpc":"2.0","id":2,"method":"tools/list"}' \
 | python3 -I -X utf8 <skill>/scripts/mcp_server.py
```

The server logs to stderr; stdout is clean JSON. Expect a protocol
response and the design tools including search, system generation,
registries, reference, verify, review and browser-settings tools.

## Corpus updates

`scripts/update_corpus.py --check` reports whether the vendored
ui-ux-pro-max snapshot is behind upstream; running it without flags
stages, patch-checks, validates and smoke-tests a newer snapshot and
swaps it in only when everything passes (see UPSTREAM.md). axe-core is
pinned and never auto-updated. `scripts/registries_fetch.py` refreshes
the shadcn registry directory into a local cache; the curated,
licence-checked six in `references/registries.json` stay the defaults.

## Uninstall

`python3 scripts/install.py --platform <name> --uninstall` removes the
skill folder and the MCP entry (both backed up first). Manual: delete
the skill folder and remove the `lean-design-system` entry from the
platform MCP config, then restart the platform. For the plugin route,
uninstall through the host's plugin/marketplace UI instead.

## Troubleshooting

- Skill not visible: wrong folder or nested too deep
  (`skills/<name>/SKILL.md`, one level), or the app was not restarted.
- MCP tools missing: server not registered in that platform's config
  (copying the skill folder is not enough), config edited while the
  app was running, both install routes registered at once, or
  `python3` not on the PATH the app sees — use an absolute python
  path (`--python`) in the MCP entry then. On Windows a `python`
  that opens the Microsoft Store means use `py -3`.
- verify exits 2: no Chromium found; set `DESIGN_CHROME`.
- review unavailable: install the optional Playwright + Pillow
  runtime per `references/review-guide.md`.

## Licences

The project's own code and docs are MIT (root `LICENSE`). Vendored
components keep their own licences: ui-ux-pro-max MIT
(`upstream/ui-ux-pro-max/LICENSE`), axe-core MPL-2.0
(`upstream/axe-core/LICENSE`). See `UPSTREAM.md`.
