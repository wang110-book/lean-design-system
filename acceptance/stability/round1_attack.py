#!/usr/bin/env python3
"""Round 1 stability attack corpus (direction B). Novel angles vs prior
24 rounds: interpreter-env anomalies, locale/re-exec spoofing, file types,
deleted cwd, hash-seed determinism, concurrency, resource limits, signals.
Expectation classes: valid=must exit 0; clean=exit in (0,1,2), no traceback,
no hang; error=exit 2 (or 1 where documented), no traceback, no hang.
Writes JSON summary to argv[1]."""
import concurrent.futures, hashlib, json, os, pathlib, signal, subprocess, sys, tempfile, time
ROOT = pathlib.Path(__file__).resolve().parents[2]
D = str(ROOT / "scripts" / "design.py"); P = sys.executable
WORK = pathlib.Path(tempfile.mkdtemp(prefix="stab-r1-"))
NORMAL = WORK / "normal.html"
NORMAL.write_text("""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>正常</title>
<style>body{font-family:sans-serif;color:#111;background:#fff;margin:24px;line-height:1.6}
button,a{min-height:44px;min-width:44px;display:inline-flex;align-items:center;padding:0 16px}
button:focus-visible,a:focus-visible{outline:3px solid #005fcc;outline-offset:2px}</style>
</head><body><h1>标题</h1><p>正文内容足够长，用于正常页面零假红验证。</p>
<button type="button">确定</button> <a href="#x">链接</a><p id="x">尾部</p></body></html>""", encoding="utf-8")
(WORK / "pypath").mkdir(); (WORK / "pypath" / "json.py").write_text("raise RuntimeError('shadowed')\n")
results = []
def record(name, expect, code, out, dt, extra=""):
    tb = "Traceback (most recent call last)" in out
    hang = code == "TIMEOUT"
    if expect == "valid": ok = code == 0 and not tb
    elif expect == "error": ok = code in (1, 2) and not tb
    else: ok = code in (0, 1, 2) and not tb
    results.append(dict(name=name, expect=expect, exit=code, traceback=tb, hang=hang,
                        ok=bool(ok), secs=round(dt, 2), extra=extra, out=out[:400]))
def run(name, expect, args, env=None, timeout=30, cwd=None):
    e = dict(os.environ)
    for k, v in (env or {}).items():
        if v is None: e.pop(k, None)
        else: e[k] = v
    t = time.time()
    try:
        r = subprocess.run(args, capture_output=True, timeout=timeout, env=e,
                           cwd=cwd, stdin=subprocess.DEVNULL)
        out = (r.stdout + r.stderr).decode("utf-8", "replace")
        record(name, expect, r.returncode, out, time.time() - t)
        return r
    except subprocess.TimeoutExpired:
        record(name, expect, "TIMEOUT", "", time.time() - t)
def cli(name, expect, *args, **kw): return run(name, expect, [P, D, *args], **kw)
# --- valid inputs (100% must succeed, ACCEPTANCE C) ---
cli("valid-search", "valid", "search", "dashboard layout spacing", "--domain", "ux")
cli("valid-search-json", "valid", "search", "dashboard layout", "--domain", "ux", "--json")
cli("valid-search-stack", "valid", "search", "button variants", "--stack", "shadcn")
cli("valid-system", "valid", "system", "saas dashboard analytics", "-p", "Demo")
cli("valid-system-zh", "valid", "system", "餐饮 点餐 小程序", "-p", "中文项目", "--lang", "zh-Hans")
cli("valid-system-tokens", "valid", "system", "saas dashboard", "-p", "Demo", "--tokens", "css")
cli("valid-registries", "valid", "registries")
cli("valid-registries-kw", "valid", "registries", "magic")
cli("valid-reference", "valid", "reference", "layout")
cli("valid-validate", "valid", "validate")
cli("valid-verify-normal", "valid", "verify", str(NORMAL), timeout=60)
proj = WORK / "proj 中文"; proj.mkdir()
cli("valid-persist-zh-space", "valid", "system", "saas dashboard analytics", "-p", "中文 项目",
    "--persist", "--output-dir", str(proj), "--page", "首页")
master = next(proj.rglob("MASTER.md"), None)
if master: cli("valid-master", "valid", "master", str(master), "color")
else: record("valid-master", "valid", "MISSING", "no MASTER.md", 0)
# --- interpreter env anomalies on valid inputs ---
cli("env-pythonpath-shadow-search", "valid", "search", "dashboard layout", "--domain", "ux",
    env={"PYTHONPATH": str(WORK / "pypath")})
