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
