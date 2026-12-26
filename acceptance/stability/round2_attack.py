#!/usr/bin/env python3
"""Round 2 stability attack: fake-chrome behaviour, normal-page variants
(zero false alarms), huge/mutating files, boundaries, env leftovers,
concurrency mixes, silent-wrong checks (JSON parseability, caps).
Expect: valid=exit0; clean=exit 0/1/2 no traceback/hang; error=exit1/2."""
import concurrent.futures, hashlib, json, os, pathlib, stat, subprocess, sys, tempfile, time
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from normal_pages import PAGES
ROOT = pathlib.Path(__file__).resolve().parents[2]
D = str(ROOT / "scripts" / "design.py"); P = sys.executable
WORK = pathlib.Path(tempfile.mkdtemp(prefix="stab-r2-")); results = []
def record(name, expect, code, out, dt):
    tb = "Traceback (most recent call last)" in out; hang = code == "TIMEOUT"
    ok = (code == 0 if expect == "valid" else code in (1, 2) if expect == "error"
          else code in (0, 1, 2)) and not tb
    results.append(dict(name=name, expect=expect, exit=code, traceback=tb, hang=hang,
                        ok=bool(ok), secs=round(dt, 2), out=out[:400]))
def run(name, expect, args, env=None, timeout=60):
    e = dict(os.environ)
    for k, v in (env or {}).items():
        if v is None: e.pop(k, None)
        else: e[k] = v
    t = time.time()
    try:
        r = subprocess.run(args, capture_output=True, timeout=timeout, env=e, stdin=subprocess.DEVNULL)
        record(name, expect, r.returncode, (r.stdout + r.stderr).decode("utf-8", "replace"), time.time() - t)
        return r
    except subprocess.TimeoutExpired:
        record(name, expect, "TIMEOUT", "", time.time() - t)
    except OSError as ex:  # e.g. OS rejects argv before wrapper starts
        record(name, expect, "OSERROR", str(ex), time.time() - t)
def cli(name, expect, *args, **kw): return run(name, expect, [P, D, *args], **kw)
# normal variants: zero false alarms (ACCEPTANCE C)
for name, html in PAGES.items():
    f = WORK / f"page-{name}.html"; f.write_text(html, encoding="utf-8")
    cli(f"normal-{name}", "valid", "verify", str(f), timeout=90)
normal = WORK / "page-dashboard.html"
# fake chrome via DESIGN_CHROME
chrome_dir = WORK / "chrome"; chrome_dir.mkdir()
for name, body in {
    "sleep": "#!/bin/sh\nsleep 60\n", "daemon": "#!/bin/sh\nsleep 60 &\necho garbage\nexit 0\n",
    "flood": "#!/bin/sh\nhead -c 50000000 /dev/zero | tr '\\0' 'x'\n",
    "crash": "#!/bin/sh\nkill -SEGV $$\n", "garbage": "#!/bin/sh\necho nope\nexit 0\n",
    "slow-drip": "#!/bin/sh\nfor i in 1 2 3 4 5; do echo x; sleep 4; done\n"}.items():
    f = chrome_dir / name; f.write_text(body); f.chmod(0o755)
    cli(f"chrome-{name}", "error", "verify", str(normal), env={"DESIGN_CHROME": str(f)}, timeout=100)
