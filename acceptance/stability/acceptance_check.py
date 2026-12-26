#!/usr/bin/env python3
"""Independent acceptance check for ACCEPTANCE.md section C (stability),
written separately from the attack corpora with fresh inputs.
Clauses: (1) no traceback on user error, clean exit+message;
(2) no hangs, verify timeout exits 2 not 0; (3) same input, same verdict;
(4) normal pages zero false alarms; (5) valid inputs succeed 100%;
(6) zero silent wrong results. Writes JSON to argv[1]."""
import hashlib, json, os, pathlib, subprocess, sys, tempfile, time
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from normal_pages import PAGES
ROOT = pathlib.Path(__file__).resolve().parents[2]
D = str(ROOT / "scripts" / "design.py"); P = sys.executable
WORK = pathlib.Path(tempfile.mkdtemp(prefix="stab-acc-")); checks = []
def check(clause, name, ok, detail=""):
    checks.append(dict(clause=clause, name=name, ok=bool(ok), detail=str(detail)[:300]))
def run(args, env=None, timeout=60):
    e = dict(os.environ)
    for k, v in (env or {}).items():
        if v is None: e.pop(k, None)
        else: e[k] = v
    t = time.time()
    try:
        r = subprocess.run([P, D, *args], capture_output=True, timeout=timeout, env=e, stdin=subprocess.DEVNULL)
        return r.returncode, (r.stdout + r.stderr).decode("utf-8", "replace"), time.time() - t, r.stdout
    except subprocess.TimeoutExpired:
        return "TIMEOUT", "", time.time() - t, b""
# (5)+(4) valid corpus incl. normal pages and env anomalies: 100% exit 0
valid = []
for name, html in PAGES.items():
    f = WORK / f"{name}.html"; f.write_text(html, encoding="utf-8")
    valid.append((f"verify-normal-{name}", ["verify", str(f)], None, 90))
valid += [
    ("search-ux", ["search", "focus indicator outline", "--domain", "ux"], None, 60),
    ("search-color", ["search", "fintech dashboard palette", "--domain", "color"], None, 60),
    ("search-stack", ["search", "dialog component", "--stack", "shadcn"], None, 60),
    ("system", ["system", "clinic appointment booking", "-p", "Clinic"], None, 60),
    ("system-zh", ["system", "医院 预约 挂号", "-p", "医院项目", "--lang", "zh-Hans"], None, 60),
    ("registries", ["registries", "react"], None, 60),
    ("reference", ["reference", "accessibility"], None, 60),
    ("validate", ["validate"], None, 60),
    ("env-pythonpath", ["search", "focus indicator", "--domain", "ux"], {"PYTHONPATH": "/tmp"}, 60),
    ("env-inspect", ["registries"], {"PYTHONINSPECT": "1"}, 60),
    ("env-warnings", ["validate"], {"PYTHONWARNINGS": "error"}, 60),
    ("locale-c", ["verify", str(WORK / "dashboard.html")],
     {"LC_ALL": "C", "LANG": "C", "PYTHONUTF8": "0", "PYTHONCOERCECLOCALE": "0",
      "_DESIGN_UTF8_REEXEC": "1"}, 90),
]
proj = WORK / "项目 proj"; proj.mkdir()
valid.append(("persist-multi", ["system", "clinic appointment booking", "-p", "Clinic App",
              "--persist", "--output-dir", str(proj), "--page", "home", "--page", "booking",
              "--tokens", "css"], None, 60))
n_ok = 0
for name, args, env, to in valid:
    code, out, dt, _ = run(args, env, to)
    ok = code == 0 and "Traceback" not in out; n_ok += ok
    check("C5-valid-100%", name, ok, f"exit={code} {dt:.1f}s")
master = next(proj.rglob("MASTER.md"), None)
if master:
    code, out, dt, _ = run(["master", str(master), "typography"])
    check("C5-valid-100%", "master-section", code == 0 and "Traceback" not in out, f"exit={code}")
    n_ok += code == 0
check("C5-valid-100%", "valid-rate", n_ok == len(valid) + 1, f"{n_ok}/{len(valid)+1}")
check("C4-zero-false-alarm", "normal-pages-6", all(c["ok"] for c in checks if c["name"].startswith("verify-normal")),
      "dashboard/landing/settings/dark/rtl/long-form all exit 0")
