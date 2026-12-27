"""Build a reproducible runtime-only Agent Skill ZIP from a clean Git index."""
import argparse
from pathlib import Path
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parents[1]
NAME = "lean-design-system"
FILES = ("SKILL.md", "skill.yaml", "README.md", "UPSTREAM.md", "scripts", "references", "upstream")


def build(dest):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT)
    git("diff", "--exit-code", "--", *FILES)
    names = git("ls-files", "-z", "--", *FILES).decode("utf8").strip("\0").split("\0")
    required = {*FILES[:4], "scripts/design.py", "scripts/mcp_server.py", "scripts/settings.html",
                "scripts/browser_settings.py", "upstream/axe-core/LICENSE", "upstream/ui-ux-pro-max/LICENSE"}
    if not required.issubset(names):
        raise ValueError("Missing runtime files")
    with zipfile.ZipFile(dest, "x") as archive:
        for name in sorted(names):
            path = ROOT / name
            if path.is_symlink() or not path.resolve().is_relative_to(ROOT) or path.suffix in {".pyw", ".lnk", ".pyc"}:
                raise ValueError(name)
            entry = zipfile.ZipInfo(NAME + "/" + name)
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, path.read_bytes(), compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    print(f"{len(names)} files in {dest}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    build(parser.parse_args().output)
