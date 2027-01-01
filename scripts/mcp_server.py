#!/usr/bin/env python3
"""MCP stdio server for lean-design-system.

Minimal stdlib JSON-RPC 2.0 implementation of the Model Context
Protocol (2025-06-18): initialize, notifications/initialized,
tools/list, tools/call, resources/list, resources/read, ping. The official Python SDK is not vendored
because it pulls pydantic and a large dependency tree for what is, on
stdio, newline-delimited JSON-RPC; see UPSTREAM.md. Design tools shell
out to scripts/design.py with an argument list (never a shell), so all
wrapper guardrails, token caps and verify network blocking apply
unchanged. Stdout carries protocol messages only; logs go to stderr.
"""
import json
import os
import re
import subprocess
import sys
import runpy
from pathlib import Path

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DESIGN = os.path.join(ROOT, "scripts", "design.py")

def _load_shared():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "_shared", os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "_shared.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

_shared = _load_shared()
VERSION = _shared.VERSION
PROTOCOL = "2025-06-18"
SUPPORTED = {"2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05"}
SETTINGS_UI = {"uri": "ui://lean-design-system/settings.html",
               "name": "Lean Design System 设置与更新",
               "mimeType": "text/html;profile=mcp-app",
               "_meta": {"ui": {"prefersBorder": False}}}
_CLIENT_INFO = {}
_CLIENT_CAPABILITIES = {}
_MOD_CACHE = {}
MAX_OUT = 12000
# One protocol message per line; tool arguments are capped far below
# this, so 1MB is generous for initialize/clientInfo while keeping a
# hostile peer from making the server buffer or echo unbounded input.
MAX_MSG = 1024 * 1024
MAX_DEPTH = 64
ECHO_CAP = 200
DOMAINS = _shared.DOMAINS
STACKS = _shared.STACKS


def _schema(props, required=()):
    return {"type": "object", "properties": props,
            "required": list(required), "additionalProperties": False}


def _str(desc, **kw):
    return {"type": "string", "description": desc, **kw}


