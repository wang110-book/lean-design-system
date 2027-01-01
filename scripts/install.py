#!/usr/bin/env python3
"""Install lean-design-system skill + register its MCP server per platform.

Usage:
  python3 scripts/install.py --platform codex|zcode|antigravity|claude|all
                             [--dry-run] [--force] [--home DIR] [--uninstall]
                             [--python "py -3"]

This is the skill+MCP route. The native plugin route
(tools/package_skill.py --plugin/--marketplace) bundles the same skill
with host plugin manifests instead; pick one route per host and do not
register both copies of the MCP service.

Copies the skill folder (excluding acceptance/, tests/ and __pycache__)
into each platform's skills directory and registers
scripts/mcp_server.py in the platform's MCP config. Config edits are
backed up with a timestamp, idempotent, and refused when the existing
config cannot be parsed. Existing skill folders are not overwritten
unless --force (then backed up).

The optional browser review (scripts/review.py) needs Playwright and
Pillow; see scripts/review-requirements.txt and
references/review-guide.md. The installer does not install them.
"""
import argparse
import importlib.util
import json
import os
import shlex
import shutil
import sys
import time
from pathlib import Path, PureWindowsPath

SKILL_NAME = "lean-design-system"
SRC = Path(__file__).resolve().parent.parent
EXCLUDE_DIRS = {
    "acceptance", "tests", "__pycache__", ".git", ".github",
    "tools", "dist", ".venv", ".pytest_cache",
}
EXCLUDE_FILES = {
    ".gitignore", ".gitattributes", "update-manifest.json",
    "CHANGELOG.md", "README.zh-CN.md", "DESIGN-GUIDE.md",
    "showcase.png", "showcase.en.png",
}


_spec = importlib.util.spec_from_file_location("_shared", SRC / "scripts/_shared.py")
_shared = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_shared)


def platforms(home: Path):
    return {
        "claude": {
            "skill_dir": home / ".claude" / "skills" / SKILL_NAME,
            "mcp_config": home / ".claude" / "settings.json",
            "mcp_kind": "json_mcpServers",
            "verify": "Restart Claude Code, type /lean-design-system; MCP tools appear in /mcp.",
        },
        "codex": {
            "skill_dir": home / ".codex" / "skills" / SKILL_NAME,
            "mcp_config": home / ".codex" / "config.toml",
            "mcp_kind": "toml_mcp_servers",
            "verify": "Restart Codex; Settings -> MCP shows lean-design-system, or run: codex mcp list",
        },
        "zcode": {
            "skill_dir": home / ".zcode" / "skills" / SKILL_NAME,
            "mcp_config": home / ".zcode" / "cli" / "config.json",
            "mcp_kind": "json_mcp_servers_nested",
            "verify": "ZCode Settings -> Skills refresh and enable; Settings -> MCP Servers shows lean-design-system. Invoke with $lean-design-system.",
        },
        "antigravity": {
            "skill_dir": home / ".gemini" / "config" / "skills" / SKILL_NAME,
            "mcp_config": home / ".gemini" / "config" / "mcp_config.json",
            "mcp_kind": "json_mcpServers",
            "verify": "Restart Antigravity or open a new conversation; skill shows under Customizations, invoke /lean-design-system; MCP tools in the MCP list. CLI: /skills reload",
        },
    }


def stamp():
    return time.strftime("%Y%m%d-%H%M%S")


def backup(path: Path, dry):
    if not path.exists():
        return None
    dest = path.with_name(path.name + ".bak-" + stamp())
    counter = 1
    while dest.exists():
        dest = path.with_name(f"{path.name}.bak-{stamp()}-{counter}")
        counter += 1
    print(f"  backup: {path} -> {dest}")
    if not dry:
        if path.is_dir():
            shutil.copytree(path, dest)
        else:
            shutil.copy2(path, dest)
    return dest


