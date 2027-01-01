"""Build a runtime-only Agent Skill or a multi-host plugin with the same skill."""
import argparse
import json
import runpy
from pathlib import Path
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parents[1]
NAME = "lean-design-system"
VERSION = runpy.run_path(str(ROOT / "scripts/_shared.py"))["VERSION"]
MARKET = "lean-tools"
FILES = ("SKILL.md", "skill.yaml", "README.md", "UPSTREAM.md", "INSTALL.md", "LICENSE", "ACCEPTANCE.md", "scripts", "references", "upstream")


REPO_URL = "https://github.com/wang110-book/lean-design-system"
LOGO_REL = "assets/logo.svg"
STARTER_PROMPTS = [
    "为当前项目生成一套完整的设计系统规范并输出 MASTER.md",
    "对当前页面运行浏览器视觉自查、合规校验与交互审查",
    "打开插件设置面板，查看运行模式或检查插件更新",
]


def plugin_files(python):
    desc = "Task-first UI design system, palette/typography/craft tokens, headless browser compliance checks and multi-page interaction reviews."
    author = {"name": "Lean Design System contributors"}
    worker = f"skills/{NAME}/scripts/mcp_server.py"

    def server(host, prefix, key="lean-ui", **options):
        args = ["-I", "-B", "-X", "utf8", prefix + "/" + worker, "--plugin-host", host]
        return {"mcpServers": {key: dict(command=python, args=args, **options)}}

    # Antigravity official schema: only documented top-level keys.
    ag_manifest = {
        "name": NAME,
        "displayName": "Lean Design System",
        "version": VERSION,
        "description": desc,
        "author": author,
        "repository": REPO_URL,
        "homepage": REPO_URL,
        "logo": LOGO_REL,
        "suggestedPrompts": STARTER_PROMPTS,
    }
    codex_manifest = {
        "name": NAME,
        "version": VERSION,
        "description": desc,
        "author": author,
        "repository": REPO_URL,
        "license": "MIT",
        "keywords": ["design-system", "ui", "ux", "accessibility", "playwright", "mcp", "skills"],
        "skills": "./skills/",
        "mcpServers": "./.codex-plugin/mcp.json",
        "interface": {
            "displayName": "Lean Design System",
            "composerIcon": "./" + LOGO_REL,
            "shortDescription": "任务优先设计规范、浏览器视觉合规校验与多页交互审查",
            "longDescription": "集成 ui-ux-pro-max 设计语料、Master+Overrides 规范持久化、无头 Chromium 视觉/无障碍/遮挡合规检查、Playwright 多页一致性审查、浏览器模式设置与安全增量更新。",
            "developerName": "Lean Design System contributors",
            "category": "Developer Tools",
            "capabilities": ["Interactive", "Write"],
            "defaultPrompt": STARTER_PROMPTS,
        },
    }
    zcode_manifest = {
        "name": NAME,
        "version": VERSION,
        "description": desc,
        "description_i18n": {
            "en": desc,
            "zh-CN": "任务优先的 UI 设计系统插件：色板/排版/质感规范、无头浏览器合规校验与多页交互审查。",
        },
        "author": author,
        "repository": REPO_URL,
        "license": "MIT",
        "skills": "./skills",
        "mcpServers": "./.zcode-plugin/mcp.json",
        "ui": {
            "surfaces": [
                {
                    "id": "settings",
                    "title": {
                        "zh-CN": "设计系统",
                        "en-US": "Design System",
                    },
                    "icon": "palette",
                    "server": "lean-ui",
                    "resourceUri": "ui://lean-design-system/settings.html",
                    "availability": "session",
                }
            ]
        },
    }

    return {
        "plugin.json": ag_manifest,
        ".antigravity-plugin/plugin.json": ag_manifest,
        "mcp_config.json": server("antigravity", "${PLUGIN_ROOT}", key="ui", timeoutSeconds=300),
        ".codex-plugin/plugin.json": codex_manifest,
        ".codex-plugin/mcp.json": server("codex", ".", cwd="."),
        ".zcode-plugin/plugin.json": zcode_manifest,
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
                "scripts/recommend.py", "scripts/retrieval.py",
                "scripts/color_science.py", "scripts/aesthetics.py",
                "scripts/semantic.py", "scripts/feedback.py",
                "scripts/browser_settings.py", "scripts/plugin_update.py", "scripts/_shared.py", "scripts/install.py",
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
            git("diff", "--exit-code", "--", LOGO_REL)
            if LOGO_REL not in git("ls-files", "-z", "--", LOGO_REL).decode("utf8").strip("\0").split("\0"):
                raise ValueError(f"Missing tracked plugin icon: {LOGO_REL}")
            logo_path = ROOT / LOGO_REL
            if logo_path.is_symlink() or not logo_path.resolve().is_relative_to(ROOT):
                raise ValueError(LOGO_REL)
            for path, obj in plugin_files(python).items():
                put(root + path, (json.dumps(obj, ensure_ascii=False, indent=2)+"\n").encode("utf-8"))
            logo_bytes = logo_path.read_bytes()
            put(root + LOGO_REL, logo_bytes)
            put(root + "README.md", (ROOT / "README.md").read_bytes())
        prefix = root + ("skills/" if plugin else "") + NAME + "/"
        upd = runpy.run_path(str(ROOT / "scripts" / "plugin_update.py"))
        installed_files = {}
        for name in sorted(names):
            path = ROOT / name
            if path.is_symlink() or not path.resolve().is_relative_to(ROOT) or path.suffix in {".pyw", ".lnk", ".pyc"}:
                raise ValueError(name)
            raw = path.read_bytes()
            put(prefix + name, raw)
            if plugin:
                norm = upd["normalized_content"](raw, name)
                installed_files[f"skills/{NAME}/{name}"] = {
                    "source": name,
                    "sha256": upd["_sha256"](norm),
                    "size": len(norm),
                }
        if plugin:
            norm_logo = upd["normalized_content"](logo_bytes, LOGO_REL)
            installed_files[LOGO_REL] = {
                "source": LOGO_REL,
                "sha256": upd["_sha256"](norm_logo),
                "size": len(norm_logo),
            }
            norm_readme = upd["normalized_content"]((ROOT / "README.md").read_bytes(), "README.md")
            installed_files["README.md"] = {
                "source": "README.md",
                "sha256": upd["_sha256"](norm_readme),
                "size": len(norm_readme),
            }
            installed_manifest = {
                "schemaVersion": 1,
                "version": VERSION,
                "tag": f"v{VERSION}",
                "layout": "plugin",
                "files": dict(sorted(installed_files.items())),
            }
            put(
                root + upd["INSTALLED_MANIFEST"],
                (json.dumps(installed_manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8"),
            )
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