TOOLS = [
    {
        "name": "search_design",
        "description": (
            "Search the vendored design guidance (UX rules, styles, "
            "palettes, typography, landing patterns, charts, icons, "
            "animation, stack implementation detail) by keywords. "
            "Use for a targeted concern such as spacing, contrast or "
            "focus states; do not use to generate a whole design system "
            "(generate_system) or for component libraries "
            "(list_registries). Input: query in English (best) or "
            "Chinese (auto-translated through a keyword dictionary, "
            "translation shown in the result; unmapped Chinese warns), "
            "domain or stack (explicit recommended; omitting both "
            "auto-detects and warns inline, passing both errors), "
            "optional max_results 1-5. Returns at most 5 capped "
            "results. Errors: unknown domain/stack is a protocol "
            "error listing valid values; empty query is a tool "
            "error naming the fix; off-topic results mean "
            "retry once narrower, then say no verified match."),
        "inputSchema": _schema({
            "query": _str("Keywords, English best or Chinese "
                          "auto-translated, 2-5 terms plus one "
                          "constraint.", maxLength=500),
            "domain": {"type": "string", "enum": DOMAINS,
                       "description": "Guidance domain. Mutually "
                                      "exclusive with stack."},
            "stack": {"type": "string", "enum": STACKS,
                      "description": "Implementation stack. Mutually "
                                     "exclusive with domain."},
            "max_results": {"type": "integer", "minimum": 1,
                            "maximum": 5, "default": 3},
        }, ["query"]),
        "annotations": {"readOnlyHint": True, "openWorldHint": False},
    },
    {
        "name": "generate_system",
        "description": (
            "Generate a complete design system (pattern, style, palette "
            "tokens, typography, effects, avoid list) for a product. Use "
            "for a new project, page or system-wide visual direction; "
            "do not use for one targeted rule (search_design). Input: "
            "query '<product type> <industry> <keywords>' in English "
            "(best) or Chinese (auto-translated, translation shown), "
            "project_name, optional dials 1-10, lang such as zh-Hans, "
            "tokens dtcg/css/designmd. WRITE OPERATION when persist is "
            "true: writes design-system/<slug>/MASTER.md (plus page "
            "overrides) under output_dir, which must be an existing "
            "project root; designmd=true also writes DESIGN.md there "
            "(tokens=designmd with persist does the same) and refuses "
            "to overwrite an existing one unless force "
            "(force backs it up and destroys hand edits in the named "
            "files). Returns the system markdown, or the written paths "
            "when persisting, plus in-role warnings about contrast "
            "traps and pattern mismatch that must be heeded. The "
            "workflow takes priority over product defaults. Unknown "
            "or conflicting briefs can return an error before writing. "
            "Clarify the intended screen, appearance or style and retry."),
        "inputSchema": _schema({
            "query": _str("Product description, English best or "
                          "Chinese auto-translated.", maxLength=500),
            "project_name": _str("Project name, stabilises the slug.",
                                 maxLength=100),
            "persist": {"type": "boolean", "default": False,
                        "description": "Write files under output_dir."},
            "output_dir": _str("Existing project root. Required when "
                               "persist is true.", maxLength=1000),
            "pages": {"type": "array", "maxItems": 20,
                      "items": {"type": "string", "maxLength": 100},
                      "description": "Page override names, persist only."},
            "tokens": {"type": "string",
                       "enum": ["dtcg", "css", "designmd"],
                       "description": "Export tokens (including the "
                                      "craft duration/easing/shadow/"
                                      "radius scale) instead of the "
                                      "system markdown."},
            "designmd": {"type": "boolean", "default": False,
                         "description": "Also write DESIGN.md at the "
                                        "project root (persist only)."},
            "force": {"type": "boolean", "default": False,
                      "description": "Overwrite named persisted files, "
                                     "destroying hand edits there."},
            "variance": {"type": "integer", "minimum": 1, "maximum": 10},
            "motion": {"type": "integer", "minimum": 1, "maximum": 10},
            "density": {"type": "integer", "minimum": 1, "maximum": 10},
            "lang": _str("Language tag such as zh-Hans for CJK fonts.",
                         maxLength=20),
            "brand": _str("Optional brand hex colour (#RGB or #RRGGBB) to derive a harmonised tonal palette.",
                          maxLength=16),
        }, ["query"]),
        "annotations": {"readOnlyHint": False, "destructiveHint": True,
                        "openWorldHint": False},
    },
    {
        "name": "list_registries",
        "description": (
            "Search the merged shadcn registry directory: six curated "
            "licence-checked libraries (marked * curated) plus the "
            "official directory from local cache/network (700+ entries, "
            "licence unknown, check before use). No keyword lists the "
            "curated six with counts; keyword search covers the full "
            "directory, capped at 20 shown with a total count. Offline "
            "or no cache falls back to the curated six and says so. "
            "Chinese aliases such as 动效 match the curated six. Use "
            "before picking a ready-made component or effect; do not "
            "use for design rules (search_design). Returns namespace, "
            "licence, install command and the stack gate: direct "
            "install only in React+Tailwind+Motion, port the effect "
            "for plain HTML. Input: optional keyword, offline, "
            "refresh. No match is an explicit empty result, not an "
            "error; a non-string keyword is a protocol error."),
        "inputSchema": _schema({
            "keyword": _str("Optional filter keyword.", maxLength=100),
            "offline": {"type": "boolean", "default": False,
                        "description": "Never touch the network; cache or curated six only."},
            "refresh": {"type": "boolean", "default": False,
                        "description": "Ignore cache TTL and refetch the directory."},
        }),
        "annotations": {"readOnlyHint": True, "openWorldHint": True},
    },
    {
        "name": "get_reference",
        "description": (
            "Extract one reference section by keyword (layout for the "
            "spacing scale, accessibility, forms; craft, "
            "micro-interactions, skeleton or 质感 for the craft guide: "
            "states, perceived performance, motion/elevation tokens, "
            "keyboard). Use when a rule family is needed in "
            "full; do not use for a single fact (search_design is "
            "cheaper). Returns one capped section; a truncation marker "
            "gives the offset to continue with. Unknown keyword is a "
            "tool error listing what exists."),
        "inputSchema": _schema({
            "keyword": _str("Section keyword.", maxLength=100),
            "offset": {"type": "integer", "minimum": 0, "default": 0},
        }, ["keyword"]),
        "annotations": {"readOnlyHint": True, "openWorldHint": False},
    },
    {
        "name": "review_ui",
        "description": (
            "Review a trusted local HTML page or a JSON plan with multiple pages and "
            "scripted user flows. Captures screenshots in a new local report directory. "
            "Returns findings, repair instructions and report paths. Fix source files "
            "and repeat the same plan with previous set to the prior report.json. "
            "Optional page.primary CSS selector checks task visibility and brand colour. "
            "Use recovery:true on a continued draft with 390/1280 flows for one targeted retest. "
            "Use baseline only for a separately approved passing screenshot reference. "
            "Exit 1 indicates findings, 2 means incomplete. See references/review-guide.md."),
        "inputSchema": _schema({
            "path": _str("Local plan.json or trusted HTML path", maxLength=1000),
            "previous": _str("Previous report.json from the same plan", maxLength=1000),
            "baseline": _str("Approved report.json for visual comparison", maxLength=1000),
        }, ["path"]),
        "annotations": {"readOnlyHint": False, "destructiveHint": False, "openWorldHint": False},
    },
    {
        "name": "verify_page",
        "description": (
            "Compliance report for a generated HTML file at "
            "390/768/1280px, not a beauty verdict. Hard failures: "
            "axe serious/critical (contrast, labels, alt), geometry "
            "(overflow, touch targets under WCAG 24px, tiny text, "
            "blank page, focus indicator), craft smoke (silent "
            "buttons, layout-property animation, infinite "
            "non-spinner animation, keyframes without a real "
            "reduced-motion disabling rule; local CSS checked, "
            "remote CSS not), network blocked while rendering. "
            "Advisory warnings only: axe moderate/minor, touch "
            "targets under suggested 44px, motion over 500ms or "
            "linear, transition delay over 300ms. Use before "
            "delivering a page you generated; do not trust it on "
            "hostile pages (spacing, hierarchy, AI-slop, skeleton "
            "quality, empty/error states and optimistic update are "
            "not checked). Input: path to an existing .html file. "
            "Exit semantics 0 no hard failures, 1 hard issues, "
            "2 could not check, mirrored in the text."),
        "inputSchema": _schema({
            "path": _str("Path to the HTML file.", maxLength=1000),
        }, ["path"]),
        "annotations": {"readOnlyHint": True, "openWorldHint": False},
    },
    {
        "name": "get_master_section",
        "description": (
            "List the sections of a persisted MASTER.md, or extract one "
            "section by keyword (color, typography, pattern) without "
            "reading the whole file. Use when a project already has a "
            "persisted system; do not use to create one "
            "(generate_system with persist). Input: path to MASTER.md, "
            "optional section keyword and offset (offset requires "
            "section). Unknown section is a "
            "tool error listing the sections."),
        "inputSchema": _schema({
            "path": _str("Path to MASTER.md.", maxLength=1000),
            "section": _str("Optional section keyword.", maxLength=100),
            "offset": {"type": "integer", "minimum": 0, "default": 0},
        }, ["path"]),
        "annotations": {"readOnlyHint": True, "openWorldHint": False},
    },
    {
        "name": "validate_skill",
        "description": (
            "Validate this skill itself: upstream data, licences, "
            "registry records, SKILL.md frontmatter compliance and "
            "reference integrity. Use after updating vendored upstream "
            "or when a command behaves oddly; do not use to check a "
            "user page (verify_page). Takes no input. Returns ok or "
            "the list of problems."),
        "inputSchema": _schema({}),
        "_meta": {"ui": {"visibility": ["model", "app"]}},
        "annotations": {"readOnlyHint": True, "openWorldHint": False},
    },
    {
        "name": "get_report",
        "description": (
            "On-demand summary interface: notes recorded by recent "
            "design runs. In-role prompts already appear inline in "
            "each tool result; call this only when the user asks for "
            "a summary or a past result needs explaining. Do not "
            "call it routinely after other tools."),
        "inputSchema": _schema({}),
        "_meta": {"ui": {"visibility": ["model", "app"]}},
        "annotations": {"readOnlyHint": True, "openWorldHint": False},
    },
]
TOOLS.extend([
    {"name": "get_browser_settings",
     "description": "Show browser settings, host platform info, and runtime source (检查设置、宿主平台、插件来源).",
     "inputSchema": _schema({}),
     "_meta": {
         "ui": {
             "resourceUri": SETTINGS_UI["uri"],
             "surface": "settings",
             "visibility": ["model", "app"],
         },
         "com.google.antigravity/ui": {
             "entrypoints": [
                 {"type": "aux_pane", "title": "设计系统"},
                 {"type": "global", "title": "设计系统"},
             ]
         },
     },
     "annotations": {"readOnlyHint": True, "openWorldHint": False}},
    {"name": "set_browser_mode",
     "description": "Save the user's browser check mode only when explicitly requested. Applies to future checks.",
     "inputSchema": _schema({"mode": _str("Scheduling preference", enum=["serial", "parallel"])}, ["mode"]),
     "_meta": {"ui": {"visibility": ["model", "app"]}},
     "annotations": {"readOnlyHint": False, "destructiveHint": True,
                     "idempotentHint": True, "openWorldHint": False}},
    {"name": "check_plugin_update",
     "description": "Check official GitHub stable releases for incremental plugin updates (检查更新). Read-only: returns version diff, release notes, changed file preview, and a one-time HMAC planToken.",
     "inputSchema": _schema({}),
     "_meta": {"ui": {"resourceUri": SETTINGS_UI["uri"], "visibility": ["model", "app"]}},
     "annotations": {"readOnlyHint": True, "openWorldHint": True}},
    {"name": "apply_plugin_update",
     "description": "Apply a verified incremental plugin update using the one-time planToken returned by check_plugin_update. Performs SHA-256 verification, atomic writes, and rollback on failure; preserves user settings and project MASTER.md. Call only after explicit user confirmation.",
     "inputSchema": _schema({
         "planToken": _str("One-time HMAC update plan token from check_plugin_update.", maxLength=512),
     }, ["planToken"]),
     "_meta": {"ui": {"visibility": ["model", "app"]}},
     "annotations": {"readOnlyHint": False, "destructiveHint": True, "openWorldHint": True}},
])
TOOL_MAP = {t["name"]: t for t in TOOLS}