cli("env-pythonpath-shadow-registries", "valid", "registries", env={"PYTHONPATH": str(WORK / "pypath")})
cli("env-pythonpath-shadow-validate", "valid", "validate", env={"PYTHONPATH": str(WORK / "pypath")})
cli("env-pythoninspect", "valid", "registries", env={"PYTHONINSPECT": "1"})
_p = subprocess.Popen([P, D, "registries"], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                      stdin=subprocess.PIPE, env=dict(os.environ, PYTHONINSPECT="1"))
try:  # stdin pipe held open, no data: a REPL drop would hang here
    _p.wait(timeout=8); record("env-pythoninspect-open-stdin", "valid", _p.returncode, "", 0)
except subprocess.TimeoutExpired:
    _p.kill(); record("env-pythoninspect-open-stdin", "valid", "TIMEOUT", "", 0)
finally:
    _p.stdin.close()
cli("env-warnings-error-verify", "valid", "verify", str(NORMAL), env={"PYTHONWARNINGS": "error"}, timeout=60)
cli("env-warnings-error-search", "valid", "search", "dashboard layout", "--domain", "ux",
    env={"PYTHONWARNINGS": "error"})
cli("env-home-unset", "valid", "search", "dashboard layout", "--domain", "ux", env={"HOME": None})
cli("env-path-empty-verify", "valid", "verify", str(NORMAL), env={"PATH": ""}, timeout=60)
cli("env-tmpdir-nonexist-verify", "valid", "verify", str(NORMAL), env={"TMPDIR": str(WORK / "nope")}, timeout=60)
cli("env-tz-invalid", "valid", "validate", env={"TZ": "Invalid/Zone"})
cli("env-lang-invalid", "valid", "search", "dashboard layout", "--domain", "ux",
    env={"LANG": "xx_INVALID.UTF-99", "LC_ALL": "xx_INVALID"})
# --- locale / re-exec spoofing ---
ascii_env = {"LC_ALL": "C", "LANG": "C", "PYTHONUTF8": "0", "PYTHONCOERCECLOCALE": "0"}
cli("locale-c-verify", "valid", "verify", str(NORMAL), env=ascii_env, timeout=60)
spoof = dict(ascii_env, _DESIGN_UTF8_REEXEC="1")
cli("locale-c-spoofed-reexec-verify", "valid", "verify", str(NORMAL), env=spoof, timeout=60)
cli("locale-c-spoofed-reexec-search-zh", "clean", "search", "中文 dashboard", "--domain", "ux", env=spoof)
cli("locale-c-spoofed-reexec-system-zh", "clean", "system", "餐饮 点餐", "-p", "中文项目", env=spoof)
cli("env-internal-multi", "valid", "verify", str(NORMAL), env={"_DESIGN_MULTI": "1"}, timeout=60)
cli("env-internal-fd-huge", "valid", "registries", env={"_DESIGN_INCLUDED_FD": "9" * 5000})
cli("env-chrome-nonexist", "error", "verify", str(NORMAL), env={"DESIGN_CHROME": "/nonexistent/chrome"}, timeout=60)
cli("env-chrome-true", "error", "verify", str(NORMAL), env={"DESIGN_CHROME": "/bin/true"}, timeout=60)
# --- file types / odd paths ---
for cmd in ("verify", "master"):
    fifo = WORK / f"fifo-{cmd}"; os.mkfifo(fifo)
    cli(f"fifo-{cmd}", "error", cmd, str(fifo), timeout=10)
