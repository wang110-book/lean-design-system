#!/usr/bin/env python3
"""Prompt-quality acceptance matrix per references/prompt-quality.md."""
import json, os, subprocess, sys, tempfile, shutil
from pathlib import Path
import time

ROOT = Path(__file__).resolve().parents[1]
DESIGN = [sys.executable, "-I", "-X", "utf8", os.path.join(ROOT, "scripts/design.py")]

def run(args, cwd=ROOT):
    e = env.copy()
    p = subprocess.run(DESIGN + args, cwd=cwd, capture_output=True, encoding="utf8", timeout=180, env=e)
    return p.returncode, p.stdout, p.stderr

results = []
def check(half, name, cond, detail, err=""):
    results.append((half, name, bool(cond), str(detail), len([l for l in err.splitlines() if l.strip()])))
    print(("PASS " if cond else "FAIL ") + f"[{half}] {name}: {detail}")

tmp = tempfile.mkdtemp(prefix="pq-")
try:
    env = os.environ.copy()
    env.pop("DESIGN_VERBOSE", None)
    home = Path(tmp) / "home"
    local = Path(env.get("LOCALAPPDATA", Path.home() / ".cache"))
    env.setdefault("PLAYWRIGHT_BROWSERS_PATH", str(local / "ms-playwright"))
    cache = Path(tmp) / "registries.json"
    cache.write_text(json.dumps(dict(fetched_at=time.time(), entries=[
        dict(name="@example", description="button")])), encoding="utf8")
    env.update(HOME=str(home), USERPROFILE=str(home), APPDATA=str(home / "roaming"),
               LOCALAPPDATA=str(home / "local"), XDG_CACHE_HOME=str(home / "cache"),
               DESIGN_REGISTRIES_CACHE=str(cache), DESIGN_REGISTRIES_OFFLINE="1")
    rc, out, err = run(["search", "仪表盘 布局", "--domain", "ux"])
    check("prompt", "translation mapping", "translated query" in err, err.strip().splitlines()[:1], err)

    rc, out, err = run(["search", "仪表盘 龘龘", "--domain", "ux"])
    check("prompt", "unmapped chinese", "unmapped" in err, err.strip().splitlines()[:2], err)

    rc, out, err = run(["search", "not dark dashboard", "--domain", "style"])
    check("prompt", "negation", "negation" in err, err.strip().splitlines()[:1], err)

    rc, out, err = run(["search", "dashboard layout"])
    check("prompt", "missing --domain routing", "--domain" in err, err.strip().splitlines()[:1], err)

    rc, out, err = run(["search", "tableau de bord pour les utilisateurs", "--domain", "ux"])
    check("prompt", "non-english query", ("non-English" in err or "translated" in err or "unmapped" in err), err.strip().splitlines()[:2], err)

    rc, out, err = run(["system", "saas dashboard admin analytics", "-p", "PQDash"])
    check("prompt", "system recommendation", "recommendation:" in err, f"{len(err.splitlines())} lines", err)
    check("silent", "app-context dual-brand note-only", rc == 0 and "two brand" not in err and "brand colours" not in err, err.strip().splitlines()[-2:], err)

    rc, out, err = run(["system", "landing page marketing hero vibrant gradient", "-p", "PQLand"])
    check("prompt", "landing dual-brand warning", rc == 0 and "competing brand colours" in err, f"dual-brand tip={'brand' in err}, lines={len(err.splitlines())}", err)

    rc, out, err = run(["system", "fintech dashboard", "-p", "PQLang", "--lang", "fr"])
    check("prompt", "--lang misuse", "--lang" in err, err.strip().splitlines()[:3], err)

    rc, out, err = run(["registries"])
    reg = json.loads((ROOT / "references/registries.json").read_bytes())
    check("silent", "registries fresh licence silent", rc == 0 and "licence check" not in err, f"checked={reg.get('checked')}", err)

    bad = os.path.join(tmp, "MASTER.md"); open(bad, "w").write("# hello\nno markers here\n")
    rc, out, err = run(["master", bad, "color"])
    check("prompt", "MASTER no markers", "MASTER" in err, err.strip().splitlines()[:1], err)

    proj = os.path.join(tmp, "proj"); os.makedirs(proj)
    rc, out, err = run(["system", "saas dashboard", "-p", "PQProj", "--persist", "--output-dir", proj])
    check("prompt", "persist recommendation", "recommendation:" in err, f"rc={rc}", err)
    rc, out, err = run(["system", "saas dashboard", "-p", "PQProj", "--persist", "--output-dir", proj, "--force"])
    check("prompt", "--force overwrite warn", "--force" in err and "hand edits" in err, err.strip().splitlines()[:3], err)
    rc, out, err = run(["system", "saas dashboard", "-p", "PQProj", "--persist", "--output-dir", proj])
    check("prompt", "persist refused without force", rc != 0, f"rc={rc} err={err.strip().splitlines()[:2]} out={out.strip().splitlines()[:2]}", err)

    hard = os.path.join(tmp, "hard.html")
    open(hard, "w").write("""<!doctype html><html><head><title>t</title></head><body>
    <p style="color:#bbbbbb;background:#ffffff">low contrast text here</p>
    <img src="x.png"><button style="width:10px;height:10px"></button>
    <a href="#">fake</a></body></html>""")
    rc, out, err = run(["verify", hard])
    check("prompt", "verify hard issues", rc == 1 and len(out + err) > 0, f"rc={rc}", err)

    adv = os.path.join(tmp, "adv.html")
    btns = "".join(f'<button style="width:30px;height:30px">B{i}</button>' for i in range(20))
    open(adv, "w").write(f"<!doctype html><html><head><title>t</title></head><body>{btns}</body></html>")
    rc, out, err = run(["verify", adv])
    lines = [l for l in err.splitlines() if l.strip()]
    dup = len(lines) - len(set(lines))
    check("prompt", "verify advisory aggregated xN", any("x20" in l or "similar" in l for l in lines), lines[:4], err)
    check("silent", "verify advisory no duplicate lines", dup == 0, f"lines={len(lines)} dup={dup}", err)
    check("silent", "verify advisory within guardrail", len(lines) <= 14, f"lines={len(lines)}", err)

    ext = os.path.join(tmp, "ext.html")
    open(ext, "w").write("""<!doctype html><html><head><title>t</title>
    <link rel="stylesheet" href="https://example.com/x.css"></head><body><h1>hi</h1></body></html>""")
    rc, out, err = run(["verify", ext])
    check("prompt", "external stylesheet not loaded", "external stylesheet" in err or "will not load" in err, err.strip().splitlines()[:2], err)

    rc, out, err = run(["review", os.path.join(tmp, "nope.html")])
    check("prompt", "review failure prompts once", rc != 0 and 1 <= len([l for l in err.splitlines() if l.strip()]) <= 2, f"rc={rc} err={err.strip().splitlines()[:2]}", err)

    rc, out, err = run(["search", "dashboard layout grid", "--domain", "ux"])
    check("silent", "clean english search+domain", rc == 0 and err.strip() == "", repr(err[:120]), err)

    rc, out, err = run(["validate"])
    check("silent", "validate happy path", rc == 0 and "warning" not in err.lower(), repr(err[:120]), err)

    rc, out, err = run(["reference", "layout"])
    check("silent", "reference happy path", rc == 0 and err.strip() == "", repr(err[:120]), err)

    rc, out, err = run(["registries", "button"])
    check("silent", "registries keyword silent stderr", rc == 0 and err.strip() == "", repr(err[:120]), err)

    rc, out, err = run(["report"])
    check("prompt", "report on demand", rc == 0 and len(out.strip()) > 0, out.strip().splitlines()[:2], err)

    rc, out, err = run(["search", "仪表盘 仪表盘 仪表盘", "--domain", "ux"])
    lines = [l for l in err.splitlines() if l.strip()]
    check("silent", "no duplicate tip in one run",
          rc == 1 and lines == ["translated query: dashboard dashboard dashboard"], lines, err)
finally:
    shutil.rmtree(tmp, ignore_errors=True)

prompt = [r for r in results if r[0] == "prompt"]
silent = [r for r in results if r[0] == "silent"]
recall = sum(r[2] for r in prompt) / len(prompt)
fpr = sum(not r[2] for r in silent) / len(silent)
print(f"\nrecall {sum(r[2] for r in prompt)}/{len(prompt)} = {recall:.0%}")
print(f"false-positive {sum(not r[2] for r in silent)}/{len(silent)} = {fpr:.0%}")
print("avg stderr lines prompt-half:", round(sum(r[4] for r in prompt)/len(prompt),1),
      "silent-half:", round(sum(r[4] for r in silent)/len(silent),1))
sys.exit(0 if recall == 1 and fpr == 0 else 1)