def runtime_source():
    """Describe this package launch. Host registration is verified separately."""
    source = dict(kind="standalone", version=VERSION, pid=os.getpid())
    if len(sys.argv) != 3 or sys.argv[1] != "--plugin-host":
        return source
    source["kind"] = "unverified"
    host = sys.argv[2]
    if host not in ("codex", "antigravity", "zcode"):
        return source
    skill = Path(ROOT).resolve()
    plugin = skill.parent.parent
    if skill != plugin / "skills" / "lean-design-system":
        return source
    manifest = plugin / f".{host}-plugin" / "plugin.json"
    root_manifest = plugin / "plugin.json"
    config = plugin / "mcp_config.json" if host == "antigravity" else manifest.with_name("mcp.json")
    key = "ui" if host == "antigravity" else "lean-ui"
    try:
        if host == "antigravity" and not manifest.is_file() and root_manifest.is_file():
            manifest = root_manifest
        for path in (manifest, config):
            if not path.is_file() or path.resolve() != path or path.stat().st_size > 65536:
                return source
        meta = json.loads(manifest.read_bytes())
        if host == "antigravity" and manifest != root_manifest and root_manifest.is_file():
            if root_manifest.resolve() != root_manifest or root_manifest.stat().st_size > 65536:
                return source
            root_meta = json.loads(root_manifest.read_bytes())
            if root_meta["name"] != meta["name"] or root_meta["version"] != meta["version"]:
                return source
        declared = json.loads(config.read_bytes())["mcpServers"][key]["args"]
        prefix = {"codex": ".", "zcode": "${ZCODE_PLUGIN_ROOT}", "antigravity": "${PLUGIN_ROOT}"}[host]
        expected = prefix + "/skills/lean-design-system/scripts/mcp_server.py"
        if (meta["name"] == skill.name and meta["version"] == VERSION
                and declared[-3:] == [expected, "--plugin-host", host]
                and (host == "antigravity" or meta["mcpServers"] == f"./.{host}-plugin/mcp.json")):
            source.update(kind="plugin", host=host, service=key)
    except (OSError, ValueError, KeyError, TypeError, RuntimeError):
        pass
    return source


