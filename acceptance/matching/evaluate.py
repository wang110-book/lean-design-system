"""Run fixed acceptance cases against a checkout. The rubric is separate from the router."""
from pathlib import Path
import concurrent.futures
import json
import re
import subprocess
import sys

cases = json.loads(Path(__file__).with_name(sys.argv[3] if len(sys.argv) > 3 else "cases.json").read_text("utf-8"))
root = Path(sys.argv[1]).resolve()
signals = {
    "dashboard": r"dashboard|kpi|metrics|analytics",
    "admin": r"back office|records|data table|management|inventory",
    "settings": r"settings|preferences",
    "panel": r"inspector|properties|parameter|plugin panel",
    "monitor": r"live status|alarms|telemetry|monitoring",
    "editor": r"canvas|editor|workspace",
    "booking": r"appointment|booking|time slot",
    "docs": r"article|documentation|navigation tree",
    "chat": r"message|conversation|thread",
    "checkout": r"payment|checkout",
    "auth": r"credentials|authentication|sign.in|login|registration",
    "marketing": r"hero|social proof|testimonials|showcase|landing|conversion|pricing|portfolio|gateway",
}


def evaluate(item):
    query, expected, *flags = item
    style, mode, motion = (flags + [""] * 3)[:3]
    p = subprocess.run([sys.executable, "-I", "-X", "utf8", "scripts/design.py",
                        "system", query, "-p", "Acceptance"], cwd=root, timeout=45,
                       encoding="utf8", capture_output=True)
    def field(pattern):
        m = re.search(pattern, p.stdout)
        return m[1].strip() if m else ""
    layout = field(r"### Pattern\s+- \*\*Name:\*\* (.+)")
    sections = field(r"\*\*Sections:\*\* (.+)")
    actual_style = field(r"### Style\s+- \*\*Name:\*\* (.+)")
    bg = field(r"\| Background \| .?(#[a-fA-F0-9]{6})")
    errors = []
    if expected == "reject":
        if p.returncode != 1 or layout or not re.search("no match|ambiguous|conflict", p.stderr, re.I):
            errors.append("abstain")
    else:
        if p.returncode or not all((layout, sections, actual_style, bg)):
            errors.append("incomplete")
        if not re.search(signals[expected], layout+" "+sections, re.I) or (
                expected != "marketing" and re.search("hero|testimonial|social proof|contact sales",
                                                       layout+" "+sections, re.I)):
            errors.append("layout")
        if style and bool(re.search(style.lstrip("!"), actual_style, re.I)) == style.startswith("!"):
            errors.append("style")
        if mode and bg and (sum(bytes.fromhex(bg[1:])) < 384) != (mode == "dark"):
            errors.append("mode")
        if motion and not re.search("no animation|disable.*motion|static feedback|no motion", p.stdout, re.I):
            errors.append("motion")
    return dict(query=query, expected=expected, code=p.returncode, pattern=layout, sections=sections,
                style=actual_style, background=bg, failures=errors)


with concurrent.futures.ThreadPoolExecutor(3) as pool:
    rows = list(pool.map(evaluate, cases))
Path(sys.argv[2]).write_text(json.dumps(rows, ensure_ascii=False, indent=2)+"\n", encoding="utf8", newline="\n")
failed = [r for r in rows if r["failures"]]
print(f"{len(rows)-len(failed)}/{len(rows)} passed")
for r in failed:
    print(r["query"], r["failures"], r["pattern"], r["style"])
sys.exit(bool(failed))
