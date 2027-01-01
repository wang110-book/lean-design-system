#!/usr/bin/env python3
"""Generate or verify update-manifest.json for incremental plugin updates.

Lists every runtime file included in packaged distributions (from
tools/package_skill.py FILES plus assets/logo.svg) with its LF-normalized
SHA-256 hash and byte size.

Usage:
  python -I -B -X utf8 tools/update_manifest.py          # write manifest
  python -I -B -X utf8 tools/update_manifest.py --check  # verify (CI / release)
"""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import runpy
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "update-manifest.json"
PKG = runpy.run_path(str(ROOT / "tools" / "package_skill.py"))
UPD = runpy.run_path(str(ROOT / "scripts" / "plugin_update.py"))
FILES = tuple(PKG["FILES"])
LOGO_REL = PKG["LOGO_REL"]
VERSION = runpy.run_path(str(ROOT / "scripts" / "_shared.py"))["VERSION"]
EXCLUDED_SUFFIXES = {".pyw", ".lnk", ".pyc"}


def _collect_tracked_paths():
    targets = (*FILES, LOGO_REL)
    try:
        raw = subprocess.check_output(
            ["git", "ls-files", "-z", "--", *targets],
            cwd=ROOT,
        )
        names = [n for n in raw.decode("utf-8").strip("\0").split("\0") if n]
        if names:
            return sorted(set(names))
    except (OSError, subprocess.CalledProcessError):
        pass
    found = set()
    for item in targets:
        p = ROOT / item
        if p.is_file():
            found.add(item)
        elif p.is_dir():
            for child in p.rglob("*"):
                if child.is_file() and "__pycache__" not in child.parts:
                    found.add(child.relative_to(ROOT).as_posix())
    return sorted(found)


def collect_files():
    result = {}
    for rel in _collect_tracked_paths():
        p = ROOT / rel
        if not p.is_file() or p.is_symlink() or p.suffix in EXCLUDED_SUFFIXES:
            continue
        if "__pycache__" in p.parts:
            continue
        data = UPD["normalized_content"](p.read_bytes(), rel)
        result[rel] = {"sha256": UPD["_sha256"](data), "size": len(data)}
    return result


def extract_release_notes(version):
    changelog = ROOT / "CHANGELOG.md"
    if not changelog.is_file():
        return ""
    lines = changelog.read_text(encoding="utf-8").splitlines()
    pattern = re.compile(rf"^##\s+v?{re.escape(version)}(?:\s|$)")
    start = next((i for i, ln in enumerate(lines) if pattern.match(ln)), -1)
    if start < 0:
        return ""
    out = []
    for ln in lines[start + 1:]:
        if ln.startswith("## "):
            break
        out.append(ln)
    return "\n".join(out).strip()[:2000]


def build_manifest(generated_at=None):
    files = collect_files()
    if generated_at is None:
        generated_at = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    return {
        "schemaVersion": 1,
        "root": "",
        "version": VERSION,
        "tag": f"v{VERSION}",
        "generatedAt": generated_at,
        "notes": extract_release_notes(VERSION),
        "files": dict(sorted(files.items())),
    }


def check_manifest():
    if not OUT.is_file():
        print("ERROR: update-manifest.json not found. Run: python -I -B -X utf8 tools/update_manifest.py")
        return 1
    try:
        existing = json.loads(OUT.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"ERROR: cannot parse update-manifest.json: {exc}")
        return 1
    current = build_manifest(generated_at=existing.get("generatedAt"))
    ok = True
    if existing.get("schemaVersion") != 1:
        print("ERROR: schemaVersion != 1")
        ok = False
    if existing.get("version") != current["version"]:
        print(f"ERROR: manifest version {existing.get('version')!r} != {current['version']!r}")
        ok = False
    if existing.get("tag") != current["tag"]:
        print(f"ERROR: manifest tag {existing.get('tag')!r} != {current['tag']!r}")
        ok = False
    if existing.get("root", "") != current["root"]:
        print(f"ERROR: manifest root {existing.get('root')!r} != {current['root']!r}")
        ok = False
    if (existing.get("notes") or "") != (current["notes"] or ""):
        print("ERROR: manifest notes do not match CHANGELOG.md")
        ok = False
    old_files = existing.get("files") or {}
    new_files = current["files"]
    added = sorted(k for k in new_files if k not in old_files)
    removed = sorted(k for k in old_files if k not in new_files)
    changed = sorted(
        k for k in new_files
        if k in old_files and (
            old_files[k].get("sha256") != new_files[k]["sha256"]
            or old_files[k].get("size") != new_files[k]["size"]
        )
    )
    if added or removed or changed:
        ok = False
        print(f"ERROR: update-manifest.json is stale (added={len(added)}, changed={len(changed)}, removed={len(removed)})")
        for line in (
            [f"  + {k}" for k in added[:5]]
            + [f"  ~ {k}" for k in changed[:5]]
            + [f"  - {k}" for k in removed[:5]]
        ):
            print(line)
        print("  Run: python -I -B -X utf8 tools/update_manifest.py")
    if ok:
        print(f"OK: update-manifest.json matches current files ({len(new_files)} files, v{current['version']})")
        return 0
    return 1


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true", help="verify existing update-manifest.json")
    args = ap.parse_args()
    if args.check:
        return check_manifest()
    manifest = build_manifest()
    OUT.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"OK: generated update-manifest.json ({len(manifest['files'])} files, v{manifest['version']})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