def _load_sibling(filename):
    """Load and cache a sibling script so stateful modules keep HMAC secrets."""
    mod = _MOD_CACHE.get(filename)
    if mod is None:
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            filename.removesuffix(".py"),
            str(Path(__file__).with_name(filename)),
        )
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _MOD_CACHE[filename] = mod
    return mod


def detect_host_info(source=None):
    src = source if source is not None else runtime_source()
    client_name = str(_CLIENT_INFO.get("name") or "")
    exts = _CLIENT_CAPABILITIES.get("extensions")
    exts = exts if isinstance(exts, dict) else {}
    host = None
    if src.get("kind") == "plugin" and src.get("host") in ("antigravity", "zcode", "codex"):
        host = src["host"]
    elif len(sys.argv) == 3 and sys.argv[1] == "--plugin-host" and sys.argv[2] in ("antigravity", "zcode", "codex"):
        host = sys.argv[2]
    elif "com.google.antigravity/ui" in exts or re.search(r"antigravity", client_name, re.I):
        host = "antigravity"
    elif re.search(r"zcode", client_name, re.I) or os.environ.get("ZCODE_PROJECT_DIR"):
        host = "zcode"
    elif re.search(r"codex", client_name, re.I) or os.environ.get("CODEX_CI") or os.environ.get("CODEX_SANDBOX"):
        host = "codex"
    elif re.search(r"claude", client_name, re.I) or os.environ.get("CLAUDE_PROJECT_DIR"):
        host = "claude-code"
    else:
        host = "standalone"

    upd = _load_sibling("plugin_update.py")
    install_root = upd.default_install_root()
    layout = upd.detect_plugin_layout(install_root, host_hint=host)
    display_map = upd.HOST_DISPLAY
    mcp_apps_ui = (
        host in ("antigravity", "zcode")
        or bool(exts.get("io.modelcontextprotocol/ui"))
        or bool(exts.get("com.google.antigravity/ui"))
    )
    hint_map = {
        "antigravity": "支持反重力（Antigravity）内嵌面板与工具调用，更新后需重启 Antigravity 加载新版后端。",
        "zcode": "支持 ZCode 会话侧栏（ui.surfaces）与主题自适应，更新后需重启 ZCode 加载新版后端。",
        "codex": "支持 Codex MCP 工具调用（无内嵌面板时可直接使用文本工具完成设置与更新），更新后请重启 Codex。",
        "claude-code": "支持通过 MCP 文本工具完成设置与更新检查。",
        "standalone": "独立 MCP 服务模式，支持通过 MCP Apps 宿主或文本工具管理设置与更新。",
    }
    return {
        "host": host,
        "displayName": display_map.get(host, host),
        "clientName": clean(client_name, 80) if client_name else "",
        "layout": layout,
        "updatable": layout not in ("source", "unknown"),
        "version": VERSION,
        "mcpAppsUi": mcp_apps_ui,
        "hostRestartLabel": display_map.get(host, "宿主平台"),
        "hint": hint_map.get(host, ""),
    }


def _json_tool_result(payload, is_error=False):
    return {
        "structuredContent": payload,
        "content": [{"type": "text", "text": json.dumps(payload, ensure_ascii=False)}],
        "isError": bool(is_error),
    }


