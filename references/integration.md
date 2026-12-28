# Agent integration

Native packages contain one copy under `skills/lean-design-system/`.
The Codex manifest resolves the worker from the plugin working directory.
Antigravity expands `${PLUGIN_ROOT}` and uses the short server name `ui`
to keep namespaced tools within its length limit. ZCode expands
`${ZCODE_PLUGIN_ROOT}`. Discover actual tool names via the host instead of
assuming a fixed prefix. No MCP configuration edits are needed for a native install.

The portable skill-only unit is a single `lean-design-system/` directory. Hosts
that discover Agent Skills read `SKILL.md`. A host can separately start
`scripts/mcp_server.py` over stdio using its Python interpreter and the
installed path. See `mcp-config.example.json`. Resolve paths at install time.
No desktop launcher, HTTP listener, browser auto-start or e2e dependency.
The optional browser checks require Chromium. Full reviews also require the
isolated Python dependencies described in the [review guide](review-guide.md).

## Settings

Version 1.1.1 distinguishes native services (`lean-ui` in Codex and ZCode,
`ui` in Antigravity) from the standalone `lean-design-system` example.
Settings and completed check responses include `source`. A kind of `plugin`
means the launch arguments, local install layout, version and declared
worker agree. `standalone` means no package launch argument, and
`unverified` means the metadata mismatch requires investigation.
This is diagnostic information, not a host attestation. For acceptance,
match the host's installation record and active connection, process ID
and worker location independently. Do not read provider configuration.
After changing mode read it back through the same server, then restore
the original preference. A selection alone does not persist a change.

For native-plugin acceptance use the plugin's own service (`lean-ui` for
Codex and ZCode, `ui` for Antigravity). Call `get_browser_settings` first.
Compare source.kind, host and version with host plugin inventory. A standalone
service is valid for skill-only use but cannot demonstrate native installation.
Do not inspect user secrets, provider settings or protected client configs.

For 检查设置 or browser scheduling, call `get_browser_settings` in the connected
plugin's MCP server (the host may prefix tool names, e.g. Antigravity uses
the plugin's `ui` server). Use `set_browser_mode` only on explicit user
request, with mode `serial` (default) or `parallel`. Do not create launchers,
start web servers or modify host preferences.

Use `get_browser_settings` with empty arguments. An MCP Apps host can
render the linked `ui://lean-design-system/settings.html` resource in its
sandbox. The panel uses the [MCP Apps bridge](https://github.com/modelcontextprotocol/ext-apps/blob/main/specification/2026-01-26/apps.mdx).
Plain MCP hosts use the same tools through conversation. Only save on the
user's request with `set_browser_mode` and `{"mode":"serial"}` or
`{"mode":"parallel"}`. Both tools return mode, broken, cpus and maxConcurrent.
The preference applies to the OS user on the machine running the plugin.
A remote host may use a different profile. No host configuration is edited.

## Optional automation adapter

Call `review_ui` with the absolute path to a local plan under `path`.
Optional `previous` and `baseline` paths refer to earlier reports.
`verify_page` accepts an HTML file under `path`. For both tools,
first reject protocol errors, isError, missing or unknown results.
Read `structuredContent` with schemaVersion 1, status and exitCode.

| Status | Exit | Consumer action |
| --- | --- | --- |
| pass | 0 | Accept the checks actually covered by the plan |
| findings | 1 | Inspect findings, ask for repair and retest |
| incomplete | other | Do not accept, diagnose the failed run |

Completed reviews include reportPath to local report.json. Use its issues,
flows, untested and multi fields to evaluate actual coverage. The caller
owns gate decisions. No e2e hooks, history or configuration are installed.

## MCP vs CLI consistency

MCP design tools shell out to the same `scripts/design.py`; stdout,
stderr prompts and exit code are mirrored in the tool text
(`[in-role prompts...]` header, trailing `[exit N]`, isError on
non-zero). Verified identical for search/system/registries/
reference/master/verify/report/validate on 2026-12-27.
Intentional differences: MCP validates arguments against the tool
schema first (unknown domain/stack or out-of-range dials are
JSON-RPC protocol errors listing valid values, not tool errors);
MCP path arguments must be existing files with the expected suffix
outside system/credential directories (CLI verify renders a
non-HTML file with a warning); MCP has no `--json` search output,
no `report --all/--clear/--json`, and no screenshot tool (use
review_ui or the CLI). Verify advisory dedup state is shared
between CLI and MCP runs of the same file.
