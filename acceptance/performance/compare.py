"""Interleaved CLI wall times and functional comparison against a clean checkout."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import statistics
import subprocess
import sys
import tempfile
import time


CASES = {
    "search-color": ["search", "仪表盘 配色", "--domain", "color", "--json"],
    "search-ux": ["search", "keyboard focus feedback", "--domain", "ux"],
    "system": ["system", "saas dashboard analytics", "-p", "Metrics"],
    "css": ["system", "深色 Rhino 插件参数面板，禁用动效", "-p", "示例", "--tokens", "css"],
    "dtcg": ["system", "analytics dashboard", "-p", "App", "--tokens", "dtcg"],
    "save-4": ["system", "saas dashboard analytics", "-p", "App", "--persist", "-o", "{root}",
               "--tokens", "css", "--page", "dashboard", "--page", "设置", "--page", "login", "--page", "other"],
    "verify": ["verify", "acceptance/landing-fix/blind/page-a.html"],
    "review": ["review", "acceptance/phase3/corrected/review.json",
               "--baseline", "acceptance/phase3/after/report.json"],
}
SIDES = ("before", "after")


def fingerprint(root):
    # Only generated timestamps vary by design. Keep per-file markers,
    # whitespace, values, filenames and all user-visible design content.
    files = {}
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        data = path.read_bytes()
        if path.suffix == ".md":
            data = re.sub(rb"(\*\*Generated:\*\* )\d{4}-\d\d-\d\d \d\d:\d\d:\d\d", rb"\1<time>", data)
        files[path.relative_to(root).as_posix()] = hashlib.sha256(data).hexdigest()
    return files


def measure(checkout, args):
    with tempfile.TemporaryDirectory(prefix="lean bench ") as tmp:
        command = [sys.executable, "-I", "-X", "utf8", "scripts/design.py"]
        command.extend(tmp if arg == "{root}" else arg for arg in args)
        start = time.perf_counter()
        result = subprocess.run(command, cwd=checkout, encoding="utf8", capture_output=True, timeout=210)
        elapsed = round(time.perf_counter()-start, 4)
        if result.returncode:
            raise RuntimeError(f"{args} exit {result.returncode}: {result.stdout[:600]} {result.stderr[:600]}")
        output = result.stdout.replace(tmp, "<root>")
        report = None
        if args[0] == "review":
            path = Path(output.splitlines()[1].removeprefix("Report: "))
            output = output.replace(str(path.parent), "<report>")
            report = json.loads(path.read_text("utf8"))
            plan = (checkout / args[1]).resolve()
            if Path(report["source"]) != plan:
                raise ValueError("Review used a different plan file")
            output = output.replace(str(plan), args[1])
            report["source"] = args[1]
            if report["status"] != "pass" or len(report["flows"]) != 6:
                raise ValueError("Incomplete review")
        return elapsed, dict(stdout=output, stderr=result.stderr.replace(tmp, "<root>"),
                             files=fingerprint(Path(tmp)), report=report)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--runs", type=int, default=4)
    parser.add_argument("--only", choices=CASES, nargs="+")
    opt = parser.parse_args()
    if opt.runs < 1:
        parser.error("runs must be positive")
    results = {}
    for name in opt.only or CASES:
        samples = {side: [] for side in SIDES}
        expected = None
        for i in range(opt.runs):
            for side in SIDES[::(-1 if i % 2 else 1)]:
                elapsed, observed = measure(getattr(opt, side), CASES[name])
                if expected is None:
                    expected = observed
                if observed != expected:
                    for k in expected:
                        if observed[k] != expected[k]:
                            print(name, k, str(expected[k])[:1100], str(observed[k])[:1100])
                    raise ValueError(f"{name} output differed during {side} round {i+1}")
                samples[side].append(elapsed)
        a,b = (statistics.median(samples[k]) for k in SIDES)
        results[name] = dict(seconds=samples, before_median=round(a,4), after_median=round(b,4),
                             reduction_percent=round(100*(1-b/a),1))
        print(name, results[name], flush=True)
        opt.output.write_text(json.dumps(results, indent=2)+"\n", encoding="utf8", newline="\n")


if __name__ == "__main__":
    main()