def browser_settings(args):
    config = _load_sibling("browser_settings.py")
    path = config.preference_path()
    if "mode" in args:
        config.save(path, args["mode"])
    mode, broken = config.preference(path)
    if "mode" in args and (broken or mode != args["mode"]):
        raise ToolError("Saved mode could not be verified. Reload settings.")
    cpus = os.cpu_count() or 1
    source = runtime_source()
    state = dict(
        mode=mode,
        broken=broken,
        cpus=cpus,
        source=source,
        hostInfo=detect_host_info(source),
        maxConcurrent=2 if mode == "parallel" and cpus >= 4 else 1,
    )
    return _json_tool_result(state)


def handle_plugin_update(name, args):
    upd = _load_sibling("plugin_update.py")
    host_info = detect_host_info()
    if name == "check_plugin_update":
        res = upd.prepare_plugin_update(host_info=host_info)
        return _json_tool_result(res)
    res = upd.apply_prepared_update(args["planToken"], host_info=host_info)
    return _json_tool_result(res)


HOMES = _shared.homes()
READ_BLOCK_DIRS = _shared.read_block_dirs()
WRITE_BLOCK_DIRS = _shared.write_block_dirs(ROOT)
WRITE_BLOCK_EXACT = _shared.write_block_exact()


def _under(path, dirs):
    return _shared.under_any(path, dirs)


def clean(s, cap=ECHO_CAP):
    """Sanitise untrusted text for stderr, errors and tool results."""
    return _shared.escape_text(s, cap=cap, surrogates=True)

def log(msg):
    try:
        sys.stderr.write("mcp: " + clean(msg) + "\n")
        sys.stderr.flush()
    except Exception:
        pass


class ToolError(Exception):
    pass


def run_design(argv, timeout=120):
    try:
        r = subprocess.run([sys.executable, "-I", "-X", "utf8", DESIGN]
                           + argv, capture_output=True, text=True, encoding="utf-8",
                           timeout=timeout)
    except subprocess.TimeoutExpired:
        raise ToolError(f"command timed out after {timeout}s, retry or "
                        "check the input file")
    # design.py already escapes its own output; strip controls again
    # here so no child output can inject terminal sequences into a
    # client that renders tool text raw. Newline/tab are structural.
    strip = _shared.strip_controls
    out = strip(r.stdout)
    if r.stderr.strip():
        out += ("\n[in-role prompts, read before applying the result]\n" if out else "") + strip(r.stderr)
    out += f"\n[exit {r.returncode}]"
    if len(out) > MAX_OUT:
        out = out[:MAX_OUT] + "\n[output truncated]"
    return out, r.returncode


def check_path(path, suffixes, what):
    if not isinstance(path, str) or not path.strip():
        raise ToolError(f"{what} path must be a non-empty string")
    real = os.path.realpath(path)
    if _under(real, READ_BLOCK_DIRS):
        raise ToolError(f"{what} path {clean(path)!r} is inside a system "
                        "or credential directory, refusing")
    if suffixes and not real.lower().endswith(suffixes):
        raise ToolError(f"{what} path must end with "
                        f"{' or '.join(suffixes)}: {clean(path)!r}")
    if not os.path.isfile(real):
        raise ToolError(f"{what} file not found: {clean(path)!r}, "
                        "check the path")
    return real


def check_write_dir(out):
    real = os.path.realpath(out)
    if os.path.dirname(real) == real or any(
            os.path.normcase(real) == os.path.normcase(os.path.abspath(d))
            for d in WRITE_BLOCK_EXACT) or _under(real, WRITE_BLOCK_DIRS):
        raise ToolError(f"output_dir {clean(out)!r} is a system, home, "
                        "credential or skill directory, refusing to "
                        "write there; pass a project subdirectory")
    if not os.path.isdir(real):
        raise ToolError(f"output_dir is not an existing directory: "
                        f"{clean(out)!r}")
    return real


