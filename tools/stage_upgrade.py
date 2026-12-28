"""Stage an unpacked, trusted native bundle beside older versions.

The host selects the new version separately. Never prune a live cache:
an already running MCP server can still launch workers from its old path.
"""
import argparse
import json
from pathlib import Path
import re
import shutil
import tempfile


def files(root):
    for p in root.rglob("*"):
        if p.is_symlink() or getattr(p, "is_junction", lambda: False)():
            raise ValueError(f"unexpected link: {p}")
        if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc":
            yield p.relative_to(root)


def stage(bundle, cache):
    bundle = Path(bundle).resolve(strict=True)
    cache = Path(cache).resolve()
    if bundle == cache or bundle in cache.parents:
        raise ValueError("cache must be outside the bundle")
    paths = sorted(files(bundle))
    meta = json.loads((bundle / "plugin.json").read_bytes())
    version = meta["version"]
    if meta["name"] != "lean-design-system" or not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise ValueError("invalid plugin name or version")
    for host in ("antigravity", "codex", "zcode"):
        entry = json.loads((bundle / f".{host}-plugin/plugin.json").read_bytes())
        if entry.get("name") != meta["name"] or entry.get("version") != version:
            raise ValueError(f"{host} manifest mismatch")
    scripts = bundle / "skills" / meta["name"] / "scripts"
    if not all((scripts / f).is_file() for f in ("mcp_server.py", "design.py", "browser_settings.py")):
        raise ValueError("missing plugin workers")
    target = cache / version
    cache.mkdir(parents=True, exist_ok=True)

    def verify(folder):
        if (folder.resolve() != folder or sorted(files(folder)) != paths or
                any((bundle / k).read_bytes() != (folder / k).read_bytes() for k in paths)):
            raise ValueError(f"incomplete or modified bundle: {folder}")

    if target.exists():
        verify(target)
        return target
    with tempfile.TemporaryDirectory(dir=cache, prefix=".staging-") as tmp:
        staged = Path(tmp) / version
        shutil.copytree(bundle, staged, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        verify(staged)
        staged.rename(target)
    return target


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("cache", type=Path, help="Plugin cache parent containing version directories")
    args = parser.parse_args()
    print(stage(args.bundle, args.cache))