# huge / odd files
huge = WORK / "huge.html"; huge.write_text(PAGES["landing"].replace("</main>", "<!--" + "x" * 25_000_000 + "--></main>"), encoding="utf-8")
cli("verify-huge-25mb-comment", "clean", "verify", str(huge), timeout=90)
many = WORK / "many.html"; many.write_text(PAGES["dashboard"].replace("</main>", "<p>条目</p>" * 30000 + "</main>"), encoding="utf-8")
cli("verify-30k-elements", "clean", "verify", str(many), timeout=90)
master_huge = WORK / "MASTER.md"; master_huge.write_bytes(b"# T\n## Color\n" + b"x" * 1_900_000)
cli("master-1.9mb-line", "clean", "master", str(master_huge), "color")
master_nul = WORK / "nul.md"; master_nul.write_bytes(b"# T\x00\xff\xfe\n## Color\nred\x00blue\n")
cli("master-nul-invalid-utf8", "clean", "master", str(master_nul), "color")
loop = WORK / "loop.html"; loop.symlink_to(loop)
cli("verify-symlink-loop", "error", "verify", str(loop), timeout=30)
cssdir = WORK / "css"; cssdir.mkdir()
(cssdir / "a.css").write_text('@import "b.css"; body{color:#111}')
(cssdir / "b.css").write_text('@import "a.css"; body{background:#fff}')
os.mkfifo(cssdir / "fifo.css")
csspage = cssdir / "p.html"; csspage.write_text(PAGES["landing"].replace("</style>", '</style><link rel="stylesheet" href="a.css"><link rel="stylesheet" href="fifo.css">'), encoding="utf-8")
cli("verify-css-import-cycle-fifo", "valid", "verify", str(csspage), timeout=90)
# mutation during verify
mut = WORK / "mut.html"; mut.write_text(PAGES["dashboard"], encoding="utf-8")
p = subprocess.Popen([P, D, "verify", str(mut)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL)
time.sleep(0.3); mut.write_text(PAGES["dashboard"] + "<!--changed-->", encoding="utf-8")
try:
    o, e = p.communicate(timeout=60); record("verify-file-mutates", "clean", p.returncode, (o + e).decode("utf-8", "replace"), 0)
except subprocess.TimeoutExpired:
    p.kill(); record("verify-file-mutates", "clean", "TIMEOUT", "", 0)
# boundaries
cli("query-500", "clean", "search", "dashboard " * 50, "--domain", "ux")
cli("query-501plus", "error", "search", "d" * 501, "--domain", "ux")
cli("query-emoji-only", "clean", "search", "🎉🎉🎉", "--domain", "ux")
cli("query-punct-only", "clean", "search", "!!!???", "--domain", "ux")
cli("args-5000", "error", "registries", *["x"] * 5000)
cli("arg-100kb", "error", "search", "d" * 100_000, "--domain", "ux")
cli("reference-cjk-2char", "clean", "reference", "布局")
cli("registries-regex-chars", "clean", "registries", ".*[a-z]+$")
cli("system-dials-boundary", "valid", "system", "saas dashboard", "-p", "Demo", "--variance", "1", "--motion", "10", "--density", "10")
cli("system-dial-0", "error", "system", "saas dashboard", "-p", "Demo", "--density", "0")
cli("system-dial-11", "error", "system", "saas dashboard", "-p", "Demo", "--density", "11")
# silent-wrong: parseable JSON, caps honoured
r = cli("search-json-parseable", "valid", "search", "dashboard layout", "--domain", "ux", "--json")
try: json.loads(r.stdout.decode()); record("search-json-parses", "valid", 0, "", 0)
except Exception as ex: record("search-json-parses", "valid", 1, str(ex), 0)
r = cli("tokens-dtcg", "valid", "system", "saas dashboard", "-p", "Demo", "--tokens", "dtcg")
try: json.loads(r.stdout.decode()); record("tokens-dtcg-parses", "valid", 0, "", 0)
except Exception as ex: record("tokens-dtcg-parses", "valid", 1, (r.stdout[:200] if r else b"").decode("utf-8", "replace"), 0)
r = cli("search-n-cap", "valid", "search", "dashboard layout spacing color", "--domain", "ux", "-n", "5")
record("search-n-cap-count", "valid", 0 if r and r.stdout.decode().count("### Result") <= 5 else 1, "", 0)
# env leftovers on valid inputs
for k, v in [("PYTHONSAFEPATH", "1"), ("VIRTUAL_ENV", "/nonexistent-venv"), ("COLUMNS", "1"),
             ("NO_COLOR", "1"), ("TERM", "dumb"), ("CI", "true"), ("PYTHONDONTWRITEBYTECODE", "1")]:
    cli(f"env-{k.lower()}", "valid", "registries", env={k: v})
cli("env-warnings-error-all", "valid", "validate", env={"PYTHONWARNINGS": "error"})
cli("env-warnings-error-master-missing", "error", "master", str(WORK / "nope.md"), env={"PYTHONWARNINGS": "error"})
# persist boundaries + umask modes + repeat idempotence
proj = WORK / "proj"; proj.mkdir()
run("persist-umask000", "valid", ["bash", "-c", f"umask 000; exec {P} {D} system 'saas dashboard' -p Demo --persist --output-dir {proj} --page home --page about --tokens css"])
modes = [oct(stat.S_IMODE(f.stat().st_mode)) for f in proj.rglob("*") if f.is_file() and f.suffix in (".md", ".css", ".json")]
record("persist-modes-600", "valid", 0 if modes and all(m == "0o600" for m in modes) else 1, str(modes), 0)
cli("persist-repeat-idempotent", "clean", "system", "saas dashboard", "-p", "Demo", "--persist",
    "--output-dir", str(proj), "--page", "home", "--page", "about", "--tokens", "css")
proj2 = WORK / "proj2"; proj2.mkdir()
cli("persist-21-pages", "error", "system", "saas dashboard", "-p", "Demo", "--persist",
    "--output-dir", str(proj2), *[x for i in range(21) for x in ("--page", f"p{i}")])
record("persist-21-pages-nowrite", "valid", 0 if not list(proj2.rglob("MASTER.md")) else 1, "", 0)
cli("persist-output-is-file", "error", "system", "saas dashboard", "-p", "Demo", "--persist", "--output-dir", str(normal))
# concurrency mix + repeated determinism
def job(i):
    if i % 2: return subprocess.run([P, D, "verify", str(normal)], capture_output=True, timeout=90, stdin=subprocess.DEVNULL).returncode
    return subprocess.run([P, D, "search", "dashboard layout", "--domain", "ux"], capture_output=True, timeout=60, stdin=subprocess.DEVNULL).returncode
t = time.time()
with concurrent.futures.ThreadPoolExecutor(6) as ex: codes = list(ex.map(job, range(6)))
record("concurrent-verify-search-x6", "valid", 0 if all(c == 0 for c in codes) else 1, str(codes), time.time() - t)
outs = set()
for _ in range(3):
    r = subprocess.run([P, D, "verify", str(normal)], capture_output=True, timeout=90, stdin=subprocess.DEVNULL)
    outs.add((r.returncode, hashlib.sha256(r.stdout + r.stderr).hexdigest()))
record("verify-repeat-x3-deterministic", "valid", 0 if len(outs) == 1 and list(outs)[0][0] == 0 else 1, str(outs), 0)
fails = [r for r in results if not r["ok"]]; valid = [r for r in results if r["expect"] == "valid"]
summary = dict(round=2, total=len(results), passed=len(results) - len(fails), valid_total=len(valid),
               valid_passed=sum(r["ok"] for r in valid), tracebacks=sum(r["traceback"] for r in results),
               hangs=sum(r["hang"] for r in results),
               failures=[{k: r[k] for k in ("name", "exit", "traceback", "hang", "secs")} for r in fails], results=results)
pathlib.Path(sys.argv[1]).write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps({k: summary[k] for k in ("total", "passed", "valid_total", "valid_passed", "tracebacks", "hangs", "failures")}, ensure_ascii=False))