def call_tool(name, args):
    if not isinstance(args, dict):
        raise ToolError("arguments must be an object")
    if name == "search_design":
        argv = ["search", args["query"]]
        # Match CLI semantics: both is an error, neither auto-detects
        # with an inline warning (explicit domain recommended, omit
        # only with a reason). MCP previously hard-errored on
        # neither, diverging from CLI (consistency check 2026-12-27).
        if args.get("domain") and args.get("stack"):
            raise ToolError("pass either domain or stack, not both")
        if args.get("domain"):
            argv += ["--domain", args["domain"]]
        elif args.get("stack"):
            argv += ["--stack", args["stack"]]
        if args.get("max_results"):
            argv += ["-n", str(args["max_results"])]
        return run_design(argv)
    if name == "generate_system":
        if not args.get("persist"):
            stray = [k for k in ("output_dir", "pages", "force")
                     if args.get(k)]
            if stray:
                raise ToolError(
                    f"{stray} only apply with persist=true, refusing "
                    "to silently ignore them; set persist=true or "
                    "drop them")
        if args.get("designmd") and args.get("tokens") not in (
                None, "designmd"):
            raise ToolError("designmd=true conflicts with "
                            f"tokens={args['tokens']!r}, pick one")
        argv = ["system", args["query"]]
        if args.get("project_name"):
            argv += ["-p", args["project_name"]]
        if args.get("persist"):
            out = args.get("output_dir")
            if not out:
                raise ToolError("persist=true requires output_dir, an "
                                "existing project root")
            real = check_write_dir(out)
            argv += ["--persist", "--output-dir", real]
            for page in args.get("pages") or []:
                argv += ["--page", page]
            if args.get("force"):
                argv.append("--force")
            if args.get("designmd"):
                argv.append("--designmd")
        elif args.get("designmd") and not args.get("tokens"):
            argv += ["--tokens", "designmd"]
        if args.get("tokens"):
            argv += ["--tokens", args["tokens"]]
        for dial in ("variance", "motion", "density"):
            if args.get(dial) is not None:
                argv += [f"--{dial}", str(args[dial])]
        if args.get("lang"):
            argv += ["--lang", args["lang"]]
        if args.get("brand"):
            argv += ["--brand", args["brand"]]
        return run_design(argv, timeout=300)
    if name == "list_registries":
        argv = ["registries"]
        if args.get("keyword"):
            argv.append(args["keyword"])
        if args.get("offline"):
            argv.append("--offline")
        if args.get("refresh"):
            argv.append("--refresh")
        return run_design(argv)
    if name == "get_reference":
        argv = ["reference", args["keyword"]]
        if args.get("offset"):
            argv.append(str(args["offset"]))
        return run_design(argv)
    if name == "review_ui":
        argv = ["review", check_path(args["path"], (".json", ".html", ".htm"), "review")]
        for key in ("previous", "baseline"):
            if key in args:
                argv += ["--" + key, check_path(args[key], (".json",), key)]
        return run_design(argv, timeout=200)
    if name == "verify_page":
        path = check_path(args["path"], (".html", ".htm"), "verify")
        return run_design(["verify", path], timeout=300)
    if name == "get_master_section":
        path = check_path(args["path"], (".md",), "master")
        if args.get("offset") and not args.get("section"):
            raise ToolError("offset requires a section to continue "
                            "in, refusing to silently ignore it; "
                            "pass section or drop offset")
        argv = ["master", path]
        if args.get("section"):
            argv.append(args["section"])
            if args.get("offset"):
                argv.append(str(args["offset"]))
        return run_design(argv)
    if name == "validate_skill":
        return run_design(["validate"], timeout=300)
    if name == "get_report":
        return run_design(["report"], timeout=30)
    raise KeyError(name)


def validate_args(tool, args):
    """Strict schema check: unknown fields, wrong types, enum and range
    violations are protocol errors (-32602), not silent defaults."""
    schema = tool["inputSchema"]
    props = schema["properties"]
    if not isinstance(args, dict):
        return "arguments must be an object"
    for key in args:
        if key not in props:
            return (f"unknown argument {clean(key)!r} for "
                    f"{tool['name']}, allowed: {sorted(props)}")
    for key in schema["required"]:
        if key not in args or args[key] is None or args[key] == "":
            return f"missing required argument {key!r} for {tool['name']}"
    for key, val in args.items():
        spec = props[key]
        t = spec.get("type")
        if t == "string" and not isinstance(val, str):
            return f"argument {key!r} must be a string"
        if t == "boolean" and not isinstance(val, bool):
            return f"argument {key!r} must be a boolean"
        if t == "integer" and (not isinstance(val, int)
                               or isinstance(val, bool)):
            return f"argument {key!r} must be an integer"
        if t == "array" and not isinstance(val, list):
            return f"argument {key!r} must be an array"
        if t == "string" and not val.strip():
            # An empty optional string (keyword="", section="",
            # project_name="", lang="") must not silently fall
            # back to the default behaviour.
            return (f"argument {key!r} must not be empty, "
                    "omit it instead")
        if "enum" in spec and val not in spec["enum"]:
            return (f"argument {key!r} must be one of {spec['enum']}, "
                    f"got {clean(val)!r}")
        if t == "string" and "maxLength" in spec \
                and len(val) > spec["maxLength"]:
            return f"argument {key!r} exceeds {spec['maxLength']} chars"
        if t == "string" and key not in ("path", "output_dir"):
            # Values reach design.py as argv; a flag-shaped or
            # control-bearing value is never a legitimate query,
            # keyword, name or language tag here.
            if val.lstrip().startswith("-"):
                return (f"argument {key!r} must not start with a dash, "
                        f"got {clean(val)!r}")
            if any(ord(c) < 32 or 0x7f <= ord(c) <= 0x9f for c in val):
                return f"argument {key!r} contains control characters"
        if t == "integer":
            if "minimum" in spec and val < spec["minimum"]:
                return f"argument {key!r} below minimum {spec['minimum']}"
            if "maximum" in spec and val > spec["maximum"]:
                return f"argument {key!r} above maximum {spec['maximum']}"
        if t == "array":
            if "maxItems" in spec and len(val) > spec["maxItems"]:
                return f"argument {key!r} exceeds {spec['maxItems']} items"
            if not all(isinstance(x, str) for x in val):
                return f"argument {key!r} items must be strings"
            if any(not x.strip() for x in val):
                return (f"argument {key!r} items must not be "
                        "empty, omit them instead")
            item_max = spec.get("items", {}).get("maxLength")
            if item_max and any(len(x) > item_max for x in val):
                return f"argument {key!r} item exceeds {item_max} chars"
            for x in val:
                if x.lstrip().startswith("-") or any(
                        ord(c) < 32 or 0x7f <= ord(c) <= 0x9f for c in x):
                    return (f"argument {key!r} items must not start "
                            "with a dash or contain control characters")
    return None