def copy_skill(dest: Path, dry, force):
    if dest.exists() and dest.resolve() == SRC.resolve():
        print(f"  skill: already in place at {dest}, skip copy")
        return True
    if dest.exists():
        if (dest / "SKILL.md").exists() and not force:
            print(f"  skill: {dest} already exists, skip (use --force to replace)")
            return True
        if force:
            backup(dest, dry)
            if not dry:
                shutil.rmtree(dest)
        else:
            print(f"  ERROR: {dest} exists but has no SKILL.md; "
                  "refusing to overwrite (use --force)", file=sys.stderr)
            return False
    print(f"  skill: copy {SRC} -> {dest}")
    if not dry:
        def ignore(_dir, names):
            return [n for n in names
                    if n in EXCLUDE_DIRS or n in EXCLUDE_FILES or n.endswith(".pyc")
                    or n.startswith(".corpus-backup-")]
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(SRC, dest, ignore=ignore)
    return True


def mcp_entry(skill_dir: Path, python: str):
    python = python.strip()
    # The shell has already removed outer quotes from a single argv value.
    # Do not feed a Windows executable path to POSIX escape processing.
    if ((PureWindowsPath(python).is_absolute() and python.lower().endswith(".exe"))
            or (Path(python).is_absolute() and Path(python).is_file())):
        parts = [python]
    elif os.name == "nt":
        parts = [arg[1:-1] if arg[:1] in ('"', "'") and arg[-1:] == arg[:1]
                 else arg for arg in shlex.split(python, posix=False)]
    else:
        parts = shlex.split(python)
    if not parts or not parts[0].strip():
        raise ValueError("--python must not be empty")
    server = skill_dir / "scripts" / "mcp_server.py"
    return {"command": parts[0],
            "args": parts[1:] + ["-I", "-X", "utf8", str(server)]}


