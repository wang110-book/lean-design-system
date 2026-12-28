#!/usr/bin/env python3
"""Idle-time corpus update for the vendored ui-ux-pro-max snapshot.

Checks the upstream GitHub repository for a newer commit than the one
recorded in UPSTREAM.md. When a newer commit exists it downloads both
the recorded and the new tarball into a temporary directory, re-applies
the local performance patches (diff of pristine-recorded vs the
vendored core.py / design_system.py) onto the new snapshot, stages a
full copy of this skill with the new corpus, and runs validate plus
search/system/registries smoke checks in the staged copy. Only when
everything passes are the live files swapped (per-file atomic rename
with a backup and rollback on failure) and UPSTREAM.md updated. Any
failure leaves the current corpus untouched.

axe-core is pinned on purpose and is never touched by this script;
its hash is verified unchanged across an update. Update axe manually
per UPSTREAM.md.

Usage:
  python3 scripts/update_corpus.py --check    # report only
  python3 scripts/update_corpus.py --dry-run  # check + stage + smoke, no swap
  python3 scripts/update_corpus.py            # update if a newer commit exists
  python3 scripts/update_corpus.py --ref SHA  # pin a specific upstream commit

Exit codes: 0 up to date / updated / check found nothing to do,
3 (--check/--dry-run) an update is available, 4 network unavailable
(nothing changed), 1 update attempted but aborted (nothing changed).
"""
import argparse
import datetime
import difflib
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPO = "nextlevelbuilder/ui-ux-pro-max-skill"
API_LATEST = f"https://api.github.com/repos/{REPO}/commits/main"
TARBALL = "https://codeload.github.com/" + REPO + "/tar.gz/{sha}"
PATCHED_FILES = ("core.py", "design_system.py")
PATCH_MARKERS = {
    "core.py": "_SYNONYM_CANDIDATE_RE",
    "design_system.py": "page_content",
}
QUICK_REFERENCE_SRC = "src/ui-ux-pro-max/templates/base/quick-reference.md"
TIMEOUT_SECONDS = 30
MAX_TARBALL_BYTES = 64 * 1024 * 1024


def http_get(url, accept="application/json"):
    request = urllib.request.Request(url, headers={
        "User-Agent": "lean-design-system/update_corpus",
        "Accept": accept})
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as resp:
        body = resp.read(MAX_TARBALL_BYTES + 1)
    if len(body) > MAX_TARBALL_BYTES:
        raise ValueError(f"response too large: {url}")
    return body


def recorded_commit(root):
    text = (root / "UPSTREAM.md").read_text(encoding="utf-8")
    match = re.search(r"Commit:\s*([0-9a-f]{40})", text)
    if not match:
        raise ValueError("no recorded ui-ux-pro-max commit in UPSTREAM.md")
    return match.group(1)


def latest_commit():
    payload = json.loads(http_get(API_LATEST).decode("utf-8"))
    sha = payload.get("sha", "")
    if not re.fullmatch(r"[0-9a-f]{40}", sha):
        raise ValueError("unexpected GitHub API response (no commit sha)")
    return sha


def safe_extract(tar_bytes, dest):
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(tar_bytes), mode="r:gz") as tar:
        for member in tar.getmembers():
            parts = Path(member.name).parts
            if len(parts) < 2:
                continue
            rel = Path(*parts[1:])  # strip repo-<sha>/ prefix
            target = (dest / rel).resolve()
            if not str(target).startswith(str(dest.resolve()) + os.sep):
                raise ValueError(f"unsafe path in tarball: {member.name}")
            if member.isdir():
                target.mkdir(parents=True, exist_ok=True)
            elif member.isfile():
                target.parent.mkdir(parents=True, exist_ok=True)
                source = tar.extractfile(member)
                target.write_bytes(source.read())
            # symlinks and other types are skipped on purpose


def download_snapshot(sha, dest):
    safe_extract(http_get(TARBALL.format(sha=sha),
                          accept="application/octet-stream"), dest)
    vendored = dest / "src" / "ui-ux-pro-max"
    for required in ("data", "scripts"):
        if not (vendored / required).is_dir():
            raise ValueError(f"upstream layout changed: missing {required}")
    if not (dest / "LICENSE").is_file():
        raise ValueError("upstream layout changed: missing LICENSE")
    return vendored


