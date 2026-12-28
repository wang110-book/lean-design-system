"""Build a runtime-only Agent Skill or a multi-host plugin with the same skill."""
import argparse
import json
from pathlib import Path
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parents[1]
NAME = "lean-design-system"
VERSION = "1.1.1"
MARKET = "lean-tools"
FILES = ("SKILL.md", "skill.yaml", "README.md", "UPSTREAM.md", "INSTALL.md", "LICENSE", "ACCEPTANCE.md", "scripts", "references", "upstream")


def plugin_files(python):
    base = dict(name=NAME, version=VERSION, description=(
        "Design recommendations, shared UI specifications, browser checks and interaction reviews."),
        author={"name": "Lean Design System contributors"})
    worker = f"skills/{NAME}/scripts/mcp_server.py"

    def server(host, prefix, key="lean-ui", **options):
        args = ["-I", "-B", "-X", "utf8", prefix + "/" + worker, "--plugin-host", host]
        return {"mcpServers": {key: dict(command=python, args=args, **options)}}

    return {
        ".codex-plugin/plugin.json": dict(base, skills="./skills/", mcpServers="./.codex-plugin/mcp.json"),
        ".codex-plugin/mcp.json": server("codex", ".", cwd="."),
        ".antigravity-plugin/plugin.json": dict(base, displayName="Lean Design System"),
        "mcp_config.json": server("antigravity", "${PLUGIN_ROOT}", key="ui", timeoutSeconds=300),
        ".zcode-plugin/plugin.json": dict(base, skills="./skills", mcpServers="./.zcode-plugin/mcp.json"),
        ".zcode-plugin/mcp.json": server("zcode", "${ZCODE_PLUGIN_ROOT}", timeoutMs=300000),
    }


def marketplace_files():
    # Codex and ZCode read different local catalog formats.
    path = "./" + NAME
    return {
        ".agents/plugins/marketplace.json": dict(name=MARKET, plugins=[
            dict(name=NAME, source=dict(source="local", path=path),
                 policy=dict(installation="AVAILABLE", authentication="ON_INSTALL"),
                 category="Developer Tools")]),
        "marketplace.json": dict(name=MARKET, owner=dict(name="Lean Design System contributors"),
                                 plugins=[dict(name=NAME, source=path, version=VERSION,
                                               description="Design and browser checks.")]),
    }


def build(dest, *, plugin=False, marketplace=False, python="python"):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT)
    git("diff", "--exit-code", "--", *FILES)
    names = git("ls-files", "-z", "--", *FILES).decode("utf8").strip("\0").split("\0")
    required = {*FILES[:4], "scripts/design.py", "scripts/mcp_server.py", "scripts/settings.html",
                "scripts/browser_settings.py", "scripts/_shared.py", "scripts/install.py",
               "scripts/update_corpus.py", "scripts/registries_fetch.py", "upstream/axe-core/LICENSE", "upstream/ui-ux-pro-max/LICENSE"}
    if not required.issubset(names):
        raise ValueError("Missing runtime files")
    def put(path, data):
        entry = zipfile.ZipInfo(path)
        entry.create_system = 3
        entry.external_attr = 0o100644 << 16
        archive.writestr(entry, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)

    with zipfile.ZipFile(dest, "x") as archive:
        if marketplace:
            plugin = True
            for path, obj in marketplace_files().items():
                put(path, (json.dumps(obj, indent=2)+"\n").encode())
        root = NAME + "/" if marketplace else ""
        if plugin:
            for path, obj in plugin_files(python).items():
                put(root + path, (json.dumps(obj, indent=2)+"\n").encode())
            put(root + "README.md", (ROOT / "README.md").read_bytes())
        prefix = root + ("skills/" if plugin else "") + NAME + "/"
        for name in sorted(names):
            path = ROOT / name
            if path.is_symlink() or not path.resolve().is_relative_to(ROOT) or path.suffix in {".pyw", ".lnk", ".pyc"}:
                raise ValueError(name)
            put(prefix + name, path.read_bytes())
    print(f"{len(archive.namelist())} files in {dest}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    formats = parser.add_mutually_exclusive_group()
    formats.add_argument("--plugin", action="store_true", help="Bundle native plugin manifests and stdio MCP")
    formats.add_argument("--marketplace", action="store_true", help="Include Codex and ZCode local indexes")
    parser.add_argument("--python", choices=("python", "python3"), default="python")
    args = parser.parse_args()
    build(args.output, plugin=args.plugin, marketplace=args.marketplace, python=args.python)