def register_json(config: Path, kind: str, entry, dry):
    data = {}
    if config.exists():
        try:
            data = json.loads(config.read_text(encoding="utf-8"))
        except (ValueError, UnicodeDecodeError) as e:
            print(f"  ERROR: {config} is not valid JSON ({e}); refusing to edit", file=sys.stderr)
            return False
        if not isinstance(data, dict):
            print(f"  ERROR: {config} top level is not an object; refusing", file=sys.stderr)
            return False
    if kind == "json_mcp_servers_nested":
        mcp = data.setdefault("mcp", {})
        if not isinstance(mcp, dict):
            print(f"  ERROR: {config} mcp key is not an object; refusing", file=sys.stderr)
            return False
        servers = mcp.setdefault("servers", {})
    else:
        servers = data.setdefault("mcpServers", {})
    if not isinstance(servers, dict):
        print(f"  ERROR: {config} servers key is not an object; refusing", file=sys.stderr)
        return False
    if servers.get(SKILL_NAME) == entry:
        print(f"  mcp: already registered in {config}, skip")
        return True
    backup(config, dry)
    servers[SKILL_NAME] = entry
    print(f"  mcp: register in {config}")
    if not dry:
        config.parent.mkdir(parents=True, exist_ok=True)
        _shared.atomic_write_text(config, json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    return True


def toml_block(entry):
    args = ", ".join(json.dumps(a) for a in entry["args"])
    return (f"\n[mcp_servers.{SKILL_NAME}]\n"
            f"command = {json.dumps(entry['command'])}\n"
            f"args = [{args}]\n")


def parse_toml(text):
    try:
        import tomllib
    except ImportError:
        try:
            import tomli as tomllib
        except ImportError:
            raise ValueError("Codex config requires Python 3.11+ or tomli on Python 3.10")
    return tomllib.loads(text)


def without_server(text):
    # Parse header lines as TOML so quoted keys, whitespace and comments
    # work. Only accept this edit after comparing the entire parsed result.
    out = []
    skip = False
    for line in text.splitlines(keepends=True):
        if line.lstrip().startswith("["):
            try:
                table = parse_toml(line)
            except ValueError:
                table = {}
            if table:
                skip = SKILL_NAME in table.get("mcp_servers", {})
        if not skip:
            out.append(line)
    return "".join(out)


def register_toml(config: Path, entry, dry, *, preflight=False):
    """entry=None removes the service. Never reserialize unrelated tables."""
    try:
        before = config.read_bytes() if config.exists() else None
        text = (before or b"").decode("utf-8")
        expected = parse_toml(text)
        servers = expected.setdefault("mcp_servers", {})
        if not isinstance(servers, dict):
            raise ValueError("mcp_servers must be a table")
        if entry is None:
            if SKILL_NAME not in servers:
                return True
            del servers[SKILL_NAME]
            candidate = without_server(text)
            if not servers and "mcp_servers" not in parse_toml(candidate):
                del expected["mcp_servers"]
        elif SKILL_NAME in servers:
            current = servers[SKILL_NAME]
            if not isinstance(current, dict) or any(
                    current.get(key) != value for key, value in entry.items()):
                raise ValueError("existing service has a different command or arguments")
            if not preflight:
                print(f"  mcp: already registered in {config}, skip")
            return True
        else:
            servers[SKILL_NAME] = entry
            candidate = text + toml_block(entry)
        if parse_toml(candidate) != expected:
            raise ValueError("cannot safely preserve other TOML settings")
        if preflight:
            return True
        backup(config, dry)
        if not dry:
            config.parent.mkdir(parents=True, exist_ok=True)
            if (config.read_bytes() if config.exists() else None) != before:
                raise ValueError("configuration changed during update")
            _shared.atomic_write_text(config, candidate)
        print(f"  mcp: {'remove' if entry is None else 'register'} in {config}")
        return True
    except (OSError, ValueError) as exc:
        print(f"  ERROR: {config}: {exc}; refusing to edit", file=sys.stderr)
        return False


def uninstall_one(name, spec, dry):
    dest = spec["skill_dir"]
    config = spec["mcp_config"]
    if config.exists():
        if spec["mcp_kind"] == "toml_mcp_servers":
            if not register_toml(config, None, dry):
                return False
        else:
            try:
                data = json.loads(config.read_text(encoding="utf-8"))
            except (ValueError, UnicodeDecodeError) as e:
                print(f"  ERROR: {config} invalid JSON ({e}); refusing", file=sys.stderr)
                return False
            backup(config, dry)
            servers = (data.get("mcp", {}).get("servers", {})
                       if spec["mcp_kind"] == "json_mcp_servers_nested"
                       and isinstance(data.get("mcp"), dict)
                       else data.get("mcpServers", {}))
            if isinstance(servers, dict) and SKILL_NAME in servers:
                del servers[SKILL_NAME]
                print(f"  mcp: remove entry from {config}")
                if not dry:
                    _shared.atomic_write_text(config, json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    if dest.exists() and dest.resolve() != SRC.resolve():
        backup(dest, dry)
        print(f"  skill: remove {dest}")
        if not dry:
            shutil.rmtree(dest)
    return True


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--platform", required=True,
                    choices=["claude", "codex", "zcode", "antigravity", "all"])
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--force", action="store_true", help="replace existing skill folder (backed up)")
    ap.add_argument("--home", default=None, help="home directory override (testing)")
    ap.add_argument("--uninstall", action="store_true")
    ap.add_argument("--python", default="python3",
                    help='python command for the MCP entry; Windows: "py -3" '
                         "or an absolute python.exe path")
    args = ap.parse_args()

    home = Path(args.home).expanduser() if args.home else Path.home()
    specs = platforms(home)
    names = list(specs) if args.platform == "all" else [args.platform]
    ok = True
    for name in names:
        spec = specs[name]
        print(f"[{name}] {'uninstall' if args.uninstall else 'install'}{' (dry-run)' if args.dry_run else ''}")
        if args.uninstall:
            ok = uninstall_one(name, spec, args.dry_run) and ok
            continue
        try:
            entry = mcp_entry(spec["skill_dir"], args.python)
        except ValueError as exc:
            ap.error(str(exc))
        if spec["mcp_kind"] == "toml_mcp_servers" and not register_toml(
                spec["mcp_config"], entry, True, preflight=not args.dry_run):
            ok = False
            continue
        if not copy_skill(spec["skill_dir"], args.dry_run, args.force):
            ok = False
            continue
        if spec["mcp_kind"] == "toml_mcp_servers":
            if not args.dry_run:
                ok = register_toml(spec["mcp_config"], entry, False) and ok
        else:
            ok = register_json(spec["mcp_config"], spec["mcp_kind"], entry, args.dry_run) and ok
        print(f"  verify: {spec['verify']}")
        print(f"  self-check: {args.python} -I -X utf8 {spec['skill_dir']}/scripts/design.py validate")
    if not args.uninstall:
        print("note: optional browser review needs Playwright + Pillow "
              "(scripts/review-requirements.txt, references/review-guide.md); "
              "settings panel is served by the MCP server where the host "
              "supports MCP Apps.")
    print("OK" if ok else "FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