def apply_local_patches(root, old_vendored, new_vendored, work):
    """Three-way patch carry-over: diff pristine-recorded -> vendored
    (the local patches) and apply onto pristine-new with git apply.
    Aborts (ValueError) when a patch no longer applies cleanly."""
    for name in PATCHED_FILES:
        local = (root / "upstream" / "ui-ux-pro-max" / "scripts" / name)
        old = old_vendored / "scripts" / name
        new = new_vendored / "scripts" / name
        for path in (local, old, new):
            if not path.is_file():
                raise ValueError(f"missing {path}; layout changed, aborting")
        local_text = local.read_text(encoding="utf-8")
        old_text = old.read_text(encoding="utf-8")
        new_text = new.read_text(encoding="utf-8")
        marker = PATCH_MARKERS[name]
        if local_text == old_text:
            print(f"  patch {name}: no local changes, nothing to carry")
            continue
        if marker in new_text and marker not in old_text:
            # Upstream absorbed the marker, but the local patch may
            # contain more than the marker line; keeping upstream
            # silently would drop those changes (fake-upstream
            # attack 2026-12-27). Abort unless every locally added
            # line is already present upstream.
            _added = [ln for ln in difflib.unified_diff(
                old_text.splitlines(), local_text.splitlines(),
                lineterm="") if ln.startswith("+")
                and not ln.startswith("+++")]
            _missing = [ln[1:] for ln in _added
                        if ln[1:].strip()
                        and ln[1:] not in new_text.splitlines()]
            if _missing:
                raise ValueError(
                    f"upstream absorbed {marker} in {name} but "
                    f"{len(_missing)} locally added line(s) are not "
                    "upstream (first: "
                    f"{_missing[0].strip()[:80]!r}); manual merge "
                    "needed, aborting")
            print(f"  patch {name}: upstream already has {marker}, "
                  "keeping upstream version")
            continue
        diff = "".join(difflib.unified_diff(
            old_text.splitlines(keepends=True),
            local_text.splitlines(keepends=True),
            fromfile=f"a/{name}", tofile=f"b/{name}"))
        patch_file = work / f"{name}.patch"
        patch_file.write_bytes(diff.encode("utf-8"))
        apply_dir = work / f"apply-{name}"
        apply_dir.mkdir(exist_ok=True)
        (apply_dir / name).write_bytes(new_text.encode("utf-8"))
        git = shutil.which("git")
        if not git:
            raise ValueError("git not available to re-apply local patches")
        # Keep git apply independent of enclosing repositories and autocrlf.
        env = {k: v for k, v in os.environ.items() if k not in
               ("GIT_DIR", "GIT_INDEX_FILE", "GIT_WORK_TREE")}
        env["GIT_CEILING_DIRECTORIES"] = str(work.resolve())
        proc = subprocess.run(
            [git, "-c", "core.autocrlf=false", "apply", "--whitespace=nowarn", str(patch_file)],
            cwd=apply_dir, capture_output=True, text=True, env=env,
            encoding="utf-8", errors="replace")
        if proc.returncode != 0 and shutil.which("patch"):
            # git apply will not offset a hunk anchored at line 1;
            # GNU patch with zero fuzz still requires exact context.
            proc = subprocess.run(
                ["patch", "-p1", "--fuzz=0", "-i", str(patch_file)],
                cwd=apply_dir, capture_output=True, text=True, env=env,
                encoding="utf-8", errors="replace")
        if proc.returncode != 0:
            raise ValueError(
                f"local patch for {name} does not apply to the new "
                f"upstream; manual re-apply needed.\n{proc.stderr.strip()}")
        patched = (apply_dir / name).read_text(encoding="utf-8")
        if marker not in patched:
            raise ValueError(f"patch marker {marker} missing in {name} "
                             "after re-apply; aborting")
        new.write_bytes(patched.encode("utf-8"))
        print(f"  patch {name}: re-applied cleanly")


def build_new_vendored(new_snapshot_root, new_vendored, dest):
    """Assemble upstream/ui-ux-pro-max exactly as vendored: data,
    scripts (no tests/__pycache__), root LICENSE."""
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)

    def ignore(_dir, names):
        return [n for n in names
                if n in ("__pycache__", "tests") or n.endswith(".pyc")]

    shutil.copytree(new_vendored / "data", dest / "data", ignore=ignore)
    shutil.copytree(new_vendored / "scripts", dest / "scripts", ignore=ignore)
    shutil.copy2(new_snapshot_root / "LICENSE", dest / "LICENSE")


def data_hash(vendored_dir):
    """Mirror design.py EXPECTED_DATA_HASH: sha256 over the bytes of
    every data/**/*.csv in walk order with sorted filenames."""
    digest = hashlib.sha256()
    data_dir = vendored_dir / "data"
    for dirpath, _dirs, files in os.walk(data_dir):
        _dirs.sort()  # walk order is filesystem-dependent
        for name in sorted(files):
            if name.endswith(".csv"):
                digest.update((Path(dirpath) / name).read_bytes())
    return digest.hexdigest()