cli("devzero-verify", "error", "verify", "/dev/zero", timeout=10)
cli("devnull-verify", "error", "verify", "/dev/null", timeout=10)
cli("dir-verify", "error", "verify", str(WORK), timeout=10)
run("argv-invalid-utf8-search", "clean", [P.encode(), D.encode(), b"search", b"\xff\xfe dashboard", b"--domain", b"ux"])
run("argv-invalid-utf8-verify", "error", [P.encode(), D.encode(), b"verify", b"/tmp/\xff.html"])
run("argv-invalid-utf8-cmd", "error", [P.encode(), D.encode(), b"\xff\xfe"])
gone = WORK / "gone"; gone.mkdir()
run("deleted-cwd-search", "valid", ["bash", "-c", f"cd {gone} && rmdir {gone} && {P} {D} search 'dashboard layout' --domain ux"])
gone2 = WORK / "gone2"; gone2.mkdir()
run("deleted-cwd-verify-abs", "valid", ["bash", "-c", f"cd {gone2} && rmdir {gone2} && {P} {D} verify {NORMAL}"], timeout=60)
# --- flag forms / duplicates (silent-wrong hunt) ---
cli("dup-domain", "error", "search", "dashboard", "--domain", "ux", "--domain", "style")
cli("dup-n", "error", "search", "dashboard", "--domain", "ux", "-n", "2", "-n", "3")
cli("dup-project", "error", "system", "saas dashboard", "-p", "A", "-p", "B")
cli("flag-eq-form", "valid", "search", "dashboard layout", "--domain=ux", "-n=2")
cli("flag-bool-eq", "error", "system", "saas dashboard", "-p", "Demo", "--persist=true")
cli("flag-abbrev", "error", "search", "dashboard", "--dom", "ux")
cli("flag-case", "error", "search", "dashboard", "--DOMAIN", "ux")
cli("dashdash-query", "clean", "search", "--", "--domain")
cli("n-zero", "clean", "search", "dashboard", "--domain", "ux", "-n", "0")
cli("n-huge", "clean", "search", "dashboard", "--domain", "ux", "-n", "99999999999999999999")
cli("dial-float", "error", "system", "saas dashboard", "-p", "Demo", "--density", "5.5")
cli("reference-offset-huge", "clean", "reference", "layout", "999999999")
cli("reference-offset-neg", "error", "reference", "layout", "-1")
# --- determinism across hash seeds ---
for cmd in (["search", "dashboard layout spacing", "--domain", "ux"],
            ["system", "saas dashboard analytics", "-p", "Demo"], ["registries"], ["reference", "layout"]):
    hashes = set()
    for seed in ("0", "1", "42", "random"):
        e = dict(os.environ, PYTHONHASHSEED=seed)
        r = subprocess.run([P, D, *cmd], capture_output=True, timeout=60, env=e, stdin=subprocess.DEVNULL)
        hashes.add(hashlib.sha256(r.stdout + r.stderr).hexdigest())
    record(f"determinism-{cmd[0]}", "valid", 0 if len(hashes) == 1 else 1,
           f"{len(hashes)} distinct outputs", 0)
# --- concurrency ---
def one_verify(_):
    r = subprocess.run([P, D, "verify", str(NORMAL)], capture_output=True, timeout=90, stdin=subprocess.DEVNULL)
    return r.returncode, r.stdout
t = time.time()
with concurrent.futures.ThreadPoolExecutor(4) as ex: res = list(ex.map(one_verify, range(4)))
record("concurrent-verify-x4", "valid", 0 if all(c == 0 for c, _ in res) and len({o for _, o in res}) == 1 else 1,
       str([c for c, _ in res]), time.time() - t)
# --- resource limits: must terminate clean, never traceback/hang/false-pass ---
run("ulimit-fd16-verify", "clean", ["bash", "-c", f"ulimit -n 16; exec {P} {D} verify {NORMAL}"], timeout=60)
run("ulimit-vmem-search", "clean", ["bash", "-c", f"ulimit -v 262144; exec {P} {D} search 'dashboard layout' --domain ux"])
proj2 = WORK / "proj-f0"; proj2.mkdir()
run("ulimit-fsize0-persist", "error",
    ["bash", "-c", f"ulimit -f 0; exec {P} {D} system 'saas dashboard' -p Demo --persist --output-dir {proj2}"])
# --- forced EPIPE ---
r_, w_ = os.pipe(); os.close(r_)
p = subprocess.Popen([P, D, "registries"], stdout=w_, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL)
os.close(w_); _, err = p.communicate(timeout=30)
record("forced-epipe", "error", p.returncode, err.decode("utf-8", "replace"), 0)
# --- SIGTERM during verify: terminates, no traceback ---
p = subprocess.Popen([P, D, "verify", str(NORMAL)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL)
time.sleep(0.4); p.send_signal(signal.SIGTERM)
try:
    o, e2 = p.communicate(timeout=15)
    record("sigterm-verify", "clean", 2 if p.returncode in (2, -signal.SIGTERM) else p.returncode,
           (o + e2).decode("utf-8", "replace"), 0)
except subprocess.TimeoutExpired:
    p.kill(); record("sigterm-verify", "clean", "TIMEOUT", "", 0)
fails = [r for r in results if not r["ok"]]
valid = [r for r in results if r["expect"] == "valid"]
summary = dict(round=1, total=len(results), passed=len(results) - len(fails),
               valid_total=len(valid), valid_passed=sum(r["ok"] for r in valid),
               tracebacks=sum(r["traceback"] for r in results), hangs=sum(r["hang"] for r in results),
               failures=[{k: r[k] for k in ("name", "exit", "traceback", "hang")} for r in fails],
               results=results)
pathlib.Path(sys.argv[1]).write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps({k: summary[k] for k in ("total", "passed", "valid_total", "valid_passed", "tracebacks", "hangs", "failures")}, ensure_ascii=False))
