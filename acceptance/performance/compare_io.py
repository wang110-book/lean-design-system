"""Compare selected logical file I/O in disposable copies of two checkouts.

Instruments Python's actual file operations, not device activity, journal
metadata, OS caches, interpreter imports or Chromium's own profile/cache.
"""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

# Loaded in disposable entry points only. Track completed, same-directory
# temp files when retired, including a lost exclusive-create race. A rewrite
# of an HTML probe counts its prior contents before the O_TRUNC as well.
TRACE = r'''
def _install_io_trace():
    import os, sys, tempfile
    from pathlib import Path
    stream = os.open(os.environ["LEAN_IO_LOG"], os.O_APPEND | os.O_CREAT | os.O_WRONLY, 0o600)
    def record(label, size):
        os.write(stream, f"{label} {size}\n".encode())
    def hook(event, args):
        if event == "os.walk" and os.path.basename(args[0]) == "studio":
            record("project_walk", 0)
            return
        if event not in ("os.rename", "os.remove", "open") or not isinstance(args[0], str):
            return
        name = os.path.basename(args[0])
        if event == "open" and not (args[2] & os.O_TRUNC):
            return
        label = None
        if name.startswith((".design-probe-", "design-probe-")) and name.endswith(".html"):
            label = "probe_write"
        elif name.startswith(".design-tmp-") or (name.startswith(".") and name.endswith(".tmp")):
            label = "atomic_write"
        if label and os.path.isfile(args[0]):
            n = os.stat(args[0]).st_size
            if n:
                record(label, n)
    sys.addaudithook(hook)
    if "_read_file" in globals():
        original_regular = globals()["_read_regular"]
        def read_regular(path, *args, **kwargs):
            result = original_regular(path, *args, **kwargs)
            if os.path.basename(path) == "MASTER.md":
                record("master_read", len(result[0]))
            return result
        globals()["_read_regular"] = read_regular
        original = globals()["_read_file"]
        def read_file(path, *args, **kwargs):
            data = original(path, *args, **kwargs)
            if str(path).endswith(".csv") and isinstance(data, bytes):
                record("fingerprint_read",len(data))
            return data
        globals()["_read_file"] = read_file
        old = tempfile.TemporaryFile
        def log_file(*args, **kwargs):
            record("log_temp",0)
            return old(*args, **kwargs)
        tempfile.TemporaryFile = log_file
        from concurrent.futures import ThreadPoolExecutor
        original_submit = ThreadPoolExecutor.submit
        def submit(*args, **kwargs):
            record("pool_submit", 0)
            return original_submit(*args, **kwargs)
        ThreadPoolExecutor.submit = submit
    if "ASSETS" in globals():
        original_read = globals()["read"]
        def read_asset(path, *args, **kwargs):
            data = original_read(path, *args, **kwargs)
            if Path(path).suffix.lower() in ASSETS and Path(path).is_relative_to(Path(sys.argv[1]).parent):
                record("source_read",len(data))
            return data
        globals()["read"] = read_asset
        original_view = globals()["review_view"]
        active = 0
        async def track_view(*args, **kwargs):
            nonlocal active
            active += 1
            if active > 1:
                record("overlapping_view", 0)
            try:
                return await original_view(*args, **kwargs)
            finally:
                active -= 1
        globals()["review_view"] = track_view
if __name__ == "__main__":
    _install_io_trace()
'''


def stage(source, target):
    for folder in ("scripts", "upstream", "references"):
        shutil.copytree(source / folder, target / folder, ignore=shutil.ignore_patterns("__pycache__"))
    for name in ("design", "recommend", "review"):
        path = target / "scripts" / (name + ".py")
        src = path.read_text("utf8")
        start = src.rindex('if __name__ == "__main__":')
        path.write_text(src[:start]+TRACE+"\n"+src[start:], "utf8", newline="\n")
    # A saved preference on the benchmark host must not affect this test.
    config = target / "scripts/browser_settings.py"
    if config.exists():
        with config.open("a", encoding="utf8") as stream:
            stream.write("\ndef preference_path(): return Path(__file__).with_name('test-mode')\n")


def run(root, source, log, command, first):
    env = dict(os.environ, LEAN_IO_LOG=str(log))
    env.pop("DESIGN_SERIAL", None)
    if first:
        env["DESIGN_SERIAL"] = "1"
    log.write_bytes(b"")
    proc = subprocess.run([sys.executable,"-I","-X","utf8",str(root/"scripts/design.py"),*command],
                          cwd=source, env=env, capture_output=True, encoding="utf8", timeout=210)
    if proc.returncode:
        raise RuntimeError(proc.stderr + proc.stdout[:400])
    values = {}
    for line in log.read_text("ascii").splitlines():
        label, size = line.split()
        stat = values.setdefault(label, {"count":0, "bytes":0})
        stat["count"] += 1
        stat["bytes"] += int(size)
    return values


def compare(before, after, only=()):
    results = {}
    with tempfile.TemporaryDirectory(prefix="lean-io-") as tmp:
        tmp = Path(tmp)
        for index, checkout in enumerate((before, after)):
            target = tmp / str(index) / "lean-design-system"
            stage(checkout, target)
            project = tmp / ("project"+str(index))
            project.mkdir()
            cases = {
                "save-8": ["system","saas dashboard analytics","-p","Studio","--persist","-o",str(project),
                           "--tokens","css",*(a for i in range(8) for a in ("--page",f"page-{i}"))],
                "verify": ["verify",str(after/"acceptance/landing-fix/blind/page-a.html")],
                "review": ["review",str(after/"acceptance/phase3/corrected/review.json"),
                           "--baseline",str(after/"acceptance/phase3/after/report.json")],
            }
            for name, cmd in cases.items():
                if only and name not in only:
                    continue
                values = run(target, after, tmp/"counts", cmd, not index)
                if "pool_submit" in values or "overlapping_view" in values:
                    raise ValueError("Expected serial execution")
                results.setdefault(name, {})[("before","after")[index]] = values
                print(name,index,values,flush=True)
        def snapshot(project):
            data = {}
            for p in project.rglob("*"):
                if p.is_file():
                    data[p.relative_to(project)] = re.sub(
                        rb"(\*\*Generated:\*\* )\d{4}-\d\d-\d\d \d\d:\d\d:\d\d",rb"\1<time>",p.read_bytes())
            return data
        if not results:
            raise ValueError("Unknown benchmark")
        if snapshot(tmp/"project0") != snapshot(tmp/"project1"):
            raise ValueError("Generated files differ")
    return results


if __name__ == "__main__":
    metrics = compare(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), sys.argv[4:])
    Path(sys.argv[3]).write_text(json.dumps(metrics,indent=2)+"\n", "utf8", newline="\n")