def send(obj):
    # allow_nan=False: NaN/Infinity can never reach the wire as
    # invalid JSON. Write bytes so a surrogate can never crash the
    # text encoder either (ids are validated before this point).
    data = json.dumps(obj, ensure_ascii=False, allow_nan=False)
    sys.stdout.buffer.write(data.encode("utf-8", "replace") + b"\n")
    sys.stdout.buffer.flush()


def reply(mid, result):
    send({"jsonrpc": "2.0", "id": mid, "result": result})


def error(mid, code, message):
    send({"jsonrpc": "2.0", "id": mid,
          "error": {"code": code, "message": clean(message, 1000)}})


def _valid_id(mid):
    if isinstance(mid, bool):
        return False
    if isinstance(mid, int):
        return abs(mid) <= 2 ** 63 - 1
    if isinstance(mid, str):
        return 0 < len(mid) <= ECHO_CAP and not any(
            0xd800 <= ord(c) <= 0xdfff for c in mid)
    return False


def _has_surrogate(obj, depth=0):
    if depth > MAX_DEPTH:
        return True
    if isinstance(obj, str):
        return any(0xd800 <= ord(c) <= 0xdfff for c in obj)
    if isinstance(obj, dict):
        return any(_has_surrogate(k, depth + 1)
                   or _has_surrogate(v, depth + 1)
                   for k, v in obj.items())
    if isinstance(obj, list):
        return any(_has_surrogate(v, depth + 1) for v in obj)
    return False


def _too_deep(text):
    """Bracket depth outside strings; rejects pathological nesting
    before the JSON parser recurses on it."""
    depth = 0
    in_str = False
    esc = False
    for c in text:
        if in_str:
            if esc:
                esc = False
            elif c == "\\":
                esc = True
            elif c == '"':
                in_str = False
        elif c == '"':
            in_str = True
        elif c in "[{":
            depth += 1
            if depth > MAX_DEPTH:
                return True
        elif c in "]}":
            depth -= 1
    return False


class _DuplicateKey(ValueError):
    pass


def _no_duplicates(pairs):
    obj = {}
    for k, v in pairs:
        if k in obj:
            raise _DuplicateKey(k)
        obj[k] = v
    return obj


def _reject_constant(name):
    # NaN / Infinity / -Infinity are not JSON.
    raise ValueError(f"invalid constant {name}")


def _read_messages():
    """Yield (text, problem) per line from raw stdin. Strict UTF-8,
    a hard per-message size cap (the rest of an oversized line is
    consumed and discarded), never a traceback."""
    buf = sys.stdin.buffer
    while True:
        line = buf.readline(MAX_MSG + 2)
        if not line:
            return
        # The cap is on the message bytes, newline excluded (a
        # trailing \r\n counts as the newline, not the message).
        # MAX_MSG + 1 message bytes must be refused with or
        # without the newline, and the rest of an oversized line
        # is consumed so the next message still parses.
        content = line[:-1] if line.endswith(b"\n") else line
        if line.endswith(b"\n") and content.endswith(b"\r"):
            content = content[:-1]
        if len(content) > MAX_MSG:
            while not line.endswith(b"\n"):
                line = buf.readline(MAX_MSG + 2)
                if not line:
                    break
            yield None, f"message exceeds {MAX_MSG} bytes"
            continue
        if not line.strip():
            continue
        try:
            yield line.decode("utf-8"), None
        except UnicodeDecodeError:
            yield None, "message is not valid UTF-8"