def update_hash_constants(design_py, quick_reference_bytes, new_data_hash):
    """Rewrite the two pinned hashes in a staged design.py. Exactly one
    match each, otherwise abort: the wrapper changed shape."""
    text = design_py.read_text(encoding="utf-8")
    quick_hash = hashlib.sha256(quick_reference_bytes).hexdigest()
    text, count = re.subn(
        r'("references/quick-reference\.md":\s*\n?\s*")[0-9a-f]{64}(")',
        r"\g<1>" + quick_hash + r"\g<2>", text)
    if count != 1:
        raise ValueError("quick-reference hash constant not found exactly "
                         "once in design.py; update it manually")
    text, count = re.subn(
        r'(EXPECTED_DATA_HASH = ")[0-9a-f]{64}(")',
        r"\g<1>" + new_data_hash + r"\g<2>", text)
    if count != 1:
        raise ValueError("EXPECTED_DATA_HASH not found exactly once in "
                         "design.py; update it manually")
    design_py.write_text(text, encoding="utf-8")


def check_stack_drift(root, new_vendored):
    # STACKS lives in scripts/_shared.py since the dedup refactor;
    # fall back to the old design.py string form.
    wrapper = None
    for rel in ("scripts/_shared.py", "scripts/design.py"):
        path = root / rel
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        match = re.search(r'^STACKS = \[([^\]]+)\]', text, re.M | re.S)
        if match:
            wrapper = set(re.findall(r'"([^"]+)"', match.group(1)))
            break
        match = re.search(r'^STACKS = "([^"]+)"\.split\(\)', text, re.M)
        if match:
            wrapper = set(match.group(1).split())
            break
    if not wrapper:
        raise ValueError("STACKS table not found in _shared.py/design.py")
    upstream = {p.stem for p in (new_vendored / "data" / "stacks").glob("*.csv")}
    if wrapper != upstream:
        raise ValueError(
            "stack set changed upstream "
            f"(added {sorted(upstream - wrapper)}, "
            f"removed {sorted(wrapper - upstream)}); update the wrapper "
            "STACKS table manually before updating the corpus")


def stage_and_smoke(root, new_vendored_dir, quick_reference, new_sha, work):
    stage = work / "lean-design-system"  # validate checks dir name

    def ignore(_dir, names):
        return [n for n in names if n in (".git",
                                          "__pycache__")
                or n.endswith(".pyc")]

    shutil.copytree(root, stage, ignore=ignore)
    staged_vendored = stage / "upstream" / "ui-ux-pro-max"
    shutil.rmtree(staged_vendored)
    shutil.copytree(new_vendored_dir, staged_vendored)
    (stage / "references" / "quick-reference.md").write_bytes(quick_reference)
    update_hash_constants(stage / "scripts" / "design.py", quick_reference,
                          data_hash(staged_vendored))
    upstream_md = stage / "UPSTREAM.md"
    text = upstream_md.read_text(encoding="utf-8")
    today = datetime.date.today().isoformat()
    text, count = re.subn(
        r"Commit: [0-9a-f]{40} \(vendored [0-9-]+\)",
        f"Commit: {new_sha} (vendored {today})", text)
    if count != 1:
        raise ValueError("UPSTREAM.md commit line not found exactly once")
    upstream_md.write_text(text, encoding="utf-8")

    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    checks = [
        ["validate"],
        ["search", "dashboard spacing", "--domain", "ux"],
        ["system", "analytics dashboard", "-p", "Smoke"],
        ["registries"],
    ]
    if (stage / "tests" / "test_optimizations.py").is_file():
        checks.append(None)  # marker: optimisation tests below
    for check in checks:
        if check is None:
            proc = subprocess.run(
                [sys.executable, "-X", "utf8", "-m", "unittest",
                 "discover", "-s", "tests", "-p", "test_optimizations.py",
                 "-k", "synonym", "-k", "bm25", "-k", "token",
                 "-k", "catalog"],
                cwd=stage, env=env, capture_output=True, text=True,
                timeout=600)
            status = "ok" if proc.returncode == 0 else "FAILED"
            print(f"  smoke tests.test_optimizations: {status}")
            if proc.returncode != 0:
                tail = (proc.stdout + proc.stderr).strip().splitlines()[-15:]
                raise ValueError("optimisation tests failed:\n"
                                 + "\n".join(tail))
            continue
        proc = subprocess.run(
            [sys.executable, "-I", "-X", "utf8",
             str(stage / "scripts" / "design.py"), *check],
            cwd=stage, env=env, capture_output=True, text=True,
            timeout=300)
        status = "ok" if proc.returncode == 0 else "FAILED"
        print(f"  smoke design.py {' '.join(check)}: {status}")
        if proc.returncode != 0:
            tail = (proc.stdout + proc.stderr).strip().splitlines()[-15:]
            raise ValueError("staged smoke check failed:\n"
                             + "\n".join(tail))
    return stage


def axe_hash(root):
    axe = root / "upstream" / "axe-core" / "axe.min.js"
    return hashlib.sha256(axe.read_bytes()).hexdigest() if axe.is_file() else ""


