# Direction B (stability) attack/defence report — 2026-12-26

Standard: ACCEPTANCE.md section C as tightened by the main agent
(2026-12-26): "no crashes with traceback on user error (clean exit code +
message); no hangs (every command terminates, verify timeout exits 2 not
0); same input gives same verdict; normal pages zero false alarms in
verify; commands succeed 100% on valid inputs across the attack corpus;
zero silent wrong results. Do not expand verify check categories; fix
defects in existing behaviour."

Note on method: this coordinator ran at subagent depth 2/2 (cannot spawn),
so attacker/defender/judge roles were executed sequentially by the same
agent using separate corpora (attack scripts vs. a separately written
acceptance check with fresh inputs), not by independent subagents.
Other directions were concurrently editing design.py/SKILL.md during this
work; their hunks were preserved (read-modify-write patches), and the
final regression runs below were against the then-current tree.
No upstream files were modified; verify check categories were not expanded.

## Round 1 — interpreter-env / locale / file-type angles (66 cases)

Corpus: `round1_attack.py` (valid inputs for every command; PYTHONPATH
stdlib shadowing; PYTHONINSPECT; PYTHONWARNINGS=error; HOME/PATH/TMPDIR/
TZ/LANG anomalies; C locale with spoofed `_DESIGN_UTF8_REEXEC=1`; internal
`_DESIGN_*` env; DESIGN_CHROME anomalies; FIFO//dev/zero/dir inputs;
invalid-UTF-8 argv; deleted cwd; duplicate/abbreviated/case-mangled flags;
hash-seed determinism; concurrent verify x4; ulimit fd/vmem/fsize;
forced EPIPE; SIGTERM during verify).

Before (`round1_before.json`): 57/66 passed, valid inputs 30/37 (81%),
8 tracebacks, 1 hang. Failures:
- PYTHONPATH containing a `json.py` crashed search/registries/validate
  with a traceback (wrapper import + upstream child inheritance).
- `PYTHONINSPECT=1` dropped a successful run into a REPL: traceback/exit 1
  on EOF stdin, hang on open stdin.
- `PYTHONWARNINGS=error` verify printed ResourceWarning tracebacks
  (chained `open(...).read()` leaks) on an otherwise passing page.
- C locale + leaked `_DESIGN_UTF8_REEXEC=1` suppressed the UTF-8 re-exec;
  verify/search-zh/system-zh crashed with UnicodeDecodeError traceback.

Fixes (scripts/design.py, SKILL.md only):
- Bootstrap scrubs `sys.path` to stdlib-prefix/zip entries before importing
  anything shadowable; PYTHONPATH/PYTHONHOME/PYTHONINSPECT/PYTHONSTARTUP/
  PYTHONWARNINGS/PYTHONBREAKPOINT are popped from the environment so
  children do not inherit them.
- Re-exec trusts `_DESIGN_UTF8_REEXEC` only when utf8 mode is really on;
  re-exec and the multi-page persist child use `python3 -I -X utf8`;
  upstream children use `-X utf8` (not `-I`: isolated mode drops the
  script dir and upstream sibling imports such as `core` break — caught
  as a regression during this round and fixed).
- Chrome subprocesses decode with explicit utf-8/replace.
- All chained `open(...).read()` sites close via a `_read_file` helper.
- Final exit is `os._exit(code)` after flushing, so PYTHONINSPECT cannot
  hijack a finished run.
- SKILL.md invocation prefix is now `python3 -I -X utf8 ...` with the
  reason stated; the wrapper also defends itself without it.

After (`round1_after.json`, re-run at the end as regression): 66/66,
valid 37/37 (100%), 0 tracebacks, 0 hangs.

## Round 2 — fake chrome / huge & mutating files / boundaries (53 cases)

Corpus: `round2_attack.py` (6 normal page variants — dashboard, landing,
settings, dark-mode, RTL, long-form; DESIGN_CHROME sleep/daemon/flood
50MB/crash/garbage/slow-drip; 25MB-comment HTML; 30k elements; 1.9MB-line
and NUL/invalid-UTF-8 MASTER; symlink loop; CSS @import cycle + FIFO
stylesheet; file mutating during verify; query/arg boundaries; JSON and
dtcg parseability; result caps; env leftovers; persist umask modes,
21-page refusal with no writes, repeat idempotence; concurrent
verify+search x6; verify repeat x3 determinism).

Before (`round2_before.json`): 50/53, valid 25/27, 1 traceback, 1 hang.
Failures:
- Slow-drip chrome (20s per run, under the 25s per-run timeout, retry x
  3 widths) stretched verify past 100s with no global deadline.
- A FIFO stylesheet blocked chrome's loader for the full 25s render
  timeout (exit 2) although the page itself was checkable; the CSS
  pre-scan was already guarded, chrome's own load was not.
- `PYTHONWARNINGS=error` validate still printed ResourceWarning
  tracebacks from two remaining chained reads (data-hash loops).

Fixes:
- Verify chrome runs share a 75s total deadline (25s per width);
  exhausting it is a timeout, exit 2, never a pass. Slow-drip now ends
  at 75.2s with exit 2; sleep/daemon at 25.2s exit 2; flood/crash/
  garbage exit 2 in <=1.5s.
- Non-regular local subresources (FIFO/device/socket via href/src,
  @import, url()) are neutralized in the probe copy only, with a stderr
  warning naming them; the FIFO-stylesheet page now verifies in 1.3s.
- Remaining chained reads close via `_read_file`.
- SKILL.md documents the 75s deadline and the subresource warning.
- Found by the acceptance check: bare `design.py` with no command exited
  0 (silent success); it now prints help and exits 2 like an unknown
  command.

After (`round2_after.json`): 53/53, valid 27/27 (100%), 0 tracebacks,
0 hangs, 6/6 normal pages exit 0.

## Independent acceptance check (40 checks, fresh inputs)

`acceptance_check.py` -> `acceptance_result.json`: 40/40.
- C5 valid 100%: 19/19 valid inputs exit 0 (every command, Chinese
  system+persist multi-page, env anomalies, C locale with spoofed flag).
- C4 zero false alarms: 6/6 normal page variants exit 0.
- C1 no traceback: 8/8 user errors exit 1/2 with a message, no traceback.
- C2 no hangs: FIFO verify exit 2 immediately; sleeping chrome exit 2 at
  the 25s timeout; PYTHONINSPECT with open stdin exits 0 promptly.
- C3 determinism: search/system/verify identical across
  PYTHONHASHSEED 0/7/random.
- C6 zero silent wrong: known-bad page exit 1, nonsense search exit 1,
  `--json` parses with results, persisted files exist with the
  design-generation marker.

## Residual limits (not counted as passes)

- Interpreter-fatal env (`PYTHONHASHSEED=abc`, bogus `PYTHONHOME`) still
  kills a plain `python3 design.py` before wrapper code runs (exit 1,
  no traceback). The documented `python3 -I -X utf8` invocation ignores
  those variables and works; verified manually.
- Tests ran as root, so permission-denied paths (unreadable files,
  read-only dirs) could not be exercised faithfully.
- A legitimately slow chrome can now hit the 75s global deadline and
  exit 2 where six 25s runs might eventually have finished; that is the
  intended trade (bounded, honest could-not-check over a 2-minute hang).

## Verdict

ACCEPTANCE.md C: PASS on both attack corpora and the independent check —
valid inputs 37/37 + 27/27 + 19/19 (100%), zero tracebacks, zero hangs,
deterministic verdicts, zero false alarms on normal pages, zero silent
wrong results found. Verify categories unchanged.