def main():
    initialized = False
    for text, problem in _read_messages():
        if problem is not None:
            log(problem)
            error(None, -32700, f"parse error: {problem}")
            continue
        if _too_deep(text):
            error(None, -32600, "invalid request: nesting too deep")
            continue
        try:
            msg = json.loads(text, object_pairs_hook=_no_duplicates,
                             parse_constant=_reject_constant)
        except _DuplicateKey:
            error(None, -32600, "invalid request: duplicate object key")
            continue
        except (ValueError, RecursionError):
            error(None, -32700, "parse error: not valid JSON")
            continue
        if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0":
            error(None, -32600,
                  "invalid request: expected JSON-RPC 2.0 object")
            continue
        method = msg.get("method")
        log(method if isinstance(method, str) else "<invalid method>")
        if "id" not in msg:  # notification, never answered
            continue
        mid = msg["id"]
        if not _valid_id(mid):
            error(None, -32600, "invalid request: id must be a "
                                "non-empty string or an integer")
            continue
        if _has_surrogate(msg):
            error(mid, -32600, "invalid request: lone surrogate in "
                               "message")
            continue
        if not isinstance(method, str) or not method:
            error(mid, -32600, "invalid request: method must be a "
                               "non-empty string")
            continue
        params = msg.get("params")
        if params is None:
            params = {}
        if not isinstance(params, dict):
            error(mid, -32602, "invalid params: expected an object")
            continue
        if method == "initialize":
            if initialized:
                error(mid, -32600, "invalid request: already "
                                   "initialized, initialize once")
                continue
            wanted = params.get("protocolVersion")
            if not isinstance(wanted, str) or not wanted:
                error(mid, -32602, "invalid params: protocolVersion "
                                   "must be a string")
                continue
            for key in ("capabilities", "clientInfo"):
                if key in params and not isinstance(params[key], dict):
                    error(mid, -32602, f"invalid params: {key} must "
                                       "be an object")
                    break
            else:
                initialized = True
                if isinstance(params.get("clientInfo"), dict):
                    _CLIENT_INFO.clear()
                    _CLIENT_INFO.update(params["clientInfo"])
                if isinstance(params.get("capabilities"), dict):
                    _CLIENT_CAPABILITIES.clear()
                    _CLIENT_CAPABILITIES.update(params["capabilities"])
                reply(mid, {
                    "protocolVersion": wanted if wanted in SUPPORTED
                    else PROTOCOL,
                    "capabilities": {"tools": {"listChanged": False}, "resources": {}},
                    "serverInfo": {"name": "lean-design-system",
                                   "version": VERSION},
                    "instructions": "Design-system guidance with token "
                                    "caps. Query count adapts to task "
                                    "difficulty: avoid repeating the same "
                                    "query, but there is no fixed total "
                                    "cap; no process reporting. "
                                    "Typical path: "
                                    "generate_system as needed, targeted "
                                    "search_design for open concerns, then "
                                    "verify_page. Use review_ui with a plan "
                                    "for screenshots, interactions and shared "
                                    "components. Use get_browser_settings / "
                                    "set_browser_mode for browser checks and "
                                    "check_plugin_update / apply_plugin_update "
                                    "for safe incremental updates.",
                })
            continue
        if method == "ping":
            reply(mid, {})
            continue
        if not initialized:
            error(mid, -32600, "invalid request: not initialized, "
                               "send initialize first")
            continue
        if method == "resources/list":
            reply(mid, {"resources": [SETTINGS_UI]})
        elif method == "resources/templates/list":
            reply(mid, {"resourceTemplates": []})
        elif method == "resources/read":
            if params.get("uri") != SETTINGS_UI["uri"]:
                error(mid, -32002, "unknown resource")
                continue
            try:
                html = Path(__file__).with_name("settings.html").read_text("utf8").replace(
                    "@@PLUGIN_VERSION@@", VERSION)
                reply(mid, {"contents": [{"uri": SETTINGS_UI["uri"],
                        "mimeType": SETTINGS_UI["mimeType"], "text": html,
                        "_meta": {"ui": {"prefersBorder": False}}}]})
            except OSError:
                error(mid, -32603, "settings resource unavailable")
        elif method == "tools/list":
            reply(mid, {"tools": TOOLS})
        elif method == "tools/call":
            name = params.get("name")
            if not isinstance(name, str) or not name:
                error(mid, -32602, "invalid params: tool name must be "
                                   "a non-empty string")
                continue
            tool = TOOL_MAP.get(name)
            if tool is None:
                error(mid, -32602, f"unknown tool {clean(name)!r}, "
                                   f"available: {sorted(TOOL_MAP)}")
                continue
            args = params.get("arguments", {})
            if not isinstance(args, dict):
                error(mid, -32602, "invalid params: arguments must "
                                   "be an object")
                continue
            problem = validate_args(tool, args)
            if problem:
                error(mid, -32602, problem)
                continue
            try:
                if name in ("get_browser_settings", "set_browser_mode"):
                    reply(mid, browser_settings(args))
                    continue
                if name in ("check_plugin_update", "apply_plugin_update"):
                    reply(mid, handle_plugin_update(name, args))
                    continue
                text_out, code = call_tool(name, args)
                is_error = code not in (0, 1) or (
                    name not in ("verify_page", "review_ui") and code != 0)
                # verify exit 1 means issues found, a normal result
                result = {"content": [{"type": "text",
                                       "text": text_out}],
                          "isError": bool(is_error)}
                if name in ("verify_page", "review_ui"):
                    status = {0: "pass", 1: "findings"}.get(code, "incomplete")
                    state = {"schemaVersion": 1, "status": status, "exitCode": code,
                             "source": runtime_source()}
                    if name == "review_ui" and code in (0, 1):
                        lines = text_out.splitlines()
                        if len(lines) >= 2 and lines[1].startswith("Report: "):
                            state["reportPath"] = lines[1][8:]
                    result["structuredContent"] = state
                reply(mid, result)
            except ToolError as e:
                reply(mid, {"content": [{"type": "text",
                                          "text": "error: "
                                          + clean(e, 1000)}],
                            "isError": True})
            except Exception as e:  # never crash the transport
                reply(mid, {"content": [{"type": "text",
                                          "text": "error: "
                                          + clean(f"{type(e).__name__}: "
                                                  f"{e}", 1000)}],
                            "isError": True})
        else:
            error(mid, -32601, f"method not found: {clean(method)}")


if __name__ == "__main__":
    main()