# (1) user errors: clean exit, message, no traceback
for name, args in [("no-args", []), ("bad-cmd", ["frobnicate"]), ("search-no-domain", ["search", "x"]),
                   ("verify-missing", ["verify", str(WORK / "nope.html")]),
                   ("master-missing", ["master", str(WORK / "nope.md")]),
                   ("bad-flag", ["search", "dashboard", "--wat", "1"]),
                   ("dup-flag", ["registries", "a", "b"]), ("empty-query", ["search", "", "--domain", "ux"])]:
    code, out, dt, _ = run(args)
    check("C1-no-traceback", name, code in (1, 2) and "Traceback" not in out and out.strip() != "", f"exit={code}")
# (2) no hangs
fifo = WORK / "fifo.html"; os.mkfifo(fifo)
code, out, dt, _ = run(["verify", str(fifo)], timeout=15)
check("C2-no-hang", "fifo-verify", code == 2 and dt < 15, f"exit={code} {dt:.1f}s")
chrome = WORK / "slow-chrome"; chrome.write_text("#!/bin/sh\nsleep 60\n"); chrome.chmod(0o755)
code, out, dt, _ = run(["verify", str(WORK / "dashboard.html")], {"DESIGN_CHROME": str(chrome)}, timeout=60)
check("C2-no-hang", "chrome-sleep-timeout-exit2", code == 2 and dt < 40, f"exit={code} {dt:.1f}s")
p = subprocess.Popen([P, D, "registries"], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                     stdin=subprocess.PIPE, env=dict(os.environ, PYTHONINSPECT="1"))
try:
    p.wait(timeout=10); check("C2-no-hang", "inspect-open-stdin", p.returncode == 0, f"exit={p.returncode}")
except subprocess.TimeoutExpired:
    p.kill(); check("C2-no-hang", "inspect-open-stdin", False, "hang")
finally:
    p.stdin.close()
# (3) determinism
for name, args in [("search", ["search", "dashboard spacing", "--domain", "ux"]),
                   ("system", ["system", "clinic booking", "-p", "Clinic"]),
                   ("verify", ["verify", str(WORK / "settings.html")])]:
    seen = set()
    for seed in ("0", "7", "random"):
        code, out, dt, raw = run(args, {"PYTHONHASHSEED": seed}, 90)
        seen.add((code, hashlib.sha256(raw).hexdigest()))
    check("C3-determinism", name, len(seen) == 1, f"{len(seen)} distinct")
# (6) zero silent wrong: bad page must fail, nonsense must not succeed,
# JSON must parse, persisted files must exist with generation marker
bad = WORK / "bad.html"
bad.write_text("<html><head><title>x</title></head><body><p style='font-size:8px;color:#bbb'>tiny</p>"
               "<img src='x.png'></body></html>", encoding="utf-8")
code, out, dt, _ = run(["verify", str(bad)], timeout=90)
check("C6-no-silent-wrong", "bad-page-exit1", code == 1, f"exit={code}")
code, out, dt, _ = run(["search", "zzqqxxyy nonexistentterm", "--domain", "ux"])
check("C6-no-silent-wrong", "nonsense-search-not-success", code == 1, f"exit={code}")
code, out, dt, raw = run(["search", "dashboard layout", "--domain", "ux", "--json"])
try:
    data = json.loads(raw.decode()); ok = code == 0 and data.get("count", 0) > 0
except Exception:
    ok = False
check("C6-no-silent-wrong", "json-parses-with-results", ok, f"exit={code}")
files = [f for f in proj.rglob("*") if f.is_file()]
marker = master and "design-generation:" in master.read_text(encoding="utf-8", errors="replace")
check("C6-no-silent-wrong", "persist-files-and-marker", len(files) >= 4 and bool(marker),
      f"{len(files)} files marker={bool(marker)}")
summary = dict(total=len(checks), passed=sum(c["ok"] for c in checks),
               failures=[c for c in checks if not c["ok"]], checks=checks)
pathlib.Path(sys.argv[1]).write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps({k: summary[k] for k in ("total", "passed", "failures")}, ensure_ascii=False))