def swap_in(root, stage):
    """Per-file atomic rename from the staged copy, with backup and
    rollback. axe-core is deliberately not in the swap list."""
    targets = [
        Path("upstream/ui-ux-pro-max"),
        Path("references/quick-reference.md"),
    ]
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    backup = root / f".corpus-backup-{stamp}"
    # Two swaps in the same second (retry after a failed verify)
    # must not die on the backup name.
    _n = 2
    while backup.exists():
        backup = root / f".corpus-backup-{stamp}-{_n}"
        _n += 1
    backup.mkdir()
    moved = []
    try:
        for rel in targets:
            live = root / rel
            saved = backup / rel
            saved.parent.mkdir(parents=True, exist_ok=True)
            os.replace(live, saved)
            moved.append(rel)
            live.parent.mkdir(parents=True, exist_ok=True)
            os.replace(stage / rel, live)
        # Text files: re-apply only the staged change onto the live
        # file so edits made while downloading are not clobbered.
        for rel in (Path("UPSTREAM.md"), Path("scripts/design.py")):
            live = root / rel
            saved = backup / rel
            saved.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(live, saved)
            moved.append(rel)
            if rel.name == "UPSTREAM.md":
                staged_text = (stage / rel).read_text(encoding="utf-8")
                commit_line = re.search(
                    r"Commit: [0-9a-f]{40} \(vendored [0-9-]+\)",
                    staged_text).group(0)
                text, count = re.subn(
                    r"Commit: [0-9a-f]{40} \(vendored [0-9-]+\)",
                    commit_line, live.read_text(encoding="utf-8"))
                if count != 1:
                    raise OSError("UPSTREAM.md commit line drifted")
                live.write_text(text, encoding="utf-8")
            else:
                quick = (root / "references/quick-reference.md").read_bytes()
                update_hash_constants(
                    live, quick,
                    data_hash(root / "upstream" / "ui-ux-pro-max"))
    except (OSError, ValueError):
        for rel in reversed(moved):
            live = root / rel
            if live.is_dir():
                shutil.rmtree(live)
            elif live.exists():
                live.unlink()
            if (backup / rel).exists():
                os.replace(backup / rel, live)
        raise
    print(f"  previous corpus backed up at {backup} "
          "(delete after verifying)")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true",
                        help="only report whether an update exists")
    parser.add_argument("--dry-run", action="store_true",
                        help="stage and smoke-test, but do not swap")
    parser.add_argument("--ref", default=None,
                        help="pin a specific upstream commit sha")
    parser.add_argument("--root", default=str(ROOT),
                        help="skill root (testing)")
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()

    try:
        current = recorded_commit(root)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(f"vendored ui-ux-pro-max: {current}")
    print("axe-core: pinned, excluded from automatic updates")
    try:
        target = args.ref or latest_commit()
    except (OSError, ValueError, urllib.error.URLError) as exc:
        print(f"upstream check unavailable ({exc}); keeping current corpus")
        return 0 if args.check else 4
    if not re.fullmatch(r"[0-9a-f]{40}", target):
        print("error: --ref must be a full 40-char commit sha",
              file=sys.stderr)
        return 1
    print(f"upstream ui-ux-pro-max: {target}")
    if target == current:
        print("up to date")
        return 0
    print("update available")
    if args.check:
        return 3

    axe_before = axe_hash(root)
    try:
        with tempfile.TemporaryDirectory(
                prefix=".lean-corpus-", dir=root.parent) as tmp:
            work = Path(tmp)
            print("downloading recorded and new snapshots...")
            old_root = work / "old"
            old_vendored = download_snapshot(current, old_root)
            new_root = work / "new"
            new_vendored = download_snapshot(target, new_root)
            check_stack_drift(root, new_vendored)
            apply_local_patches(root, old_vendored, new_vendored, work)
            new_vendored_dir = work / "vendored"
            build_new_vendored(new_root, new_vendored, new_vendored_dir)
            header = (root / "references" / "quick-reference.md") \
                .read_bytes().split(b"\n", 1)[0] + b"\n"
            quick = header + (new_root / QUICK_REFERENCE_SRC).read_bytes()
            stage = stage_and_smoke(root, new_vendored_dir, quick,
                                    target, work)
            if args.dry_run:
                print("dry-run: staged corpus passes validate + smoke; "
                      "nothing swapped")
                return 3
            swap_in(root, stage)
    except (OSError, ValueError, urllib.error.URLError,
            subprocess.TimeoutExpired) as exc:
        print(f"update aborted, current corpus kept: {exc}",
              file=sys.stderr)
        return 1
    if axe_hash(root) != axe_before:
        print("error: axe-core changed during update; restore from backup",
              file=sys.stderr)
        return 1
    print(f"updated ui-ux-pro-max to {target}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
