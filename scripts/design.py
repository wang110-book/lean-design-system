#!/usr/bin/env python3
"""Thin wrapper over vendored community design tooling. See UPSTREAM.md.

  design.py search "<query>" (--domain ux | --stack shadcn) [-n 3] [--json]
      BM25 search in ui-ux-pro-max data, read-only. Chinese query terms
      auto-translate via references/zh-keywords.json (translation
      shown on stderr), unmapped terms warn; English still searches best. Results capped at
      5, default 3 (2 for style, chart, landing), output capped at 6000
      chars. Domains: style color chart landing product ux typography
      icons gsap react web google-fonts.
  design.py system "<product> <industry> <keywords>" [-p Name]
                   [--persist --output-dir <existing project root> [--page <page>]...]
                   [--tokens dtcg|css|designmd] [--designmd] [--variance N] [--motion N] [--density N]
                   [--lang zh-Hans] [--force]
      Generate a design system, markdown. --page, --output-dir and --force
      require --persist, and --persist requires -p. With --persist the
      written files and any mixed-generation warning print.
      --tokens designmd prints a Google Labs DESIGN.md (YAML tokens plus
      rationale) instead of the system markdown; with --persist, or with
      --designmd --persist, it also writes DESIGN.md at the project root,
      refusing to overwrite an existing one unless --force (which backs
      it up first). Token exports (css, dtcg, designmd, persisted
      tokens.css/tokens.json) also carry the craft scale: one
      duration/easing, shadow elevation and radius token set (see
      references/craft-guide.md); expressive motion still comes from
      search --domain gsap (motion.csv; there is no motion domain).
  design.py registries [keyword] [--offline] [--refresh]
      Merged shadcn registry directory: six curated licence-checked
      libraries (marked *) plus the official directory from local
      cache/network (licence unknown). No keyword lists the curated
      six with counts; keyword search covers the full merged
      directory, capped at 20 shown. Offline/no cache falls back to
      the curated six.
  design.py reference <keyword> [offset]
      One matching section of references/quick-reference.md (craft
      keywords such as craft, micro-interactions, skeleton, 质感,
      骨架屏 extract references/craft-guide.md; persist keywords
      extract references/persist-guide.md), offset continues a
      truncated section.
  design.py review <plan.json|file.html> [--previous report.json] [--baseline report.json]
      Capture screenshots, run declared interactions, compare components
      and write evidence for AI repairs. See references/review-guide.md.
  design.py verify <file.html>
      Compliance report at 390/768/1280 px, not a beauty verdict.
      Hard failures (exit 1): axe serious/critical violations
      (contrast, labels, alt text), geometry smoke (overflow, touch
      targets under the WCAG 2.5.8 AA 24px minimum, text under
      12px, blank page, fixed bottom bar, focus indicator) and
      craft smoke (silent buttons, layout-property animation
      including transition:all with a layout hover change,
      infinite non-spinner animation, keyframe animation without
      a reduced-motion block disabling/shortening it; local CSS
      inlined and checked, remote CSS not). Advisory warnings
      (exit unchanged): axe moderate/minor, touch targets under
      the suggested 44px on narrow widths, motion over 500ms or
      linear with var()/calc() resolved, transition delay over
      300ms, partial hover/active coverage. Skeleton quality,
      empty/error completeness and optimistic update are
      interaction checks, not verified here. Exit 0 no hard
      failures, 1 hard issues, 2 could not check.
      Network blocked, CSP meta stripped in the probe copy. Only
      trust it on pages you generated, a hostile page can tamper
      with any probe.
  design.py screenshot <file.html> [out-dir]
      Render 390 and 1280 px PNGs beside the page (or in out-dir)
      with the same headless Chromium as verify, for the default
      screenshot self-review loop. Prints the two paths.
  design.py master <MASTER.md> [section]
      List MASTER sections, or print one section without reading it all.
  design.py validate
      Upstream data validator plus local reference checks, output capped.
  design.py report [--json] [--clear] [--all]
  design.py feedback <record|stats|clear> [options]
      Opt-in local feedback log (never uploads). Record with
      --query, --domain, --picked, --rating good|bad [--route] [--note].
  design.py search ... [--semantic] [--rerank]
      Optional offline semantic retrieval / cross-encoder reranking
      (uses local HuggingFace cache only; default stays stdlib BM25F).
      On-demand summary interface: notes recorded by recent runs
      in this directory tree (--all for every project).
      In-role prompts that affect the current decision (translation,
      recommendation, palette/verify advisories) print inline, one
      line each; boilerplate/summary notes are recorded only and
      pulled here on demand, or shown with --verbose
      (or DESIGN_VERBOSE=1).
"""
import sys, os
# Interpreter-env anomalies must not change the verdict: a PYTHONPATH (or
# user-site / script-dir) module named json.py/re.py/... would otherwise
# crash the wrapper at import time with a traceback, or silently shadow
# the stdlib. The wrapper needs only the stdlib plus upstream (inserted
# explicitly), so keep only stdlib-prefix and zip entries on sys.path.
_prefixes = {sys.prefix, sys.base_prefix, sys.exec_prefix, sys.base_exec_prefix}
sys.path = [_p for _p in sys.path if _p and (_p.endswith(".zip") or any(
    _p == _pre or _p.startswith(_pre.rstrip(os.sep) + os.sep)
    for _pre in _prefixes))]
import codecs, datetime, glob, hashlib, io, json, re, secrets, shlex, subprocess, tempfile, time, unicodedata
from pathlib import Path
# Do not pass interpreter-env hazards to child processes (upstream,
# multi-page persist chain): PYTHONPATH shadowing, PYTHONINSPECT REPL
# hangs and PYTHONWARNINGS=error tracebacks are not user intent here.
for _k in ("PYTHONPATH", "PYTHONHOME", "PYTHONINSPECT", "PYTHONSTARTUP",
           "PYTHONWARNINGS", "PYTHONBREAKPOINT"):
    os.environ.pop(_k, None)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def _load_shared():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "_shared", os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "_shared.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

_shared = _load_shared()

def _read_file(path, mode="r", limit=-1, **kw):
    """Read a whole file (or limit chars/bytes) and close it: a chained
    open(...).read() leaks the fd until GC and, under
    PYTHONWARNINGS=error, prints a ResourceWarning traceback on an
    otherwise successful run."""
    with open(path, mode, **kw) as _f:
        return _f.read(limit)
UPSTREAM = os.path.join(ROOT, "upstream", "ui-ux-pro-max", "scripts")
CJK = re.compile(r"[一-鿿]")
NEGATION = re.compile(r"\b(not|never|avoid|without)\b|\bno\s", re.I)
DOMAINS = _shared.DOMAINS
STACKS = _shared.STACKS

def safe_slug(name):
    name = unicodedata.normalize("NFC", str(name).lower())
    kept = "".join(c if c.isalnum() or c in "_-" or
                   unicodedata.category(c).startswith("M") else "-" for c in name)
    slug = re.sub(r"-+", "-", kept).strip("-")
    raw = slug.encode("utf-8")
    if len(raw) > 80:
        digest = hashlib.sha1(raw).hexdigest()[:8]
        slug = f"{raw[:71].decode('utf-8', 'ignore').rstrip('-')}-{digest}"
    return slug or "default"

if sys.getfilesystemencoding() == "ascii" and not (
        os.environ.get("_DESIGN_UTF8_REEXEC") == "1" and sys.flags.utf8_mode):
    # A leaked/spoofed _DESIGN_UTF8_REEXEC=1 with utf8 mode off must not
    # suppress the re-exec: under an ascii filesystem encoding, Chinese
    # arguments and chrome output otherwise crash with a traceback.
    # -I ignores PYTHON* env (so PYTHONUTF8 alone would not take), hence
    # -X utf8; the flag+utf8_mode check above prevents a re-exec loop.
    _env = dict(os.environ, PYTHONUTF8="1", _DESIGN_UTF8_REEXEC="1")
    try:
        os.execve(sys.executable.encode(),
                  [sys.executable.encode(), b"-I", b"-X", b"utf8"] +
                  [a.encode("utf-8", "surrogateescape") for a in sys.argv], _env)
    except OSError:
        pass  # explicit utf-8 encodings below carry the degraded path
sys.argv = [a.encode("utf-8", "surrogateescape").decode("utf-8", "replace")
            if any(0xD800 <= ord(c) <= 0xDFFF for c in a) else a
            for a in sys.argv]
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
# Reserve any standard fd closed before startup (>&-, 2>&-, <&-)
# with /dev/null, so a lock file, journal or pipe cannot reuse
# fd 0/1/2 and then be clobbered by a child's stdio redirect
# (a multi-page persist chain passes its lock fd by number).
for _fd, _mode in ((0, os.O_RDONLY), (1, os.O_WRONLY),
                   (2, os.O_WRONLY)):
    try:
        os.fstat(_fd)
    except OSError:
        try:
            _null_fd = os.open(os.devnull, _mode)
            if _null_fd != _fd:
                os.dup2(_null_fd, _fd)
                os.close(_null_fd)
        except OSError:
            pass

def lang_key(lang, query="", project=""):
    """Fingerprint key: the CJK script upstream will select, resolved with
    upstream's own locale code so the equivalence classes cannot drift."""
    try:
        sys.path.insert(0, UPSTREAM)
        from design_system import resolve_preview_locale, _chinese_script
        preview_lang, _ = resolve_preview_locale(query, lang=lang or None)
        if not (lang and str(lang).strip()) and preview_lang == "en" and project:
            preview_lang, _ = resolve_preview_locale(project)
        return _chinese_script(preview_lang) or ""
    except Exception:
        return (lang or "").lower()
    finally:
        sys.path.pop(0)

# U+2028/U+2029 are line boundaries to splitlines() and many readers,
# so a path or echoed query containing one forges a following output
# line (e.g. a fake 'written:' line) even though it is not \n.
# U+061C/U+200E/U+200F are bidi marks in the same family as the
# 202A-202E/2066-2069 overrides already handled. All five are escaped
# by disp(), stripped by the capped stream, and rejected by
# check_text() in user-supplied query/project/page/keyword text.
_FORGE_ORDS = _shared.FORGE_ORDS
# Every character splitlines() treats as a boundary besides \n/\r:
# escaping these in upstream output before splitlines() stops an
# echoed query/path from becoming a real newline mid-line.
_SPLITLINE_FORGE_RE = re.compile(
    r"[\x0b\x0c\x1c-\x1e\x85\u061c\u200e\u200f\u2028\u2029]")

def _esc_splitlines(s):
    return _SPLITLINE_FORGE_RE.sub(
        lambda m: f"\\u{ord(m.group()):04x}", s)

class _CappedStream:
    """Hard cap per stream so deep paths / long lists cannot blow the
    token budget. Truncation is announced inside the cap."""
    LIMIT = 6000
    NOTE = "\n[output truncated at 6000 chars]\n"
    def __init__(self, raw):
        self._raw = raw
        self._used = 0
        self._cut = False
        # A stream closed before startup (>&- / 2>&-) arrives as None:
        # the caller discarded that output on purpose, so writes are
        # dropped and the work still completes. A write that fails
        # (ENOSPC on /dev/full, EPIPE) is different: record it, never
        # raise into the caller (a persist must finish finalising,
        # not die half-written with a traceback), and let the exit
        # wrapper turn a stdout failure into exit 2.
        self._closed = raw is None
        self.error = None
        self.encoding = getattr(raw, "encoding", "utf-8")
    def _raw_write(self, s):
        if self._closed or self.error is not None:
            return
        try:
            self._raw.write(s)
        except Exception as e:
            self.error = e
    def write(self, s):
        if not isinstance(s, str):
            s = str(s)
        # Backstop: no terminal escape/control/bidi sequence from a
        # path, file or upstream output reaches the reader's terminal.
        # Tab and newline are structural and kept; path-bearing lines
        # additionally escape newlines via disp() at the print site.
        s = _shared.strip_controls(s)
        if self._cut:
            return len(s)
        room = self.LIMIT - len(self.NOTE) - self._used
        if len(s) <= room:
            self._raw_write(s)
            self._used += len(s)
        else:
            if room > 0:
                self._raw_write(s[:room])
            self._raw_write(self.NOTE)
            self._used = self.LIMIT
            self._cut = True
        return len(s)
    def flush(self):
        if self._closed or self.error is not None:
            return
        try:
            self._raw.flush()
        except Exception as e:
            self.error = e
    def isatty(self):
        return getattr(self._raw, "isatty", lambda: False)()
    def reconfigure(self, **kw):
        if self._closed:
            return None
        return self._raw.reconfigure(**kw)
    def probe_writable(self):
        """None if a zero-length write succeeds (or the stream was
        closed on purpose), else the OSError. A zero-length write to
        /dev/full still fails ENOSPC, so this detects an unwritable
        stdout before a persist writes anything."""
        if self._closed:
            return None
        if self.error is not None:
            return self.error
        if isinstance(self._raw, io.StringIO):
            # The enclosing command already checked the real output fd.
            return None if not self._raw.closed else ValueError("closed buffer")
        try:
            os.write(self._raw.fileno(), b"")
        except Exception as e:
            return e
        return None

sys.stdout = _CappedStream(sys.stdout)
sys.stderr = _CappedStream(sys.stderr)

def disp(s):
    """Escape control/bidi characters for display (see _shared)."""
    return _shared.escape_text(s)

PYTHON_CMD = "python -I -X utf8" if os.name == "nt" else "python3 -I -X utf8"


def shell_arg(s):
    """One shell word for a printed continuation command, usable as
    printed. Ordinary text is shlex-quoted. Text disp() would escape
    (newline, ESC, U+2028, bidi marks, ...) cannot go in plain quotes
    without raw controls reaching the terminal or forging a line, and
    the disp()-escaped form names a file that does not exist, so use
    bash/zsh ANSI-C quoting ($'...\\n...\\u2028...'), which the shell
    decodes back to the exact argument on one printed line."""
    s = str(s)
    if os.name == "nt":
        return "'" + disp(s).replace("'", "''") + "'"
    if disp(s) == s:
        return shlex.quote(s)
    out = []
    for c in s:
        o = ord(c)
        if c == "\\":
            out.append("\\\\")
        elif c == "'":
            out.append("\\'")
        elif c == "\n":
            out.append("\\n")
        elif c == "\r":
            out.append("\\r")
        elif c == "\t":
            out.append("\\t")
        elif o < 32 or 0x7f <= o <= 0x9f or o in _FORGE_ORDS \
                or 0x202a <= o <= 0x202e or 0x2066 <= o <= 0x2069 \
                or o == 0xfeff:
            out.append(f"\\x{o:02x}" if o <= 0x7f else f"\\u{o:04x}")
        else:
            out.append(c)
    return "$'" + "".join(out) + "'"

VERBOSE = os.environ.get("DESIGN_VERBOSE") == "1"
_NOTES = []
_REPORT_CMD = []

def warn(msg):
    """Blocking/disaster/accessibility message: always shown."""
    print(disp(msg), file=sys.stderr)

def note(msg):
    """Summary/boilerplate note: recorded for `design.py report`,
    printed only with --verbose. Not for in-role prompts."""
    _NOTES.append(disp(str(msg))[:500])
    if VERBOSE:
        print(disp(msg), file=sys.stderr)

_TIPS_SEEN = set()
_TIP_BUFFER = None
def tip(msg):
    """In-role timely prompt: affects the current design decision, so
    it prints inline at the moment it matters, one line, once per run,
    and is also recorded for `report`. Silent out of role is the
    caller's job: only call this inside a design task."""
    text = disp(str(msg))
    if text in _TIPS_SEEN:
        return
    _TIPS_SEEN.add(text)
    _NOTES.append(text[:500])
    if _TIP_BUFFER is not None:
        _TIP_BUFFER.append(text)
    else:
        print(text, file=sys.stderr)

def _flush_tips():
    global _TIP_BUFFER
    buf, _TIP_BUFFER = _TIP_BUFFER, None
    for text in buf or []:
        print(text, file=sys.stderr)

def _drop_buffered_tips():
    """Discard buffered tips without printing (already recorded in
    _NOTES for report). Returns how many were dropped. Used when a
    persist leaves MASTER unchanged: the palette/recommendation
    prompts were shown at first generation and repeating them on
    every page-override add is long-session noise."""
    global _TIP_BUFFER
    buf, _TIP_BUFFER = _TIP_BUFFER, None
    return len(buf or [])

def _report_log_path():
    try:
        return _shared.user_cache_dir() / "report-log.jsonl"
    except Exception:
        return None

def _flush_report_log():
    if not _NOTES or not _REPORT_CMD:
        return
    path = _report_log_path()
    if path is None:
        return
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        rec = {"ts": datetime.datetime.now().isoformat(timespec="seconds"),
               "cmd": _REPORT_CMD[0], "cwd": os.getcwd(),
               "notes": _NOTES[-20:]}
        lines = []
        if path.is_file():
            lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()[-49:]
        lines.append(json.dumps(rec, ensure_ascii=False))
        tmp = path.with_suffix(".tmp")
        tmp.write_text("\n".join(lines) + "\n", encoding="utf-8")
        os.replace(tmp, path)
    except Exception:
        pass  # reporting must never break the actual command

import atexit as _atexit
_atexit.register(_flush_report_log)

def cmd_feedback(args):
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "feedback", os.path.join(ROOT, "scripts", "feedback.py"))
    fb = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fb)
    if not args or args[0] not in ("record", "stats", "clear"):
        fail("usage: design.py feedback <record|stats|clear> [options]")
    sub = args[0]
    if sub == "stats":
        if len(args) != 1:
            fail("usage: design.py feedback stats")
        print(json.dumps(fb.feedback_stats(), ensure_ascii=False, indent=2))
        return
    if sub == "clear":
        if len(args) != 1:
            fail("usage: design.py feedback clear")
        removed = fb.clear_feedback()
        print("feedback cleared" if removed else "no feedback file present")
        return
    opts, pos = parse_args(args[1:], {
        "query": ["--query"], "domain": ["--domain", "-d"],
        "picked": ["--picked"], "rating": ["--rating"],
        "route": ["--route"], "note": ["--note"],
    }, {})
    if pos:
        fail("usage: design.py feedback record --query <q> --domain <d> --picked <item> --rating good|bad [--route <r>] [--note <n>]")
    try:
        entry = fb.record_feedback(
            opts.get("query", ""),
            opts.get("domain", ""),
            opts.get("picked", ""),
            opts.get("rating", ""),
            route=opts.get("route"),
            note=opts.get("note"),
        )
    except ValueError as exc:
        fail(str(exc))
    print(json.dumps(entry, ensure_ascii=False))


def cmd_report(args):
    """On-demand report: advisory notes from recent runs, pulled
    only when asked. --json machine-readable, --clear empties."""
    if any(a not in ("--json", "--clear", "--all") for a in args):
        fail("usage: design.py report [--json] [--clear] [--all]")
    path = _report_log_path()
    if "--clear" in args:
        try:
            if path and path.is_file():
                path.unlink()
        except OSError as exc:
            fail(f"could not clear report log: {exc}")
        print("report log cleared")
        return
    records = []
    if path and path.is_file():
        for ln in path.read_text(encoding="utf-8", errors="ignore").splitlines():
            try:
                records.append(json.loads(ln))
            except ValueError:
                pass
    if "--all" not in args:
        _cwd = os.getcwd()
        # Exact dir or runs from a subdirectory of it. Ancestor
        # records must not leak in: a run from $HOME otherwise
        # appears in every project's report (long-session sim).
        records = [r for r in records
                   if r.get("cwd") and (_cwd == r["cwd"] or
                   r["cwd"].startswith(_cwd + os.sep))]
    if "--json" in args:
        print(json.dumps(records[-10:], ensure_ascii=False))
        return
    if not records:
        print("no advisory notes recorded for this directory "
              "(report --all shows every project)")
        return
    _counts = {}
    _order = []
    for rec in records[-10:]:
        for n in rec.get("notes", []):
            if n not in _counts:
                _order.append((rec, n))
            _counts[n] = _counts.get(n, 0) + 1
    _last_cmd = None
    for rec, n in _order:
        _head = f"{rec.get('ts','')} {rec.get('cmd','')}"
        if _head != _last_cmd:
            print(_head)
            _last_cmd = _head
        print(f"  {disp(n)}" + (f" (x{_counts[n]})" if _counts[n] > 1 else ""))

def fail(msg):
    print(disp(msg), file=sys.stderr)
    sys.exit(2)

def trunc_mid(s, cap=120):
    s = disp(s)
    if len(s) <= cap:
        return s
    keep = (cap - 3) // 2
    return s[:keep] + "..." + s[-(cap - 3 - keep):]

def _read_regular(path, cap):
    """Bounded read of a regular file only, returning (bytes, fstat).

    Page- and persist-tree-controlled paths can name a FIFO, a device
    such as /dev/zero, or a huge file: a plain open().read() blocks
    forever on the FIFO, never reaches EOF on the device, and loads
    the huge file whole. O_NONBLOCK keeps the open itself from
    blocking, the fstat rejects non-regular files, and at most cap
    bytes are read. Raises OSError for non-regular/unreadable paths.
    """
    import stat as _stat
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NONBLOCK", 0))
    try:
        st = os.fstat(fd)
        if not _stat.S_ISREG(st.st_mode):
            raise OSError(f"not a regular file: {path}")
        chunks, remaining = [], cap
        while remaining > 0:
            chunk = os.read(fd, min(65536, remaining))
            if not chunk:
                break
            chunks.append(chunk)
            remaining -= len(chunk)
        return b"".join(chunks), st
    finally:
        os.close(fd)

def read_full(path, cap=10 * 1024 * 1024):
    """Whole file (markers may be buried anywhere), bounded for safety.
    A marker past the 10MB cap is not seen; that is a documented limit.
    Non-regular files (FIFO/device) raise OSError instead of hanging."""
    return _read_regular(path, cap)[0].decode("utf-8", "ignore")

def _read_for_rewrite(path, cap=32 * 1024 * 1024):
    """Full text of a file about to be rewritten in place, or None when
    it is too large or not a regular file. Rewriting a capped prefix
    would silently truncate the tail, so callers must skip the
    rewrite (and warn) on None instead."""
    try:
        data, st = _read_regular(path, cap + 1)
    except OSError:
        return None
    if len(data) > cap or st.st_size > cap:
        return None
    return data.decode("utf-8", "ignore")

# A generation marker counts only in the exact comment form the wrapper
# writes, alone on its line: <!-- design-generation: <fp> --> in markdown,
# /* design-generation: <fp> */ in tokens.css. A quoted mention such as
# "Example marker: design-generation: 0123..." in a hand note is not one.
MARKER_RE = re.compile(
    r"(?m)^(?:<!--|/\*) design-generation: ([0-9a-f]{16}) (?:-->|\*/)"
    r"[ \t]*\r?$")

def atomic_write_text(path, text):
    """Atomic LF text write with Windows replace retry (see _shared)."""
    _shared.atomic_write_text(path, text)

def _windows_process_tree():
    """Bind this CLI and its descendants to a private, non-inheritable job.

    On cancellation (including a timeout in the MCP parent), a surviving
    generator must not write after the OS releases the persist lock.
    """
    import ctypes as ct
    from ctypes import wintypes as wt

    class BasicLimits(ct.Structure):
        _fields_ = [
            ("per_process", ct.c_int64), ("per_job", ct.c_int64),
            ("flags", wt.DWORD), ("min_ws", ct.c_size_t), ("max_ws", ct.c_size_t),
            ("active", wt.DWORD), ("affinity", ct.c_size_t),
            ("priority", wt.DWORD), ("scheduling", wt.DWORD),
        ]

    class ExtendedLimits(ct.Structure):
        _fields_ = [("basic", BasicLimits), ("io", ct.c_uint64 * 6),
                    ("memory", ct.c_size_t * 4)]

    job = None
    kernel = None
    try:
        kernel = ct.WinDLL("kernel32", use_last_error=True)
        create = kernel.CreateJobObjectW
        create.argtypes, create.restype = [ct.c_void_p, wt.LPCWSTR], wt.HANDLE
        configure = kernel.SetInformationJobObject
        configure.argtypes = [wt.HANDLE, ct.c_int, ct.c_void_p, wt.DWORD]
        assign = kernel.AssignProcessToJobObject
        assign.argtypes = [wt.HANDLE, wt.HANDLE]
        job = create(None, None)
        limits = ExtendedLimits()
        limits.basic.flags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        # Keep this handle open until OS process teardown. The
        # pseudo-handle -1 names this wrapper, never its parent.
        if not job or not configure(job, 9, ct.byref(limits),
                                    ct.sizeof(limits)) \
                or not assign(job, -1):
            raise ct.WinError(ct.get_last_error())
    except Exception as exc:
        # Already in a job that forbids nesting, or a restricted
        # host: degrade to no process-tree binding instead of
        # failing every command. Cancellation may then leave a
        # child running; the persist journal still blocks reuse.
        if job:
            try:
                kernel.CloseHandle(job)
            except Exception:
                pass
        warn(f"warning: Windows job object unavailable ({exc}); "
             "continuing without process-tree isolation")


def _pdeath_preexec():
    try:
        import ctypes, signal as _sig
        ctypes.CDLL("libc.so.6").prctl(1, _sig.SIGKILL)
    except Exception:
        pass

def parse_args(args, value_flags, bool_flags):
    """Whitelist parser handling --flag=value and -n5 forms."""
    out, pos, i = {}, [], 0
    aliases = {}
    for canon, names in value_flags.items():
        for n in names:
            aliases[n] = canon
    bools = {}
    for canon, names in bool_flags.items():
        for n in names:
            bools[n] = canon
    while i < len(args):
        a = args[i]
        if a == "--":
            pos.extend(args[i + 1:])
            break
        if a in ("--help", "-h") and len(args) == 1:
            print(__doc__)
            sys.exit(0)
        name, eq, val = a.partition("=")
        if name in aliases:
            canon = aliases[name]
            if canon in out:
                fail(f"duplicate flag {name}")
            if eq:
                out[canon] = val
            elif i + 1 < len(args):
                i += 1
                out[canon] = args[i]
            else:
                fail(f"flag {name} needs a value")
        elif name in bools and not eq:
            if bools[name] in out:
                fail(f"duplicate flag {name}")
            out[bools[name]] = True
        elif re.fullmatch(r"-[a-zA-Z].+", a) and a[:2] in aliases:
            canon = aliases[a[:2]]
            if canon in out:
                fail(f"duplicate flag {a[:2]}")
            out[canon] = a[2:]
        elif a.startswith("-") and a != "-":
            fail(f"flag not allowed through wrapper: {a}. See design.py --help")
        else:
            pos.append(a)
        i += 1
    return out, pos

def _is_link(path):
    # Junctions can redirect a whole design-system tree on Windows.
    if os.path.islink(path):
        return True
    if os.name == "nt":
        import stat
        try:
            return os.lstat(path).st_reparse_tag == stat.IO_REPARSE_TAG_MOUNT_POINT
        except FileNotFoundError:
            return False
    return False


def _within_root(path, root):
    return _shared.within_root(path, root)


def _in_pages_dir(path):
    parts = Path(path).parts
    return "pages" in parts[:-1]


def _persist_root_problem(root):
    """Write boundary for --output-dir: never the filesystem root, a
    system tree, the home directory itself, a credential directory,
    or this skill's own tree. Project subdirectories under home are
    fine. Returns a refusal message or None."""
    blocked_dirs = _shared.write_block_dirs(ROOT)
    exact = _shared.write_block_exact()
    if os.path.dirname(root) == root or any(
            os.path.normcase(root) == os.path.normcase(os.path.abspath(d))
            for d in exact) or _shared.under_any(root, blocked_dirs):
        return (f"--output-dir {root} is a system, home, credential "
                "or skill directory, refusing to persist there; "
                "pass a project subdirectory. Nothing was written.")
    return None

def check_text(value, what, cap=500):
    if len(value) > cap:
        fail(f"{what} too long, cap {cap} characters")
    if any(ord(c) < 32 or 0x7f <= ord(c) <= 0x9f
           or ord(c) in _FORGE_ORDS
           or 0x202a <= ord(c) <= 0x202e
           or 0x2066 <= ord(c) <= 0x2069 or ord(c) == 0xfeff for c in value):
        fail(f"{what} contains control characters")

# zh-keywords entry rules, shared by runtime filtering and validate:
# keys are pure Chinese (1-12 chars, no flag/control/space poisoning),
# values are 1-4 plain lowercase English words, at most 32 chars, no
# negation (BM25 would search for the excluded thing) and no hyphen,
# so a value can never become a flag-shaped token downstream.
ZH_KEY_RE = re.compile(r"[一-鿿]{1,12}")
ZH_VALUE_RE = re.compile(r"[a-z0-9]+( [a-z0-9]+){0,3}")
ZH_NEGATION = {"not", "no", "never", "avoid", "without", "none"}

def _zh_entry_problem(k, v):
    if not isinstance(k, str) or not ZH_KEY_RE.fullmatch(k):
        return "key is not pure Chinese (1-12 CJK chars)"
    if not isinstance(v, str) or not v.strip():
        return "value is not a non-empty string"
    if len(v) > 32:
        return f"value is {len(v)} chars, cap 32"
    if len(v.split()) > 4:
        return f"value has {len(v.split())} words, cap 4"
    if not ZH_VALUE_RE.fullmatch(v):
        return "value is not plain lowercase English words"
    if ZH_NEGATION & set(v.split()):
        return "value contains a negation word"
    return None

def _zh_parse(raw):
    """Parse zh-keywords.json text, detecting duplicate keys (plain
    json.loads silently keeps the last). Returns (data, duplicates)."""
    duplicates = []
    def hook(pairs):
        obj = {}
        for k, v in pairs:
            if k in obj:
                duplicates.append(k)
            obj[k] = v
        return obj
    return json.loads(raw, object_pairs_hook=hook), duplicates

_ZH_MAP = None
def _zh_map():
    global _ZH_MAP
    if _ZH_MAP is None:
        try:
            data, duplicates = _zh_parse(_read_file(
                os.path.join(ROOT, "references", "zh-keywords.json"),
                encoding="utf-8"))
            kw = data.get("keywords") if isinstance(data, dict) else None
            if not isinstance(kw, dict):
                raise ValueError("keywords is not an object")
            _ZH_MAP = {}
            dropped = 0
            for k, v in kw.items():
                if _zh_entry_problem(k, v) is None:
                    _ZH_MAP[k] = v
                else:
                    dropped += 1
            if duplicates:
                note("warning: references/zh-keywords.json has duplicate "
                     f"keys {sorted(set(duplicates))[:5]}, run validate; "
                     "the last value wins")
            if dropped:
                note(f"warning: {dropped} invalid zh-keywords entries "
                     "ignored, run validate to see them")
        except Exception as e:
            _ZH_MAP = {}
            warn(f"warning: references/zh-keywords.json is unreadable "
                 f"or corrupt ({trunc_mid(e, 80)}), Chinese translation "
                 "is unavailable; translate the query to English "
                 "yourself and run validate")
    return _ZH_MAP

def translate_query(query):
    """Cross-lingual lookup: upstream corpus is English BM25, so Chinese
    query terms are mapped through references/zh-keywords.json (longest
    match first). Translation is announced on stderr, never silent.
    Unmapped Chinese stays in the query with a warning so the agent can
    translate it itself. Pure-English queries pass through unchanged."""
    if not CJK.search(query):
        return query
    # Chinese users type fullwidth punctuation; upstream BM25 treats a
    # punctuated run as one token and returns nothing, so punctuation
    # becomes a separator here. Stopwords carry no search intent and
    # would otherwise trip the unmapped-Chinese warning.
    query = "".join(" " if unicodedata.category(c).startswith("P") else c
                    for c in query)
    stop = {"的", "和", "与", "及", "或", "如何", "什么", "怎么", "怎样",
            "请问", "一下", "一个", "这个", "那个", "了", "吗", "呢", "吧"}
    table = _zh_map()
    maxlen = max((len(k) for k in table), default=0)
    # Segment by dynamic programming, not greedy longest match:
    # greedy turns 数据表格 into 数据表+格 (table + unmapped 格),
    # while 数据+表格 covers every character. Minimise unmapped
    # CJK chars first, then maximise covered chars, then prefer
    # fewer (longer) segments. Query is capped at 500 chars and
    # keys at 12, so this is trivially cheap.
    n = len(query)
    # best[i] = (unmapped_cjk, -covered, segments) for query[i:]
    best = [None] * (n + 1)
    choice = [None] * (n + 1)
    best[n] = (0, 0, 0)
    for i in range(n - 1, -1, -1):
        options = []
        for length in range(1, min(max(maxlen, 2), n - i) + 1):
            cand = query[i:i + length]
            if cand in table or cand in stop:
                rest = best[i + length]
                options.append(((rest[0], rest[1] - length,
                                 rest[2] + 1), cand))
        rest = best[i + 1]
        options.append(((rest[0] + (1 if CJK.match(query[i]) else 0),
                         rest[1], rest[2] + 1), query[i]))
        best[i], choice[i] = min(options, key=lambda o: o[0])
    out, hits, i = [], 0, 0
    while i < n:
        cand = choice[i]
        if cand in table:
            out.append(" " + table[cand] + " ")
            hits += 1
        elif cand in stop:
            out.append(" ")
        else:
            out.append(cand)
        i += len(cand)
    translated = re.sub(r"\s+", " ", "".join(out)).strip()
    if hits:
        tip(f"translated query: {translated}")
    if CJK.search(translated):
        _unmapped = list(dict.fromkeys(
            re.findall(r"[\u4e00-\u9fff]+", translated)))[:8]
        tip("warning: unmapped Chinese terms: " + " ".join(_unmapped) +
            " — translate just these to English and retry, upstream "
            "data is English BM25, results may be degraded.")
    return translated

def warnings(query):
    _bare = "".join(c for c in query
                    if not unicodedata.category(c).startswith("P"))
    if re.search(r"[\u0400-\u04FF\u0600-\u06FF\u0750-\u077F\u3040-\u30FF\uFF01-\uFF5E\uAC00-\uD7AF\u0590-\u05FF\u0370-\u03FF\u0E00-\u0E7F\u0900-\u097F\u0980-\u09FF\u0B80-\u0BFF\u10A0-\u10FF\u0530-\u058F\u1200-\u137F\u0F00-\u0FFF\u1000-\u109F\u1780-\u17FF\u0E80-\u0EFF\u0D80-\u0DFF\u0D00-\u0D7F\u0C00-\u0C7F\u0C80-\u0CFF\u0A80-\u0AFF\u0A00-\u0A7F\u0B00-\u0B7F]", _bare):
        tip("warning: query is not English, upstream data is English BM25. "
              "Translate intent to English terms, results may be degraded.")
    _words = set(re.findall(r"[a-zà-ÿ]+", query.lower()))
    _non_en = {"le","la","les","des","une","pour","avec","dans","sur",
               "der","die","das","und","für","mit","ein","eine",
               "el","los","las","una","para","con","por",
               "il","lo","gli","per","che","della"}
    # Strong markers: words that are not English at all (incl. accented
    # forms), so one hit is enough; weak function words still need two,
    # keeping clean English at zero false positives.
    _strong = {"tableau","connexion","utilisateurs","utilisateur","boutique",
               "musique","lecteur","accueil","panier","commande","paramètres",
               "réservation","hôtel","ligne","bord","analytique","inscription",
               "mot","passe","recherche","produits","clients","facture",
               "anmeldung","benutzer","suche","warenkorb","einstellungen",
               "übersicht","inicio","sesión","usuarios","búsqueda","carrito",
               "ajustes","accedi","utenti","cerca","carrello","impostazioni",
               "entrar","usuários","pesquisa","carrinho","configurações"}
    if len(_words & _non_en) >= 2 or _words & _strong:
        tip("warning: query looks non-English, upstream data is English "
            "BM25. Translate intent to English terms, results may be degraded.")
    query = translate_query(query)
    if not any(c.isalnum() for c in query):
        fail("query has no searchable terms (only stopwords or "
             "punctuation), pass concrete English or Chinese "
             "design keywords")
    if NEGATION.search(re.sub(r"\bno (results|data|items|matches)\b", "", query, flags=re.I)):
        tip("warning: BM25 ignores negation, results may be the opposite of "
              "what you excluded. Query for what you want instead.")
    return query

# Colour math lives in _shared.py (pure, shared with the palette
# collision check); keep the local name for existing callers.
_contrast = _shared.contrast_ratio

def system_warnings(out, query):
    """Short stderr warnings for generated palettes and patterns.

    Designated On-* pairings from the generator usually pass; the
    failures seen in practice are white text assumed on Accent/Primary
    whose On-* token is dark, faint Border tokens, and marketing
    patterns returned for tool/app queries. Thresholds calibrated on
    20 sampled generations: Border/Background under 1.25 is barely
    visible, white-on-Accent under 4.5 fails WCAG AA text.
    """
    pal = {}
    for role, hexv in re.findall(r"\| ([^|]+?) \| `#([0-9a-fA-F]{6})`", out):
        pal.setdefault(role.strip(), hexv.upper())
    for var, hexv in re.findall(
            r"--color-([a-z-]+):\s*#([0-9a-fA-F]{6})", out):
        pal.setdefault(var.replace("-", " ").title()
                       .replace("Cta", "CTA"), hexv.upper())
    # DTCG JSON ("accent": {"$value": "#..."}) and DESIGN.md YAML
    # (accent: "#...") palettes, so token exports warn like markdown.
    for var, hexv in re.findall(
            r'"([a-z][a-z-]*)":\s*\{\s*"\$value":\s*"#([0-9a-fA-F]{6})"',
            out):
        pal.setdefault(var.replace("-", " ").title(), hexv.upper())
    for var, hexv in re.findall(
            r"(?m)^  ([a-z][a-z-]*): \"#([0-9a-fA-F]{6})\"", out):
        pal.setdefault(var.replace("-", " ").title(), hexv.upper())
    def get(*names):
        for n in names:
            if n in pal:
                return pal[n]
        return None
    def _darken_to(hexv, bg, target):
        # Replacement token, not just advice: darken until the
        # contrast target is met (bounded, hue preserved).
        rgb = [int(hexv[i:i + 2], 16) for i in (0, 2, 4)]
        for _ in range(60):
            cand = "".join(f"{c:02X}" for c in rgb)
            if _contrast(cand, bg) >= target:
                return cand
            rgb = [max(0, int(c * 0.92)) for c in rgb]
        return "".join(f"{c:02X}" for c in rgb)
    pairs = [("Foreground", "Background"), ("Card Foreground", "Card"),
             ("Muted Foreground", "Background"),
             ("On Primary", "Primary"), ("On Secondary", "Secondary"),
             ("On Accent/CTA", "Accent/CTA"),
             ("On Accent", "Accent"), ("On Destructive", "Destructive")]
    for fg_name, bg_name in pairs:
        fg, bg = get(fg_name), get(bg_name)
        if fg and bg and _contrast(fg, bg) < 4.5:
            tip(f"warning: {fg_name} #{fg} on {bg_name} #{bg} contrast "
                 f"{_contrast(fg, bg):.1f}:1 is below 4.5:1, darken "
                 f"{bg_name} or pick a stronger foreground before use.")
    # Report every failing white-on surface, not just the first;
    # Accent/CTA and Accent are the same token in some formats, so
    # dedupe identical (surface colour, on colour) pairs.
    _white_seen = set()
    for bg_name, on_name in (("Accent/CTA", "On Accent/CTA"),
                             ("Accent", "On Accent"),
                             ("Primary", "On Primary")):
        bg, on = get(bg_name), get(on_name)
        if bg and on and on != "FFFFFF" \
                and _contrast("FFFFFF", bg) < 4.5 \
                and (bg, on) not in _white_seen:
            _white_seen.add((bg, on))
            tip(f"warning: white text on {bg_name} #{bg} contrast "
                 f"{_contrast('FFFFFF', bg):.1f}:1 is below 4.5:1, use "
                 f"{on_name} #{on} on it, or darken {bg_name} to "
                 f"#{_darken_to(bg, 'FFFFFF', 4.5)} for white text.")
    border = get("Border")
    if border:
        faint = []
        for name in ("Background", "Card"):
            hexv = get(name)
            if hexv and _contrast(border, hexv) < 1.25 \
                    and hexv not in [h for _, h in faint]:
                faint.append((name, hexv))
        if faint:
            surfaces = " and ".join(
                f"{name} #{hexv} ({_contrast(border, hexv):.2f}:1)"
                for name, hexv in faint)
            # Replacement moves away from the surface: darken on
            # light surfaces, lighten on dark ones (darkening a
            # border on a dark card makes it vanish, not appear).
            _surf = faint[0][1]
            if _contrast(_surf, "000000") < _contrast(_surf, "FFFFFF"):
                _rgb = [int(border[i:i + 2], 16) for i in (0, 2, 4)]
                for _ in range(60):
                    _rep = "".join(f"{c:02X}" for c in _rgb)
                    if _contrast(_rep, _surf) >= 1.6:
                        break
                    _rgb = [min(255, int(c + (255 - c) * 0.12) + 1)
                            for c in _rgb]
            else:
                _rep = _darken_to(border, _surf, 1.6)
            tip(f"warning: Border #{border} on {surfaces} contrast "
                 f"is barely visible, use #{_rep} for input and card "
                 "edges instead.")
    _fg, _bg = get("Foreground"), get("Background")
    if _fg and _bg:
        _r, _g, _b = (int(_fg[i:i + 2], 16) / 255 for i in (0, 2, 4))
        # Chroma (max-min channel spread), not HSL saturation:
        # HSL sat explodes near white/black, flagging near-neutral
        # slate-900 #0F172A and off-white #F8FAFC as "saturated"
        # (19/28 sampled palettes warned, most false). Chroma
        # >0.16 keeps genuinely coloured text (#450A0A, #164E63).
        _chroma = max(_r, _g, _b) - min(_r, _g, _b)
        if _chroma > 0.16 and _contrast(_fg, _bg) >= 4.5:
            tip(f"warning: Foreground #{_fg} is saturated, body text "
                "will read coloured; keep text near-neutral (e.g. "
                "#1F2430 on light, #ECEEF2 on dark) and reserve the "
                "hue for headings/accents.")
    # Dual-primary guardrail (landing lesson 2026-12-26): a saturated
    # Primary plus a saturated Accent in a distant hue reads as two
    # competing brand colours on marketing pages. Upstream palettes
    # that work keep one accent on a neutral base (near-black primary
    # plus gold, grey plus blue). Warn, never block: data-viz and
    # playful brands may intend it.
    prim, acc = get("Primary"), get("Accent/CTA", "Accent")
    if prim and acc:
        ph, ps, pl = _shared.hsl_of(prim)
        ah, asat, al = _shared.hsl_of(acc)
        dist = _shared.hue_distance(ph, ah)
        if ps > 0.45 and asat > 0.45 and dist > 60:
            _app = re.search(r"\b(dashboard|admin|portal|internal|tool|chat|"
                             r"settings|crm|console|workspace|management|inbox|"
                             r"editor|app|application|platform|erp|saas|panel|"
                             r"backoffice|operations|workflow|inventory|billing)\b|后台|仪表盘|控制台|工作台|管理系统|管理平台",
                             query, re.I)
            _mkt = re.search(r"\b(landing|homepage|website|marketing|pricing|"
                             r"waitlist|hero|showcase|conversion|signup|"
                             r"newsletter|campaign|promotion)\b|落地页|官网|营销页|宣传页", query, re.I)
            # App queries record this as a note only (prompt-matrix
            # calibrated guardrail: dashboard blue/orange is a
            # working convention, tipping it every generation is
            # noise; landing/marketing tips in time).
            _emit = note if (_app and not _mkt) else tip
            _emit(f"warning: Primary #{prim} and Accent #{acc} are both "
                 f"saturated in distant hues ({dist:.0f} degrees apart), "
                 "two competing brand colours. On landing/marketing "
                 "pages keep a neutral base with one accent: demote "
                 "one to neutral or reserve it for small status use.")
        # Near-collision guardrail (2026-12-27 batch: 6 real queries
        # generated Primary == Accent or within 15 degrees, CTA
        # indistinguishable from brand). Secondary is exempt: it is
        # an analogous shade of Primary by design in 164/194
        # upstream rows, warning there would be a false positive.
        # Saturation/lightness gates keep a near-neutral dark
        # Primary with a blue Accent (ride-hailing) silent.
        if dist < 15 and ps > 0.45 and asat > 0.45 \
                and abs(pl - al) <= 0.30:
            _acc_name = "Accent/CTA" if "Accent/CTA" in pal else "Accent"
            _bg = get("Background") or "FFFFFF"
            _alt = _shared.distinguishable_alternative(acc, ph, _bg)
            _fix = (f"use e.g. #{_alt[0]} for {_acc_name} instead "
                    f"({_alt[1]:.0f} degrees from Primary, "
                    f"{_alt[2]:.1f}:1 on Background #{_bg}), or keep "
                    "one colour deliberately for a monochrome system."
                    if _alt else
                    f"shift {_acc_name} at least 40 degrees in hue "
                    "from Primary, or keep one colour deliberately "
                    "for a monochrome system.")
            tip(f"warning: Primary #{prim} and {_acc_name} #{acc} "
                f"nearly collide ({dist:.0f} degrees apart in hue), "
                f"the CTA will not stand out from the brand colour; "
                f"{_fix}")
    # Destructive confusion (28-palette batch 2026-12-27): food and
    # news palettes set Primary == Destructive #DC2626 exactly, so
    # brand and danger are one colour; gaming Accent sits 10 degrees
    # from Destructive. Orange CTA 21 degrees from red error is
    # common and distinguishable, so 15-25 degrees only notes.
    _des = get("Destructive")
    if _des:
        _dh, _ds, _dl = _shared.hsl_of(_des)
        for _name, _hex in (("Primary", prim), ("Accent/CTA", acc)):
            if not _hex:
                continue
            _hh, _hs, _hl = _shared.hsl_of(_hex)
            _dd = _shared.hue_distance(_hh, _dh)
            if _hex == _des or (_dd < 15 and _hs > 0.45 and _ds > 0.45):
                tip(f"warning: {_name} #{_hex} and Destructive "
                    f"#{_des} are the same colour family "
                    f"({_dd:.0f} degrees apart in hue), brand/CTA "
                    "and danger will read as one. Reserve "
                    "Destructive for danger only with icon+label, "
                    f"or shift {_name} at least 40 degrees in hue.")
            elif _dd < 25 and _hs > 0.45:
                note(f"note: {_name} #{_hex} is {_dd:.0f} degrees "
                     f"from Destructive #{_des}; keep error states "
                     "labelled, not colour-only.")
    # Primary merging into Background (dark palettes: navy Primary
    # on navy Background, contrast 1.0-1.2 in 3/28) makes brand
    # surfaces and primary buttons invisible without a border.
    _bg2 = get("Background")
    if prim and _bg2 and _contrast(prim, _bg2) < 1.6:
        tip(f"warning: Primary #{prim} on Background #{_bg2} "
            f"contrast {_contrast(prim, _bg2):.1f}:1, primary "
            "surfaces will merge into the page. Lighten/darken "
            "Primary away from Background, or give primary "
            "surfaces a visible border and use Accent for CTA.")
    # Green Accent reads as success (6/28 palettes); recorded so
    # status colours can be chosen against it, not tipped: green
    # CTA is often the brief (messaging, health).
    if acc:
        _ah2, _as2, _al2 = _shared.hsl_of(acc)
        if 120 <= _ah2 <= 170 and _as2 > 0.45:
            note(f"note: Accent #{acc} is green and reads as "
                 "success/available; pick status colours that do "
                 "not reuse it for a different meaning.")
    pat = re.search(r"### Pattern\n- \*\*Name:\*\* (.+)", out) or \
        re.search(r"\*\*Pattern Name:\*\* (.+)", out)
    app_query = re.search(
        r"\b(dashboard|admin|portal|internal|tool|chat|messaging|"
        r"composer|settings|crm|client|tracker|console|workspace|"
        r"management|inbox|editor|app|application|platform|system|"
        r"erp|saas|panel|backoffice|backend|operations|workflow|"
        r"inventory|billing)\b", query, re.I)
    # An explicit marketing intent in the query (landing page for a
    # platform, pricing page for an app) is not a mismatch.
    marketing_intent = re.search(
        r"\b(landing|homepage|website|marketing|pricing|waitlist|"
        r"hero|showcase|conversion|signup|sign-up|newsletter|"
        r"campaign|promotion)\b", query, re.I)
    marketing = pat and re.search(
        r"gateway|demo|hero|showcase|conversion|funnel|landing|"
        r"testimonials?|sales|social[ -]proof|pricing|waitlist|"
        r"coming soon|lead magnet|storytelling|trust|authority|"
        r"minimal & direct|comparison|newsletter|webinar|\bcta\b|"
        r"portfolio|marketplace|directory|immersive|bento|"
        r"configurator|before-after|video-first|scroll-triggered|"
        r"event|conference|community|forum", pat.group(1), re.I)
    if app_query and marketing and not marketing_intent:
        tip(f"warning: pattern '{pat.group(1).strip()}' is a marketing "
             "pattern but the query sounds like an app/tool, check it "
             "fits before applying; style and palette may still be "
             "usable. For dashboards retry with --density 9 or 10.")

def _all_system_warnings(out, query):
    """Every generated-system warning, for every output format and
    exit path (markdown, tokens, persist). Token exports carry no
    pattern/style text, so callers pass the markdown generation
    here even when the user asked for tokens."""
    if re.search(r"Motion effects|Motion-heavy|Excessive animation", out) and re.search(r"GSAP|ScrollTrigger|## Motion", out):
        tip("warning: generated system both avoids motion effects and "
             "recommends motion, resolve before applying either.")
    if re.search(r"light[^\n]{0,40}not-recommended|not-recommended[^\n]{0,40}light", out, re.I):
        tip("warning: checklist mentions light mode while the style "
             "discourages it, check contrast in the actual mode.")
    system_warnings(out, query)
    _bgm = re.search(r"(?:Background|--color-background)[^#\n]*#([0-9a-fA-F]{6})", out) \
        or re.search(r'"background":\s*\{\s*"\$value":\s*"#([0-9a-fA-F]{6})"', out) \
        or re.search(r'(?m)^  background: "#([0-9a-fA-F]{6})"', out)
    if _bgm:
        _r, _g, _b = (int(_bgm.group(1)[i:i+2], 16) for i in (0, 2, 4))
        if (0.2126*_r + 0.7152*_g + 0.0722*_b) < 60:
            tip("warning: dark palette generated. Component specs may "
                 "hardcode light colours (card/input/modal), derive them "
                 "from palette tokens and check border visibility.")

def run_capture(script, args, *, payload=None, use_site=False):
    directory = os.path.dirname(__file__) if payload is not None else UPSTREAM
    path = os.path.join(directory, script)
    if not os.path.isfile(path):
        fail(f"upstream script missing: {path}, run validate")
    try:
        env = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
        if use_site:
            env.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
            env.setdefault("OMP_NUM_THREADS", str(min(4, os.cpu_count() or 1)))
            env.setdefault("TOKENIZERS_PARALLELISM", "false")
        for _k in list(env):
            if _k.startswith("_DESIGN_INCLUDED"):
                env.pop(_k, None)
        # Default workers use only stdlib and vendored scripts. Optional
        # semantic/rerank mode explicitly enables site-packages.
        py_flags = ["-X", "utf8"] if use_site else ((["-I"] if payload is not None else []) + ["-S", "-X", "utf8"])
        return subprocess.run([sys.executable] + py_flags + [path] + args, input=payload,
                              capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=60 if use_site else 30, env=env,
                              preexec_fn=None if os.name == "nt" else _pdeath_preexec)
    except subprocess.TimeoutExpired:
        if use_site:
            raise
        fail("upstream command timed out after 30s, narrow the query")

def _ranked_search(query, domain, limit, as_json, *, raw=None, semantic=False, rerank=False):
    def invoke(enabled):
        return run_capture("retrieval.py", [], payload=json.dumps(dict(
            query=query, domain=domain, limit=limit, json=as_json, raw=raw,
            semantic=enabled, rerank=enabled and bool(rerank))), use_site=enabled)

    if not (semantic or rerank):
        return invoke(False)
    # The optional worker may also fail before Python code runs (site hooks
    # or native libraries). Retry once in the normal isolated environment.
    try:
        result = invoke(True)
        if not result.returncode:
            if as_json:
                data = json.loads(result.stdout)
                if not isinstance(data, dict) or not isinstance(data.get("results"), list):
                    raise ValueError("invalid search response")
            if "semantic note:" in result.stderr:
                tip("warning: " + result.stderr.rsplit("semantic note:", 1)[1].strip()[:240])
            return result
        reason = "semantic worker unavailable"
    except subprocess.TimeoutExpired:
        reason = "semantic worker timed out after 60s"
    except ValueError:
        reason = "invalid semantic worker response"
    result = invoke(False)
    message = reason + ", using lexical search"
    tip("warning: " + message)
    if as_json and not result.returncode:
        data = json.loads(result.stdout)
        data["semantic_note"] = message
        result.stdout = json.dumps(data, ensure_ascii=False)
    return result


def cmd_search(args):
    opts, pos = parse_args(args,
        {"domain": ["--domain", "-d"], "stack": ["--stack", "-s"],
         "max": ["--max-results", "-n"]},
        {"json": ["--json"], "semantic": ["--semantic"], "rerank": ["--rerank"]})
    if len(pos) != 1:
        fail('usage: design.py search "<query>" [--domain ux] [--stack shadcn] [-n 3]')
    check_text(pos[0], "query")
    if not pos[0].strip():
        fail("query must not be empty")
    if pos[0].lstrip().startswith("-"):
        fail("query must not start with a dash")
    for key in ("domain", "stack"):
        if key in opts:
            opts[key] = opts[key].lower().replace("_", "-")
    default_n = "2" if opts.get("domain") in ("style", "chart", "landing") else "3"
    n = opts.get("max", default_n)
    if not re.fullmatch(r"[0-9]{1,3}", n) or not 1 <= int(n) <= 5:
        fail("max-results must be 1-5 through wrapper, token budget")
    if "domain" in opts and opts["domain"] not in DOMAINS:
        fail(f"unknown domain, choose from {' '.join(DOMAINS)}")
    if "stack" in opts and opts["stack"] not in STACKS:
        fail(f"unknown stack, choose from {' '.join(STACKS)}")
    if "domain" in opts and "stack" in opts:
        fail("use either --domain or --stack, not both")
    if "domain" not in opts and "stack" not in opts:
        tip("warning: no --domain given, upstream auto-detection often "
              "picks the wrong domain. Pass an explicit domain.")
    translated = warnings(pos[0])
    if "stack" in opts:
        cmd = [translated, "--max-results", n, "--stack", opts["stack"]]
        if opts.get("json"):
            cmd.append("--json")
        r = run_capture("search.py", cmd)
    else:
        use_sem = bool(opts.get("semantic") or opts.get("rerank") or os.environ.get("DESIGN_SEMANTIC") == "1")
        use_rerank = bool(opts.get("rerank") or os.environ.get("DESIGN_SEMANTIC_RERANK") == "1")
        r = _ranked_search(
            translated, opts.get("domain"), int(n), bool(opts.get("json")),
            raw=pos[0], semantic=use_sem, rerank=use_rerank,
        )
    # check_text already rejects line-separator/bidi chars in the
    # query; escape them in upstream output too, before splitlines()
    # could turn an echoed one into a real newline forging a line.
    out = _esc_splitlines(r.stdout).rstrip("\n")
    if not opts.get("json"):
        out = "\n".join(ln for ln in out.splitlines()
                        if "deprecated" not in ln.lower()
                        and not re.match(r"^- \*\*(Aliases|Parent Style ID):\*\*\s*$", ln))
    if len(out) > 6000 and opts.get("json"):
        try:
            data = json.loads(out)
            def shrink(obj):
                if isinstance(obj, list) and len(obj) > 1:
                    obj.pop()
                    return True
                if isinstance(obj, dict):
                    return any(shrink(v) for v in obj.values())
                return False
            while len(json.dumps(data)) > 5900 and shrink(data):
                pass
            if isinstance(data, dict) and isinstance(data.get("results"), list):
                if data.get("count", 0) > len(data["results"]):
                    data["truncated"] = True
                data["count"] = len(data["results"])
            out = json.dumps(data) + "\n"
        except (ValueError, TypeError):
            fail("invalid search JSON, run validate")
    elif len(out) > 6000:
        cut = out.rfind("\n### Result", 0, 6000)
        out = out[:cut if cut > 0 else 6000] + \
            "\n[output truncated, last result dropped whole, narrow the query]\n"
    print(out, end="")
    if r.stderr:
        _tail = "\n".join(_esc_splitlines(r.stderr).splitlines()[-6:])
        if r.returncode:
            print(_tail, file=sys.stderr)
        else:
            note(_tail)
    if r.returncode == 0 and (re.search(r"Found:\*\* 0 results", out) or '"count": 0' in out):
        sys.exit(1)
    sys.exit(r.returncode if r.returncode in (0, 1, 2) else 2)

def _yaml_str(v):
    return json.dumps(str(v), ensure_ascii=False)

# Craft scale (references/craft-guide.md): durations inside the
# upstream ux/gsap ranges, shadows are the upstream MASTER elevation
# values, radius follows the upstream component spec. One scale for
# every export format; a style whose Key Effects/Avoid contradicts
# it (flat, hard-shadow) wins over these defaults.
CRAFT_DURATIONS = {"fast": "120ms", "base": "180ms", "slow": "280ms"}
CRAFT_EASINGS = {"out": [0, 0, 0.2, 1], "in-out": [0.4, 0, 0.2, 1]}
CRAFT_SHADOWS = {
    "sm": "0 1px 2px rgba(0,0,0,0.05)",
    "md": "0 4px 6px rgba(0,0,0,0.1)",
    "lg": "0 10px 15px rgba(0,0,0,0.1)",
    "xl": "0 20px 25px rgba(0,0,0,0.15)",
}
CRAFT_RADII = {"sm": "8px", "md": "12px", "lg": "16px", "full": "999px"}
CRAFT_NOTE = ("Craft: 120/180/280ms ease-out; shadow sm-xl; "
              "radius 8/12/16/999px (style Avoid wins). "
              "Tokens: --tokens css|dtcg|designmd; motion: --domain gsap.")

def _durations(still):
    return {k: "0ms" for k in CRAFT_DURATIONS} if still else CRAFT_DURATIONS


def _craft_css_block(still=False):
    lines = ["/* craft scale: motion/elevation/radius, see "
             "references/craft-guide.md; expressive motion via "
             "search --domain gsap */", ":root {"]
    for k, v in _durations(still).items():
        lines.append(f"  --duration-{k}: {v};")
    for k, v in CRAFT_EASINGS.items():
        lines.append(f"  --ease-{k}: cubic-bezier({','.join(str(x) for x in v)});")
    for k, v in CRAFT_SHADOWS.items():
        lines.append(f"  --shadow-{k}: {v};")
    for k, v in CRAFT_RADII.items():
        lines.append(f"  --radius-{k}: {v};")
    lines.append("}")
    lines.append("@media (prefers-reduced-motion: reduce) {")
    lines.append("  *, *::before, *::after { animation-duration: 0.01ms !important;")
    lines.append("    animation-iteration-count: 1 !important;")
    lines.append("    transition-duration: 0.01ms !important; }")
    lines.append("}")
    return "\n".join(lines) + "\n"

def _craft_css_append(text, still=False):
    """Append the craft block once (idempotent on re-finalize)."""
    if "--duration-fast" in text:
        return text
    return text.rstrip("\n") + "\n\n" + _craft_css_block(still)

def _craft_dtcg_inject(data, still=False):
    """Add motion/elevation/radius groups to a DTCG token dict."""
    if not isinstance(data, dict):
        return data
    def shadow_value(css):
        m = re.fullmatch(r"(-?[\d.]+)(?:px)? (-?[\d.]+)(?:px)? ([\d.]+)px (rgba?\([^)]+\))", css)
        if not m:
            return css
        return {"color": m.group(4), "offsetX": f"{m.group(1)}px",
                "offsetY": f"{m.group(2)}px", "blur": f"{m.group(3)}px",
                "spread": "0px"}
    data.setdefault("duration", {k: {"$value": v, "$type": "duration"}
                                 for k, v in _durations(still).items()})
    data.setdefault("easing", {k: {"$value": v, "$type": "cubicBezier"}
                               for k, v in CRAFT_EASINGS.items()})
    data.setdefault("shadow", {k: {"$value": shadow_value(v), "$type": "shadow"}
                               for k, v in CRAFT_SHADOWS.items()})
    data.setdefault("radius", {k: {"$value": v, "$type": "dimension"}
                               for k, v in CRAFT_RADII.items()})
    return data

def _craft_token_export(out, fmt, still=False):
    """Non-persist token stdout plus the craft scale. Unparseable
    dtcg passes through untouched with a warning, never mangled."""
    if fmt == "css":
        return _craft_css_append(out, still)
    if fmt == "dtcg":
        try:
            data = json.loads(out)
        except ValueError:
            warn("warning: dtcg export was not parseable JSON, craft "
                 "tokens not added; check the export manually")
            return out
        rendered = json.dumps(_craft_dtcg_inject(data, still), indent=2,
                              ensure_ascii=False) + "\n"
        if len(rendered) > 5900:
            rendered = json.dumps(_craft_dtcg_inject(data, still),
                                  separators=(",", ":"), ensure_ascii=False) + "\n"
        return rendered
    return out

def _designmd_from_markdown(text, project):
    """Convert generated system markdown / MASTER.md to DESIGN.md format
    (Google Labs, Apache-2.0, alpha): YAML token front matter plus
    canonical-order rationale sections. Palette/type/spacing values
    come from the generated system and unsupplied groups are listed
    under omitted; the craft scale (duration/easing/shadow/radius,
    references/craft-guide.md) is wrapper-supplied, with shadow
    values taken from MASTER.md when present. Motion/elevation live
    in the Elevation & Depth body section, not YAML: the alpha
    schema has no motion key and unknown keys risk lint failures."""
    colors = {}
    for role, hexv in re.findall(
            r"^\|\s*([^|]+?)\s*\|\s*`(#[0-9A-Fa-f]{3,8})`\s*\|",
            text, re.M):
        key = re.sub(r"[^a-z0-9]+", "-", role.strip().lower()).strip("-")
        key = key.replace("accent-cta", "accent").replace(
            "on-accent-cta", "on-accent")
        if key and key not in colors:
            colors[key] = hexv.upper()
    if "primary" not in colors:
        fail("could not extract a colour palette from the generated "
             "system, DESIGN.md export aborted, nothing written")
    def grab(pat):
        m = re.search(pat, text, re.M)
        return m.group(1).strip() if m else ""
    heading_font = grab(r"^- \*\*Heading(?: Font)?:\*\*\s*(.+)$")
    body_font = grab(r"^- \*\*Body(?: Font)?:\*\*\s*(.+)$")
    mood = grab(r"^- \*\*Mood:\*\*\s*(.+)$")
    style = grab(r"### Style\n- \*\*Name:\*\*\s*(.+)$")
    style = style or grab(r"^\*\*Style:\*\*\s*(.+)$")
    pattern = grab(r"### Pattern\n- \*\*Name:\*\*\s*(.+)$") or grab(r"^\*\*Pattern Name:\*\*\s*(.+)$")
    sections = grab(r"^- \*\*(?:Sections|Section Order):\*\*\s*(.+)$")
    keywords = grab(r"^- \*\*Keywords:\*\*\s*(.+)$")
    best_for = grab(r"^- \*\*Best For:\*\*\s*(.+)$")
    notes = grab(r"^\*Notes:\s*(.+?)\*$") or grab(
        r"^\*\*Color Notes:\*\*\s*(.+)$")
    effects = grab(r"### Key Effects\n(.+)$")
    effects = effects or grab(r"^\*\*Key Effects:\*\*\s*(.+)$")
    still = effects.startswith("Static feedback") and "No animation" in effects
    avoid = grab(r"### Avoid \(Anti-patterns\)\n-\s*(.+)$")
    category = grab(r"^\*\*Category:\*\*\s*(.+)$")
    spacing = {}
    for tok, val in re.findall(
            r"^\|\s*`--space-([a-z0-9]+)`\s*\|\s*`([0-9]+px)`", text, re.M):
        spacing[tok] = val
    radius = grab(r"border-radius:\s*([0-9]+px)")
    shadows = dict(CRAFT_SHADOWS)
    for tok, val in re.findall(
            r"`--shadow-(sm|md|lg|xl)`\s*\|\s*`([^`]+)`", text):
        shadows[tok] = val
    omitted = []
    if not spacing:
        omitted.append("spacing")
    name = project or grab(r"^## Design System:\s*(.+)$") or "Design System"
    desc_bits = [b for b in (style, category, notes) if b]
    lines = ["---", "version: alpha", f"name: {_yaml_str(name)}"]
    if desc_bits:
        lines.append(f"description: {_yaml_str('; '.join(desc_bits))}")
    if omitted:
        lines.append("omitted: [" + ", ".join(omitted) + "]")
    lines.append("colors:")
    for k, v in colors.items():
        lines.append(f"  {k}: {_yaml_str(v)}")
    if heading_font or body_font:
        lines.append("typography:")
        if heading_font:
            lines += ["  headline:", f"    fontFamily: {_yaml_str(heading_font)}"]
        if body_font:
            lines += ["  body-md:", f"    fontFamily: {_yaml_str(body_font)}"]
    lines += ["rounded:", f"  sm: {CRAFT_RADII['sm']}",
              f"  md: {radius or CRAFT_RADII['md']}",
              f"  lg: {CRAFT_RADII['lg']}",
              f"  full: {CRAFT_RADII['full']}"]
    if spacing:
        lines.append("spacing:")
        for k, v in spacing.items():
            lines.append(f"  {k}: {v}")
    lines.append("components:")
    lines += ["  button-primary:",
              '    backgroundColor: "{colors.primary}"']
    if "on-primary" in colors:
        lines.append('    textColor: "{colors.on-primary}"')
    lines.append('    rounded: "{rounded.md}"')
    if "card" in colors:
        lines += ["  card:", '    backgroundColor: "{colors.card}"']
        if "card-foreground" in colors:
            lines.append('    textColor: "{colors.card-foreground}"')
    for comp, bg, fg in (("button-secondary", "secondary", "on-secondary"),
                         ("button-accent", "accent", "on-accent"),
                         ("button-destructive", "destructive",
                          "on-destructive"),
                         ("page", "background", "foreground"),
                         ("muted-surface", "muted", "muted-foreground"),
                         ("divider", "border", None),
                         ("focus-ring", "ring", None)):
        if bg in colors:
            lines += [f"  {comp}:",
                      '    backgroundColor: "{colors.' + bg + '}"']
            if fg and fg in colors:
                lines.append('    textColor: "{colors.' + fg + '}"')
    lines += ["---", "", "## Overview", ""]
    overview = ". ".join(b for b in (
        f"Style: {style}" if style else "",
        f"Keywords: {keywords}" if keywords else "",
        f"Best for: {best_for}" if best_for else "",
        f"Category: {category}" if category else "") if b)
    lines.append(overview or "Generated design system; tokens above are normative.")
    lines += ["", "## Colors", ""]
    if notes:
        lines.append(notes + ".")
        lines.append("")
    for k, v in colors.items():
        lines.append(f"- **{k} ({v})**")
    if heading_font or body_font:
        lines += ["", "## Typography", ""]
        if heading_font:
            lines.append(f"Headings use {heading_font}.")
        if body_font:
            lines.append(f"Body text uses {body_font}.")
        if mood:
            lines.append(f"Mood: {mood}.")
    if pattern or sections or spacing:
        lines += ["", "## Layout", ""]
        if pattern:
            lines.append(pattern)
        if sections:
            lines.append(sections)
        if spacing:
            lines.append("Spacing scale from the generated system: " +
                         ", ".join(f"{k} {v}" for k, v in spacing.items()) + ".")
    lines += ["", "## Elevation & Depth", "",
              "Hairline borders separate in-plane surfaces; shadows are "
              "reserved for elevation (menu, popover, modal). One scale: "
              + ", ".join(f"shadow-{k} `{v}`" for k, v in shadows.items())
              + (". Motion is disabled. All durations are 0ms. " if still else
                 ". Motion uses the same discipline: duration fast/base/"
              "slow 120/180/280ms, ease-out entrances, never linear or "
              "over 500ms, transform/opacity only, and "
              "prefers-reduced-motion disables non-essential motion. ")
              + "Every clickable has hover, active/press and focus-visible "
              "states; loading (layout-matching skeleton), empty, error, "
              "success and disabled states are designed, not improvised. "
              "If the style above forbids shadows or motion, the style "
              "wins over this default scale.",
              "", "## Shapes", "",
              f"One radius language: sm {CRAFT_RADII['sm']} controls, "
              f"md {radius or CRAFT_RADII['md']} cards/buttons, "
              f"lg {CRAFT_RADII['lg']} overlays, full "
              f"{CRAFT_RADII['full']} pills."]
    donts = [d for d in (avoid, effects) if d]
    if donts:
        lines += ["", "## Do's and Don'ts", ""]
        if effects:
            lines.append(f"- Do: {effects}")
        if avoid:
            lines.append(f"- Don't: {avoid}")
    lines.append("")
    return "\n".join(lines)

def _cmd_system_designmd(args):
    """Intercept --tokens designmd / --designmd before cmd_system: run the
    normal generation/persist path in a child (all guardrails intact),
    then convert its output (or the persisted MASTER.md) to DESIGN.md.
    Returns True when intercepted."""
    value_flags = {"--project-name", "-p", "--output-dir", "-o", "--page",
                   "--tokens", "--variance", "--motion", "--density",
                   "--lang"}
    clean, opts, want = [], {}, False
    _tokens_seen = []
    _designmd_seen = False
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--":
            # Terminator: everything after it is positional, so a
            # --designmd / --tokens designmd there is an extra
            # positional for cmd_system to refuse (usage, exit 2),
            # never a flag this interceptor may act on. A "--"
            # consumed as a flag value never reaches this check:
            # the value-flag branch below steps over it.
            clean.extend(args[i:])
            break
        name, eq, val = a.partition("=")
        if len(a) > 2 and a[:2] in ("-p", "-o"):
            name, eq, val = a[:2], "=", a[2:]
        if a == "--designmd":
            if _designmd_seen:
                fail("duplicate --designmd flag, pass it once. "
                     "Nothing was written.")
            _designmd_seen = True
            want = True
            i += 1
            continue
        if name in value_flags:
            if not eq and i + 1 < len(args):
                val = args[i + 1]
                step = 2
            else:
                step = 1
            key = {"-p": "project", "--project-name": "project",
                   "-o": "output", "--output-dir": "output"}.get(name, name[2:])
            if key != "page":
                opts[key] = val
            if name == "--tokens":
                _tokens_seen.append(val.lower())
            if name == "--tokens" and val.lower() == "designmd":
                want = True
            else:
                clean.extend(args[i:i + step])
            i += step
            continue
        if a in ("--persist", "--force"):
            opts[a[2:]] = True
        clean.append(a)
        i += 1
    if not want:
        return False
    if len(_tokens_seen) > 1:
        fail("duplicate --tokens flag, pass it once. Nothing was written.")
    if _tokens_seen and _tokens_seen[0] != "designmd":
        fail(f"--designmd conflicts with --tokens {_tokens_seen[0]}, "
             "pick one export format. Nothing was written.")
    persist = bool(opts.get("persist"))
    target = None
    target_state = None
    def _designmd_state(p):
        """Identity+content fingerprint of DESIGN.md, or None when
        absent. A directory, FIFO or other non-regular file is a
        hard refusal even with --force: backing it up would move a
        whole directory tree aside. The fingerprint is rechecked
        after the persist child runs, so a DESIGN.md created or
        hand-edited during the run is never silently replaced."""
        if _is_link(p):
            fail("DESIGN.md at the project root is a symlink, refusing "
                 "to write through it. Nothing was written.")
        if not os.path.lexists(p):
            return None
        import stat as _stat
        try:
            fd = os.open(p, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
                         | getattr(os, "O_NONBLOCK", 0))
        except OSError as e:
            fail(f"DESIGN.md at the project root is unreadable: {e}. "
                 "Nothing was written.")
        try:
            st = os.fstat(fd)
            if not _stat.S_ISREG(st.st_mode):
                fail("DESIGN.md at the project root is not a regular "
                     "file (directory/FIFO/device), refusing to move "
                     "or replace it even with --force. Nothing was "
                     "written.")
            digest = hashlib.sha256()
            while True:
                chunk = os.read(fd, 65536)
                if not chunk:
                    break
                digest.update(chunk)
            return (st.st_ino, st.st_size, digest.hexdigest())
        finally:
            os.close(fd)
    if persist:
        if not opts.get("output") or not opts.get("project"):
            fail("--designmd with --persist requires --output-dir and "
                 "-p <Project Name>. Nothing was written.")
        root = os.path.realpath(opts["output"])
        if not os.path.isdir(root):
            fail(f"--output-dir is not an existing directory: {opts['output']}")
        _problem = _persist_root_problem(root)
        if _problem:
            fail(_problem)
        target = os.path.join(root, "DESIGN.md")
        target_state = _designmd_state(target)
        if target_state is not None and not opts.get("force"):
            fail("DESIGN.md already exists at the project root, refusing "
                 "to overwrite it; re-run with --force to back it up "
                 "and replace it. Nothing was written.")
    child = subprocess.run(
        [sys.executable, "-I", "-X", "utf8",
         os.path.join(ROOT, "scripts", "design.py"), "system"] + clean,
        capture_output=True, text=True, encoding="utf-8", timeout=300)
    if child.stderr:
        sys.stderr.write(child.stderr)
    if child.returncode != 0:
        if child.stdout:
            sys.stdout.write(child.stdout)
        sys.exit(child.returncode if child.returncode in (1, 2) else 2)
    if persist:
        master = os.path.join(os.path.realpath(opts["output"]),
                              "design-system", safe_slug(opts["project"]),
                              "MASTER.md")
        if not os.path.isfile(master):
            fail("persist succeeded but MASTER.md was not found where "
                 "expected, DESIGN.md not written")
        content = _designmd_from_markdown(
            read_full(master), opts["project"])
        if _designmd_state(target) != target_state:
            fail("DESIGN.md at the project root changed while the "
                 "persist ran, refusing to replace it; the persisted "
                 "MASTER.md was written but DESIGN.md was left "
                 "untouched. Re-run to retry.")
        if target_state is not None:
            # Unique backup name: a second-resolution timestamp
            # alone lets two runs in one second overwrite the
            # earlier backup.
            for _ in range(100):
                backup = target + ".bak-" + \
                    datetime.datetime.now().strftime("%Y%m%d%H%M%S%f") \
                    + "-" + secrets.token_hex(4)
                if not os.path.lexists(backup):
                    break
            else:
                fail("could not allocate a unique DESIGN.md backup "
                     "name, DESIGN.md left untouched")
            if _designmd_state(target) != target_state:
                fail("DESIGN.md at the project root changed while "
                     "the persist ran, refusing to replace it; "
                     "DESIGN.md was left untouched. Re-run to retry.")
            _shared.replace_with_retry(target, backup)
            print(f"backed up existing DESIGN.md to {disp(backup)}")
        atomic_write_text(target, content)
        sys.stdout.write(child.stdout)
        print(f"written: {disp(target)}")
    else:
        sys.stdout.write(_designmd_from_markdown(
            child.stdout, opts.get("project", "")))
    return True


def _open_lock(path):
    try:
        if _is_link(path):
            raise OSError("lock path is a link")
        return _shared.open_lock(path)
    except OSError as exc:
        fail(f"cannot open persist lock safely: {exc}")


_try_lock = _shared.try_lock


def _windows_page(args, chain):
    # Windows cannot pass POSIX flock descriptors to a subprocess. Keep
    # the same lock owner across all pages and share only internal state.
    from contextlib import redirect_stdout, redirect_stderr
    # Both streams have a hard character cap. No temporary log files are
    # needed, even for a chain with the maximum number of pages.
    with io.StringIO() as out, io.StringIO() as err:
        code = 0
        with redirect_stdout(_CappedStream(out)), redirect_stderr(_CappedStream(err)):
            try:
                cmd_system(args, chain)
            except SystemExit as exc:
                code = exc.code
        return subprocess.CompletedProcess(args, code, out.getvalue(), err.getvalue())


def _load_policy():
    # Load only the sibling module even when Python is started in isolated mode.
    import importlib.util
    spec = importlib.util.spec_from_file_location("recommend", os.path.join(ROOT, "scripts", "recommend.py"))
    policy = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(policy)
    return policy


def _recommendation(query, batch=None):
    policy = batch["policy"] if batch is not None else _load_policy()
    translated = translate_query(query)

    def product_lookup(terms):
        if batch is not None and terms in batch["products"]:
            return batch["products"][terms]
        result = _ranked_search(terms, "product", 5, True, raw=query)
        if result.returncode:
            fail("product lookup failed, run validate")
        try:
            rows = json.loads(result.stdout).get("results", [])
        except ValueError:
            fail("invalid catalog response, run validate")
        product = tuple(row["Product Type"] for row in rows)
        if batch is not None:
            batch["products"][terms] = product
        return product
    try:
        plan = policy.decide(query, translated, product_lookup)
    except ValueError as exc:
        warn(f"recommendation: {exc} Nothing was written.")
        sys.exit(1)
    route = plan["route"] or "catalog"
    source = "requested" if plan["explicit"] else "suggested"
    if plan["avoid"]:
        tip("excluded: " + ", ".join(plan["avoid"]))
    if plan["route"] is None:
        tip("warning: catalog-only match, no screen type specified. Check the proposed layout.")
    tip(f"recommendation: {route} ({plan['evidence']}) | catalog query: {plan['seed']} | "
         f"{source} style: {plan['style'] or 'catalog'} | mode: {plan['mode'] or 'auto'}")
    if plan.get("mismatch"):
        tip("warning: catalog seed is generic for this brief; palette may not "
            "fit the industry. Rewrite the query naming product + industry "
            "(e.g. 'food delivery mobile app', 'hotel booking app') or "
            "search --domain product for a closer category.")
    return policy, plan


def _catalog_digest(batch=None, *, verify=False):
    """Retain the legacy digest order, never reuse a digest across commands."""
    paths = [os.path.join(folder, name)
             for folder, _, files in os.walk(os.path.join(ROOT, "upstream", "ui-ux-pro-max", "data"))
             for name in sorted(files) if name.endswith(".csv")]
    if batch is not None and not verify:
        stamp = [(path, st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)
                 for path in paths for st in (os.stat(path),)]
        if batch.get("catalog_stamp") == stamp:
            return batch["catalog_digest"]
    digest = hashlib.sha256()
    for path in paths:
        digest.update(_read_file(path, "rb"))
    result = digest.hexdigest()
    if batch is not None:
        if batch.get("catalog_digest", result) != result:
            fail("catalog changed during multi-page save; retry the whole command")
        if not verify:
            batch.update(catalog_stamp=stamp, catalog_digest=result)
    return result


def _normalize_brand_hex(val):
    if not isinstance(val, str):
        fail(f"invalid --brand colour {val!r}, expected #RGB or #RRGGBB")
    m = re.fullmatch(r"#?([0-9a-fA-F]{3}|[0-9a-fA-F]{6})", val.strip())
    if not m:
        fail(f"invalid --brand colour {val!r}, expected #RGB or #RRGGBB")
    raw = m.group(1).upper()
    if len(raw) == 3:
        raw = "".join(ch * 2 for ch in raw)
    return "#" + raw


def cmd_system(args, _windows_chain=None):
    # Argument tokenisation lives in _shared.system_arg_tokens
    # (pure; see its docstring for the parent/child agreement
    # invariants). Refusal messages and exit path are unchanged.
    try:
        _pages, _rest, _opts, _pos, _term_idx, _tokens_idx = \
            _shared.system_arg_tokens(args)
    except ValueError as _e:
        fail(str(_e))
    if _opts.get("persist"):
        _out_err = sys.stdout.probe_writable()
        if _out_err is not None:
            fail(f"stdout is not writable ({_out_err}), refusing to "
                 "persist so no half-reported files are written. "
                 "Nothing was written.")
    if len(_pages) > 1:
        if not _opts.get("persist"):
            fail("--page requires --persist")
        if len(_pages) > 20:
            fail("at most 20 --page flags per persist, split the run")
        _seen_slugs = {}
        for pg in _pages:
            check_text(pg, "page", 100)
            if pg.strip().startswith("-"):
                fail("page must not start with a dash")
            if not any(c.isalnum() for c in pg):
                fail(f"page name has no letters or digits: {pg!r}, "
                     "use a textual name. Nothing was written.")
            _base = pg.strip().split(".")[0].lower()
            if _base in ("con", "prn", "aux", "nul") or \
                    re.fullmatch(r"(com|lpt)[1-9]", _base):
                fail(f"page name is a Windows reserved name: {pg!r}, "
                     "choose another. Nothing was written.")
            _slug = safe_slug(pg)
            if _slug in _seen_slugs:
                fail(f"--page {_seen_slugs[_slug]!r} and {pg!r} collide on "
                     f"pages/{_slug}.md, rename one. Nothing was written.")
            _seen_slugs[_slug] = pg
        # Validate everything the child validates before locking,
        # before creating design-system/ or the lock file: a refused
        # multi-page command must leave no side effects, and a value
        # that merely looks like --force/--persist/--tokens must not
        # count as that flag here either. Read-only filesystem checks
        # mirror the child's pre-lock checks; warnings the child will
        # emit are not repeated here except slug-collision ones,
        # which are deduplicated against child stderr below.
        if len(_pos) != 1:
            fail('usage: design.py system "<product> <industry> '
                 '<keywords>" [-p Name] [--persist --output-dir <root>]')
        check_text(_pos[0], "query")
        if not _pos[0].strip():
            fail("query must not be empty")
        if _pos[0].lstrip().startswith("-"):
            fail("query must not start with a dash")
        if "project" in _opts:
            check_text(_opts["project"], "project", 100)
            if _opts["project"].strip().startswith("-"):
                fail("project must not start with a dash")
        if "project" not in _opts:
            fail("--persist requires -p <Project Name> so the slug is "
                 "stable across sessions")
        for _k, _v in _opts.items():
            if isinstance(_v, str) and not _v.strip():
                fail(f"empty value for {_k} is not allowed")
        if "lang" in _opts:
            _lang_v = _opts["lang"].lower()
            if _lang_v in ("zh-hans", "zh-hant"):
                _lang_v = "zh-" + _lang_v[3:].capitalize()
            if not re.fullmatch(r"[a-z]{2,3}(-[A-Za-z]{2,8})*", _lang_v):
                fail(f"invalid --lang value: {_lang_v!r}")
        if "tokens" in _opts and _opts["tokens"].lower() not in ("dtcg", "css", "designmd"):
            fail("tokens must be dtcg, css or designmd")
        if "brand" in _opts:
            _opts["brand"] = _normalize_brand_hex(_opts["brand"])
        for _k in ("variance", "motion", "density"):
            if _k in _opts and not (re.fullmatch(r"[0-9]{1,3}", _opts[_k])
                                    and 1 <= int(_opts[_k]) <= 10):
                fail(f"{_k} must be 1-10")
        if "output" not in _opts:
            fail("--persist requires --output-dir <existing project root>")
        _proj_name = _opts["project"]
        _base = _proj_name.strip().split(".")[0].lower()
        if _base in ("con", "prn", "aux", "nul") or \
                re.fullmatch(r"(com|lpt)[1-9]", _base):
            fail("project name is a Windows reserved name, choose another")
        if not any(c.isalnum() for c in _proj_name):
            fail("project name has no letters or digits, use a textual name")
        _root = os.path.realpath(_opts["output"])
        if not os.path.isdir(_root):
            fail(f"--output-dir is not an existing directory: "
                 f"{_opts['output']}")
        _problem = _persist_root_problem(_root)
        if _problem:
            fail(_problem)
        if os.path.basename(_root).lower() == "design-system":
            fail("--output-dir is named design-system, pass the project "
                 "root above it so files land in <root>/design-system/")
        if os.path.isfile(os.path.join(_root, "MASTER.md")):
            fail("--output-dir contains a MASTER.md, it looks like a "
                 "generated slug directory, pass the project root above "
                 "design-system/")
        _parts = [pt.lower() for pt in Path(_root).parts]
        if "design-system" in _parts:
            _didx = len(_parts) - 1 - _parts[::-1].index("design-system")
            _anc = str(Path(*Path(_root).parts[:_didx + 1]))
            if os.path.isdir(_anc) and any(
                    os.path.isfile(os.path.join(_anc, d, "MASTER.md"))
                    for d in os.listdir(_anc)):
                fail("--output-dir is inside a generated design-system "
                     "tree, pass the project root above it")
        _ds_pre = os.path.join(_root, "design-system")
        if _is_link(_ds_pre):
            fail("design-system inside output-dir is a symlink, "
                 "refusing to persist")
        if os.path.exists(_ds_pre) and not os.path.isdir(_ds_pre):
            fail("design-system inside output-dir exists and is not "
                 "a directory")
        _slug_dir = os.path.join(_ds_pre, safe_slug(_proj_name))
        for _pre in (_slug_dir, os.path.join(_slug_dir, "pages")):
            if os.path.exists(_pre) and not os.path.isdir(_pre):
                fail(f"persist path exists and is not a directory: {_pre}")
            if os.path.isdir(_pre) and not os.access(_pre, os.W_OK | os.X_OK):
                fail(f"persist directory is not writable: {_pre}, "
                     "fix permissions and retry")
        for _pre in ["MASTER.md", ".generation", "tokens.css",
                     "tokens.json"] + [os.path.join(
                         "pages", safe_slug(pg) + ".md") for pg in _pages]:
            _full_pre = os.path.join(_slug_dir, _pre)
            if os.path.isdir(_full_pre):
                fail(f"persist path is a directory where a file belongs: "
                     f"{_full_pre}, remove it and retry. "
                     "Nothing was written.")
        for _link_name in ("MASTER.md", "tokens.css", "tokens.json"):
            _link_path = os.path.join(_slug_dir, _link_name)
            if _is_link(_link_path) and not _within_root(os.path.realpath(_link_path), _root):
                fail(f"persist file is a symlink escaping the project: "
                     f"{_link_path}, remove it and retry")
        _pages_pre = os.path.join(_slug_dir, "pages")
        if os.path.isdir(_pages_pre):
            for _fn in os.listdir(_pages_pre):
                _link_path = os.path.join(_pages_pre, _fn)
                if _is_link(_link_path) and not _within_root(os.path.realpath(_link_path), _root):
                    fail(f"persist file is a symlink escaping the "
                         f"project: {_link_path}, remove it and retry")
        if os.path.isdir(_ds_pre):
            for _dirpath, _dirnames, _ in os.walk(_ds_pre):
                for _d in _dirnames:
                    _full = os.path.join(_dirpath, _d)
                    if _is_link(_full):
                        fail(f"symlink inside design-system: {_full}, "
                             "refusing to persist")
        _shown_notes = set()
        _existing_master = os.path.join(_slug_dir, "MASTER.md")
        if os.path.isfile(_existing_master) \
                and not _is_link(_existing_master):
            try:
                _head = read_full(_existing_master, 600)
            except OSError as _e:
                fail(f"cannot read existing MASTER.md: {_e}")
            _proj = re.search(r"Project:\s*(.+)", _head)
            if _proj:
                _existing_name = _proj.group(1).strip().strip("*").strip()
                if " ".join(unicodedata.normalize(
                        "NFC", _existing_name).lower().split()) != \
                        " ".join(unicodedata.normalize(
                            "NFC", _proj_name).lower().split()):
                    if _opts.get("force"):
                        _w = (f"warning: --force overwrites MASTER of "
                              f"project '{trunc_mid(_existing_name, 80)}' "
                              f"with '{_proj_name}' (same slug)")
                        _shown_notes.add(_w)
                        warn(_w)
                    else:
                        fail(f"slug collision: existing MASTER belongs "
                             f"to project "
                             f"'{trunc_mid(_existing_name, 80)}', not "
                             f"'{_proj_name}'. Use a distinct project "
                             "name or --force to overwrite.")
            elif _opts.get("force"):
                _w = ("warning: --force overwrites MASTER.md with no "
                      "Project line (unknown ownership), hand edits in "
                      "it will be lost")
                _shown_notes.add(_w)
                warn(_w)
        for pg in _pages:
            _pf = os.path.join(_slug_dir, "pages", safe_slug(pg) + ".md")
            if os.path.isdir(_pf):
                fail(f"persist path is a directory where a file belongs: "
                     f"{_pf}, remove it and retry. Nothing was written.")
            if os.path.isfile(_pf) and not _is_link(_pf):
                try:
                    _full = read_full(_pf)
                except OSError:
                    _full = ""
                _mark = re.search(r"<!-- design-page: (.+?) -->", _full)
                if _mark and " ".join(unicodedata.normalize(
                        "NFC", _mark.group(1)).lower().split()) != \
                        " ".join(unicodedata.normalize(
                            "NFC", pg).lower().split()):
                    if _opts.get("force"):
                        _w = (f"warning: --force overwrites page override of "
                              f"'{trunc_mid(_mark.group(1), 80)}' with '{pg}' "
                              "(same slug)")
                        _shown_notes.add(_w)
                        warn(_w)
                    else:
                        fail(f"page slug collision: pages/{safe_slug(pg)}.md "
                             f"belongs to page '{trunc_mid(_mark.group(1), 80)}', not "
                             f"'{pg}'. Use a distinct page name or --force. "
                             "Nothing was written.")
                elif not _mark and _opts.get("force"):
                    _w = (f"warning: --force overwrites pages/{safe_slug(pg)}.md "
                          "with no design-page marker (unknown ownership), "
                          "hand edits in it will be lost")
                    _shown_notes.add(_w)
                    warn(_w)
        _ds_dir = _ds_pre
        _wrote_any = False
        _buffered = []
        # Share only across pages of this invocation, never across projects
        # or MCP calls. Each write still takes the normal journal/marker path.
        _batch = {"policy": _load_policy(), "products": {}}
        _recommendation(_pos[0], _batch)  # abstain before directory creation
        _chain_id = secrets.token_hex(16)
        _child_box = {}
        def _kill_child(signum, frame):
            _proc = _child_box.get("proc")
            if _proc is not None and _proc.poll() is None:
                try:
                    if os.name == "nt" or not hasattr(os, "killpg"):
                        _proc.kill()
                    else:
                        os.killpg(_proc.pid, 9)
                except OSError:
                    pass
            print("multi-page persist interrupted, the chain may be partly "
                  "written; re-run the whole command with --force and the "
                  "same --page/--tokens flags", file=sys.stderr)
            sys.exit(2)
        try:
            import signal as _signal
            _signal.signal(_signal.SIGTERM, _kill_child)
            _signal.signal(_signal.SIGINT, _kill_child)
        except (ValueError, OSError):
            pass
        # Hold the persist lock for the whole chain, not per child:
        # otherwise a concurrent persist can slip into the gap between
        # children (journal present but lock free) and interleave
        # generations. Children verify this lock is held (see below)
        # instead of acquiring it themselves. All argument and
        # pre-lock filesystem validation has already passed above, so
        # creating design-system/ and the lock file here cannot leave
        # side effects behind a refusal the parent could have made.
        if _is_link(_ds_pre) or (os.path.exists(_ds_pre)
                                       and not os.path.isdir(_ds_pre)):
            fail("design-system inside output-dir is a symlink or "
                 "not a directory, refusing to persist")
        try:
            os.makedirs(_ds_pre, exist_ok=True)
        except OSError as e:
            fail("cannot create design-system directory "
                 f"(check permissions/umask): {e}")
        if not os.access(_ds_pre, os.W_OK | os.X_OK):
            fail("design-system directory is not writable (check "
                 "permissions/umask), fix or remove it and retry")
        _lock_path = os.path.join(
            _ds_pre, ".persist-" + safe_slug(_proj_name) + ".lock")
        _chain_lock_fh = _open_lock(_lock_path)
        if not _try_lock(_chain_lock_fh):
            fail("another persist is running for this project, "
                 "retry in a moment")
        for idx, pg in enumerate(_pages):
            # Insert this child's --page before the real -- terminator
            # and, after the first child, drop only the real --tokens
            # flag tokens by index: a value that happens to read
            # --tokens (e.g. the output-dir name) is not the flag.
            sub = []
            for _j, _a in enumerate(_rest):
                if _j == _term_idx:
                    sub += ["--page", pg]
                if idx > 0 and _j in _tokens_idx:
                    continue
                sub.append(_a)
            if _term_idx is None:
                sub += ["--page", pg]
            if os.name == "nt":
                r = _windows_page(sub, (_chain_id, idx, tuple(_seen_slugs), _chain_lock_fh, _batch))
            else:
                env = dict(os.environ)
                for _k in list(env):
                    if _k.startswith("_DESIGN_INCLUDED") or _k == "_DESIGN_MULTI":
                        env.pop(_k, None)
                # Included-page list travels over an inherited pipe fd, not
                # env/files. That is not authentication: a same-user caller
                # can forge the payload (e.g. shell 3<payload-file). Trust
                # comes from the child verifying the parent holds the
                # persist lock (lock fd named in the payload, flock held),
                # and the pre-flip marker validation is the backstop that
                # keeps even a lock-holding forgery from silently mixing
                # generations. Payload is written and the write end closed
                # before spawn, so the child reads it to EOF.
                _payload = "\n".join(
                    ["design-chain-v2", _chain_id, str(idx), str(len(_pages)),
                     str(_chain_lock_fh.fileno())]
                    + list(_seen_slugs)).encode()
                _rfd, _wfd = os.pipe()
                os.write(_wfd, _payload)
                os.close(_wfd)
                env["_DESIGN_INCLUDED_FD"] = str(_rfd)
                _pass = (_rfd, _chain_lock_fh.fileno())
                try:
                    _proc = subprocess.Popen(
                        [sys.executable, "-I", "-X", "utf8", os.path.abspath(__file__), "system"] + sub,
                        env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                        text=True, encoding="utf-8", errors="replace",
                        pass_fds=_pass, start_new_session=True,
                        preexec_fn=_pdeath_preexec)
                finally:
                    os.close(_rfd)
                _child_box["proc"] = _proc
                _out, _err = _proc.communicate()
                _child_box["proc"] = None
                class _R:
                    pass
                r = _R()
                r.stdout, r.stderr, r.returncode = _out, _err, _proc.returncode
            for _ln in _esc_splitlines(r.stdout).splitlines():
                if _ln.startswith(("written:", "NOT written",
                                   "unchanged existing", "Token files",
                                   "warning:", "persisted under",
                                   "existing MASTER", "tokens.json already")):
                    if _ln not in _shown_notes:
                        _shown_notes.add(_ln)
                        _buffered.append(_ln)
                elif _ln.startswith(("Read MASTER.md once",
                                     "Note: generator")):
                    if "read-note" not in _shown_notes:
                        _shown_notes.add("read-note")
                        _buffered.append(_ln)
            for _ln in _esc_splitlines(r.stderr).splitlines():
                if _ln not in _shown_notes:
                    _shown_notes.add(_ln)
                    print(_ln, file=sys.stderr)
            if r.returncode == 0:
                _wrote_any = True
            elif r.returncode == 3:
                continue
            else:
                for _ln in _buffered:
                    print(_ln)
                if r.returncode not in (1, 2):
                    print("multi-page persist chain interrupted (child exit "
                          f"{r.returncode}), files may be mixed generations; "
                          "re-run the whole command with --force and the same "
                          "--page/--tokens flags", file=sys.stderr)
                sys.exit(r.returncode if r.returncode in (1, 2) else 2)
        _unchanged = [ln for ln in _buffered
                      if ln.startswith("unchanged existing")]
        for _ln in _buffered:
            if _ln.startswith("NOT written") and _wrote_any:
                continue
            if _ln.startswith("unchanged existing") and _ln != _unchanged[-1]:
                continue
            if _ln.startswith("unchanged existing") and len(_ln) > 300:
                _ln = _ln[:300] + "..."
            print(_ln)
        if _opts.get("tokens", "").lower() == "dtcg" \
                and os.path.isfile(os.path.join(
                    _ds_dir, safe_slug(_proj_name), "tokens.css")):
            warn("warning: tokens.css from a previous css export remains, "
                 "delete it if dtcg is now the source")
        if not _wrote_any:
            if not any(ln.startswith("NOT written") for ln in _buffered):
                print("NOT written: files already exist. Read the existing "
                      "MASTER.md first, back up hand edits, then pass "
                      "--force only if you mean to overwrite MASTER, page "
                      "overrides and tokens together.")
            sys.exit(1)
        return
    if _pages:
        if _term_idx is not None:
            args = (_rest[:_term_idx] + ["--page", _pages[0]]
                    + _rest[_term_idx:])
        else:
            args = _rest + ["--page", _pages[0]]
    else:
        args = _rest
    _included_pages = set()
    _chain_id = ""
    _chain_idx = -1
    _chain_total = 0
    _chain_lock_fd = None
    _in_multi_chain = False
    # Internal multi-page protocol: payload arrives on an inherited pipe
    # fd. Env vars or files alone (the old _DESIGN_INCLUDED_FILE/_TOKEN
    # scheme) are ignored, but the pipe payload itself is forgeable by
    # any same-user caller who sets _DESIGN_INCLUDED_FD to a prepared
    # fd, so chain membership is only trusted once the persist lock is
    # verified held by the parent (at lock acquisition below); until
    # then _in_multi_chain is provisional. A payload without a held
    # parent lock is demoted to an ordinary single persist, which
    # restores the stale guard and keeps exit 3 unreachable for it.
    for _k in list(os.environ):
        if _k.startswith("_DESIGN_INCLUDED") and _k != "_DESIGN_INCLUDED_FD":
            os.environ.pop(_k, None)
    os.environ.pop("_DESIGN_MULTI", None)
    _inc_fd = os.environ.pop("_DESIGN_INCLUDED_FD", "")
    _payload_fd = None
    # Bound digit length before int(): an absurd fd/index must demote
    # to an ordinary persist, not raise OverflowError/ValueError
    # (int-max-str-digits) as a traceback. Real fds fit a C int.
    _batch = None
    if _windows_chain is not None:
        _chain_id, _chain_idx, slugs, _owner, _batch = _windows_chain
        _included_pages = set(slugs)
        _chain_total = len(slugs)
        _in_multi_chain = True
    elif os.name != "nt" and re.fullmatch(r"[0-9]{1,10}", _inc_fd) \
            and 2 < int(_inc_fd) <= 2147483647:
        _payload_fd = int(_inc_fd)
        try:
            _fd = int(_inc_fd)
            os.set_blocking(_fd, False)
            _chunks = []
            while True:
                try:
                    _chunk = os.read(_fd, 65536)
                except BlockingIOError:
                    break
                if not _chunk:
                    break
                _chunks.append(_chunk)
                if sum(len(c) for c in _chunks) > 65536:
                    break
            os.close(_fd)
            _lines = b"".join(_chunks).decode("utf-8", "ignore").splitlines()
            # Real chains always have 2-20 pages and list every page
            # slug exactly once, each a slug safe_slug would produce;
            # a payload breaking those invariants is not one. The
            # lock fd is a distinct inherited fd, never the payload
            # pipe itself (that number is closed below and could be
            # reused by the child's own lock open).
            _slugs = [t.strip() for t in _lines[5:]] \
                if len(_lines) >= 5 else []
            if len(_lines) >= 5 and _lines[0] == "design-chain-v2" \
                    and re.fullmatch(r"[0-9a-f]{32}", _lines[1]) \
                    and re.fullmatch(r"[0-9]{1,3}", _lines[2]) \
                    and re.fullmatch(r"[0-9]{1,3}", _lines[3]) \
                    and 0 <= int(_lines[2]) < int(_lines[3]) <= 20 \
                    and int(_lines[3]) >= 2 \
                    and len(_slugs) == int(_lines[3]) \
                    and len(set(_slugs)) == len(_slugs) \
                    and all(t and t == safe_slug(t) for t in _slugs) \
                    and (_lines[4] == "-" or (
                        re.fullmatch(r"[0-9]{1,10}", _lines[4])
                        and 2 < int(_lines[4]) <= 2147483647
                        and int(_lines[4]) != _payload_fd)):
                _in_multi_chain = True
                _chain_id = _lines[1]
                _chain_idx = int(_lines[2])
                _chain_total = int(_lines[3])
                _chain_lock_fd = (int(_lines[4])
                                  if _lines[4] != "-" else None)
                _included_pages = set(_slugs)
        except (OSError, OverflowError, ValueError):
            _included_pages = set()
            _in_multi_chain = False
            _chain_lock_fd = None
    _chain_last = _in_multi_chain and _chain_idx == _chain_total - 1
    opts, pos = parse_args(args,
        {"project": ["--project-name", "-p"], "output": ["--output-dir", "-o"],
         "page": ["--page"], "tokens": ["--tokens"],
         "variance": ["--variance"], "motion": ["--motion"],
         "density": ["--density"], "lang": ["--lang"], "brand": ["--brand"]},
        {"persist": ["--persist"], "force": ["--force"]})
    if len(pos) != 1:
        fail('usage: design.py system "<product> <industry> <keywords>" [-p Name] [--persist --output-dir <root>]')
    check_text(pos[0], "query")
    if not pos[0].strip():
        fail("query must not be empty")
    if pos[0].lstrip().startswith("-"):
        fail("query must not start with a dash")
    for key in ("project", "page"):
        if key in opts:
            check_text(opts[key], key, 100)
            if opts[key].strip().startswith("-"):
                fail(f"{key} must not start with a dash")
    if not opts.get("persist") and any(k in opts for k in ("page", "output", "force")):
        fail("--page, --output-dir and --force require --persist")
    if opts.get("persist") and "project" not in opts:
        fail("--persist requires -p <Project Name> so the slug is stable across sessions")
    if _in_multi_chain and ("page" not in opts
                            or safe_slug(opts["page"]) not in _included_pages):
        # A real chain child always carries one of the included pages.
        _in_multi_chain = False
        _chain_last = False
        _chain_id = ""
        _included_pages = set()
    for key, val in opts.items():
        if isinstance(val, str) and not val.strip():
            fail(f"empty value for {key} is not allowed")
    if "lang" in opts:
        opts["lang"] = opts["lang"].lower()
        if opts["lang"] in ("zh-hans", "zh-hant"):
            opts["lang"] = "zh-" + opts["lang"][3:].capitalize()
    if "lang" in opts and not re.fullmatch(r"[a-z]{2,3}(-[A-Za-z]{2,8})*", opts["lang"]):
        fail(f"invalid --lang value: {opts['lang']!r}")
    if "lang" in opts and not opts["lang"].lower().startswith("zh"):
        tip("warning: upstream --lang only selects CJK pairing for zh-Hans/zh-Hant, "
             "other values have no effect")
    if opts.get("lang", "").lower().startswith("zh") and \
            opts["lang"].lower() not in ("zh-hans", "zh-hant", "zh-tw",
                                          "zh-cn", "zh-hk", "zh-hans-cn"):
        tip("warning: for Chinese interfaces use --lang zh-Hans or zh-Hant, "
              "other zh values may not select a CJK font pairing.")
    if "tokens" in opts:
        opts["tokens"] = opts["tokens"].lower()
    if "tokens" in opts and opts["tokens"] not in ("dtcg", "css"):
        fail("tokens must be dtcg, css or designmd")
    if "brand" in opts:
        opts["brand"] = _normalize_brand_hex(opts["brand"])
    for key in ("variance", "motion", "density"):
        if key in opts and not (re.fullmatch(r"[0-9]{1,3}", opts[key]) and 1 <= int(opts[key]) <= 10):
            fail(f"{key} must be 1-10")
    if opts.get("persist"):
        if "output" not in opts:
            fail("--persist requires --output-dir <existing project root>")
        root = os.path.realpath(opts["output"])
        if root != os.path.abspath(opts["output"]):
            warn(f"warning: --output-dir resolves through a symlink to {root}")
        if not os.path.isdir(root):
            fail(f"--output-dir is not an existing directory: {opts['output']}")
        _problem = _persist_root_problem(root)
        if _problem:
            fail(_problem)
        if os.path.basename(root).lower() == "design-system":
            fail("--output-dir is named design-system, pass the project "
                 "root above it so files land in <root>/design-system/")
        if os.path.isfile(os.path.join(root, "MASTER.md")):
            fail("--output-dir contains a MASTER.md, it looks like a "
                 "generated slug directory, pass the project root above "
                 "design-system/")
        _parts = [pt.lower() for pt in Path(root).parts]
        if "design-system" in _parts:
            _idx = len(_parts) - 1 - _parts[::-1].index("design-system")
            _ds_ancestor = str(Path(*Path(root).parts[:_idx + 1]))
            if any(os.path.isfile(os.path.join(_ds_ancestor, d, "MASTER.md"))
                   for d in (os.listdir(_ds_ancestor)
                             if os.path.isdir(_ds_ancestor) else [])):
                fail("--output-dir is inside a generated design-system "
                     "tree, pass the project root above it")
        if os.path.basename(root) in ("src", "components", "app", "pages"):
            warn(f"warning: --output-dir looks like a source subdirectory ({root}), "
                  "persisted files may not be found from the project root")
        ds = os.path.join(root, "design-system")
        if os.path.exists(ds) and not os.path.isdir(ds):
            fail("design-system inside output-dir exists and is not a directory")
        slug_dir_pre = os.path.join(ds, safe_slug(opts.get("project", "")))
        _pre_dirs = [slug_dir_pre, os.path.join(slug_dir_pre, "pages")]
        for pre in _pre_dirs:
            if os.path.exists(pre) and not os.path.isdir(pre):
                fail(f"persist path exists and is not a directory: {pre}")
            if os.path.isdir(pre) and not os.access(pre, os.W_OK | os.X_OK):
                fail(f"persist directory is not writable: {pre}, fix permissions and retry")
        _pre_files = ["MASTER.md", ".generation", "tokens.css", "tokens.json"]
        if "page" in opts:
            _pre_files.append(os.path.join("pages", safe_slug(opts["page"]) + ".md"))
        for pre in _pre_files:
            full_pre = os.path.join(slug_dir_pre, pre)
            if os.path.isdir(full_pre):
                fail(f"persist path is a directory where a file belongs: "
                     f"{full_pre}, remove it and retry")
        for _link_name in ("MASTER.md", "tokens.css", "tokens.json"):
            _link_path = os.path.join(slug_dir_pre, _link_name)
            if _is_link(_link_path):
                _target = os.path.realpath(_link_path)
                if not _within_root(_target, root):
                    fail(f"persist file is a symlink escaping the project: "
                         f"{_link_path}, remove it and retry")
        _pages_pre = os.path.join(slug_dir_pre, "pages")
        if os.path.isdir(_pages_pre):
            for _fn in os.listdir(_pages_pre):
                _link_path = os.path.join(_pages_pre, _fn)
                if _is_link(_link_path) and not _within_root(os.path.realpath(_link_path), root):
                    fail(f"persist file is a symlink escaping the project: "
                         f"{_link_path}, remove it and retry")
        if "page" in opts:
            _page_pre = os.path.join(slug_dir_pre, "pages",
                                     safe_slug(opts["page"]) + ".md")
            if os.path.isfile(_page_pre) and not _is_link(_page_pre):
                try:
                    _full = read_full(_page_pre)
                except OSError:
                    _full = ""
                _mark = re.search(r"<!-- design-page: (.+?) -->", _full)
                if _mark and " ".join(unicodedata.normalize(
                        "NFC", _mark.group(1)).lower().split()) != \
                        " ".join(unicodedata.normalize(
                            "NFC", opts["page"]).lower().split()):
                    if opts.get("force"):
                        warn(f"warning: --force overwrites page override of "
                             f"'{trunc_mid(_mark.group(1), 80)}' with '{opts['page']}' "
                             "(same slug)")
                    else:
                        fail(f"page slug collision: pages/"
                             f"{safe_slug(opts['page'])}.md belongs to page "
                             f"'{trunc_mid(_mark.group(1), 80)}', not '{opts['page']}'. "
                             "Use a distinct page name or --force.")
                elif not _mark and opts.get("force"):
                    warn(f"warning: --force overwrites pages/{safe_slug(opts['page'])}.md "
                         "with no design-page marker (unknown ownership), "
                         "hand edits in it will be lost")
        existing_master = os.path.join(slug_dir_pre, "MASTER.md")
        if os.path.isfile(existing_master) and not _is_link(existing_master):
            try:
                head = read_full(existing_master, 600)
            except OSError as e:
                fail(f"cannot read existing MASTER.md: {e}")
            proj = re.search(r"Project:\s*(.+)", head)
            if proj:
                existing_name = proj.group(1).strip().strip("*").strip()
                if " ".join(unicodedata.normalize("NFC", existing_name).lower().split()) != " ".join(unicodedata.normalize("NFC", opts.get("project", "")).lower().split()):
                    if opts.get("force"):
                        warn(f"warning: --force overwrites MASTER of project "
                             f"'{trunc_mid(existing_name, 80)}' with '{opts.get('project')}' (same slug)")
                    else:
                        fail(f"slug collision: existing MASTER belongs to project "
                             f"'{trunc_mid(existing_name, 80)}', not '{opts.get('project')}'. "
                             "Use a distinct project name or --force to overwrite.")
                elif opts.get("force"):
                    warn("warning: --force regenerates MASTER.md, hand edits "
                         "in it will be lost; back them up first if needed")
            elif opts.get("force"):
                warn("warning: --force overwrites MASTER.md with no Project "
                     "line (unknown ownership), hand edits in it will be lost")
        if _is_link(ds):
            fail("design-system inside output-dir is a symlink, refusing to persist")
        if os.path.isdir(ds):
            for dirpath, dirnames, _ in os.walk(ds):
                for d in dirnames:
                    full = os.path.join(dirpath, d)
                    if _is_link(full):
                        fail(f"symlink inside design-system: {full}, refusing to persist")
        opts["output"] = root
    for _k in ("project", "page"):
        if _k in opts:
            _base = opts[_k].strip().split(".")[0].lower()
            if _base in ("con", "prn", "aux", "nul") or \
                    re.fullmatch(r"(com|lpt)[1-9]", _base):
                fail(f"{_k} name is a Windows reserved name, choose another")
            if not any(c.isalnum() for c in opts[_k]):
                fail(f"{_k} name has no letters or digits, use a textual name")
    # Persist may still be refused (existing MASTER, mixed generation,
    # interrupted journal); recommendation tips are useless then, so
    # buffer them and flush only once files were actually written.
    # Refusal messages and exit codes stay exactly as before.
    global _TIP_BUFFER
    if opts.get("persist") and _batch is None:
        _TIP_BUFFER = []
    policy, plan = _recommendation(pos[0], _batch)
    if opts.get("brand"):
        tip(f"brand: {opts['brand']} (OKLCH tonal palette & WCAG contrast derivation)")
    still = "motion" in plan["avoid"]
    if still and opts.get("motion"):
        tip("warning: explicit no-motion requirement overrides --motion")
    if CJK.search(pos[0]) and "lang" not in opts:
        opts["lang"] = "zh-Hant" if lang_key("", pos[0]) == "hant" else "zh-Hans"

    def snapshot():
        snap = {}
        base = os.path.join(opts.get("output", ""), "design-system",
                            safe_slug(opts.get("project", "")))
        if opts.get("persist") and os.path.isdir(base):
            for dirpath, _, files in os.walk(base):
                for fn in files:
                    if fn.startswith(".design-probe-") or fn.startswith(".persist-"):
                        continue
                    full = os.path.join(dirpath, fn)
                    try:
                        st = os.lstat(full)
                        snap[full] = (st.st_mtime_ns, st.st_size)
                    except OSError:
                        pass
        return snap
    # Only a snapshot taken under the lock can be used for comparison.
    before = {}
    lock_fh = None
    _pending_path = None
    _stored_gen = None
    _chain_match = False
    def chain_alarm():
        """Directory chain swapped for a symlink (TOCTOU after precheck)
        or escaping the project root. Returns the offending path."""
        if not opts.get("persist"):
            return None
        _root = opts["output"]
        _ds = os.path.join(_root, "design-system")
        _slug = os.path.join(_ds, safe_slug(opts.get("project", "")))
        for _p in (_ds, _slug, os.path.join(_slug, "pages")):
            if _is_link(_p):
                return _p
            if os.path.exists(_p):
                if not _within_root(os.path.realpath(_p), _root):
                    return _p
        return None
    def stale_message(stale_files, slug_dir):
        _rels = sorted(os.path.relpath(f, slug_dir) for f in stale_files)
        _shown = ", ".join(trunc_mid(r, 120) for r in _rels[:10])
        if len(_rels) > 10:
            _shown += f", and {len(_rels) - 10} more"
        _subdir = [r for r in _rels
                   if r.startswith("pages" + os.sep)
                   and os.sep in r[len("pages" + os.sep):]]
        _msg = ("force would leave stale files from the previous "
                f"generation: {_shown}. ")
        if _subdir:
            _msg += ("Files in a pages/ subdirectory ("
                     + ", ".join(trunc_mid(r, 120) for r in _subdir[:5])
                     + ") cannot be regenerated by --page; delete them or "
                     "move them out of pages/ first, no --page flag matches "
                     "them. ")
        if len(_subdir) < len(_rels):
            _msg += ("For the rest, delete them or re-run with --force plus "
                     "the matching --page/--tokens flags. ")
        _msg += "Nothing was written except possibly the lock file."
        return _msg
    if opts.get("persist"):
        try:
            os.makedirs(os.path.join(opts["output"], "design-system"), exist_ok=True)
        except OSError as e:
            fail(f"cannot create design-system directory (check permissions/umask): {e}")
        if not os.access(os.path.join(opts["output"], "design-system"), os.W_OK | os.X_OK):
            fail("design-system directory is not writable (check permissions/umask), "
                 "fix or remove it and retry")
        _alarm = chain_alarm()
        if _alarm:
            fail(f"persist directory is a symlink or escapes the project: "
                 f"{trunc_mid(_alarm, 200)}, refusing to persist. "
                 "Nothing was written.")
        lock_path = os.path.join(opts["output"], "design-system",
                                 ".persist-" + safe_slug(opts.get("project", "")) + ".lock")
        _pending_path = os.path.join(
            opts["output"], "design-system",
            ".persist-" + safe_slug(opts.get("project", "")) + ".pending")
        if _windows_chain is None:
            lock_fh = _open_lock(lock_path)
            _lock_acquired = _try_lock(lock_fh)
        if _windows_chain is not None:
            if not _in_multi_chain or not os.path.samestat(
                    os.fstat(_owner.fileno()), os.lstat(lock_path)):
                fail("persist lock changed during multi-page write")
            lock_fh = _owner
        elif _in_multi_chain and not _lock_acquired:
            import fcntl
            # Someone holds the lock. Trust chain membership only if
            # the payload's lock fd is the very open file description
            # holding it: the parent flocked it for the whole chain
            # and passes that fd down. Matching the lock file's inode
            # is not enough, a fresh O_RDONLY open (or a hardlink) of
            # the same file matches the inode while someone else
            # holds the lock, and a closed fd number reused by our
            # own lock open matches it too. So, after the inode
            # check, probe the inherited fd with flock LOCK_EX|NB:
            # on the holder's own OFD that succeeds (the lock is
            # already exclusive there), on any separate OFD it fails
            # while the holder holds it. Never LOCK_UN or LOCK_SH on
            # it, either would release or downgrade the parent's
            # lock, and keep the fd open for the whole persist.
            _parent_holds = False
            if _chain_lock_fd is not None \
                    and _chain_lock_fd != _payload_fd \
                    and _chain_lock_fd != lock_fh.fileno():
                try:
                    _fst = os.fstat(_chain_lock_fd)
                    _lst = os.lstat(lock_path)
                    import stat as _stat
                    if _stat.S_ISREG(_fst.st_mode) \
                            and (_fst.st_dev, _fst.st_ino) \
                            == (_lst.st_dev, _lst.st_ino):
                        fcntl.flock(_chain_lock_fd,
                                    fcntl.LOCK_EX | fcntl.LOCK_NB)
                        _parent_holds = True
                except (OSError, OverflowError, ValueError):
                    _parent_holds = False
            lock_fh.close()
            lock_fh = None
            if not _parent_holds:
                fail("another persist is running for this project, "
                     "retry in a moment")
        elif _in_multi_chain and _lock_acquired:
            # Nobody held the lock, so no parent chain is running:
            # the payload was forged or stale. Demote to an ordinary
            # single persist under our own lock; the stale/journal
            # guards then apply in full and exit 3 is unreachable.
            _in_multi_chain = False
            _chain_last = False
            _chain_id = ""
            _included_pages = set()
        elif not _lock_acquired:
            fail("another persist is running for this project, "
                 "retry in a moment")
        before = snapshot()
    pre_fingerprint = None
    if opts.get("persist"):
        _lang = lang_key(opts.get("lang", ""), pos[0], opts.get("project", ""))
        _dial = lambda k: str(int(opts[k])) if k in opts else ""
        _data_hash = _catalog_digest(_batch)
        pre_fingerprint = hashlib.sha256("|".join([
            " ".join(t.strip(".,;:!?\"\'") for t in pos[0].lower().split(" ")
                     if t.strip(".,;:!?\"\'")),
            safe_slug(opts.get("project", "")), _lang,
            _dial("variance"), _dial("motion"), _dial("density"),
            opts.get("brand", ""),
            _data_hash[:16], policy.REVISION, json.dumps(plan, sort_keys=True)]).encode()).hexdigest()[:16]
        if _batch is not None and _batch.get("fingerprint", pre_fingerprint) != pre_fingerprint:
            fail("generation inputs changed during multi-page save; retry the whole command")
        _slug_dir = os.path.join(opts["output"], "design-system",
                                 safe_slug(opts.get("project", "")))
        _fp = os.path.join(_slug_dir, ".generation")
        _existing = [f for f in (os.path.join(_slug_dir, "MASTER.md"),)
                     if os.path.isfile(f)]
        _pages = os.path.join(_slug_dir, "pages")
        if os.path.isdir(_pages):
            for _dp, _, _fs in os.walk(_pages):
                _existing += [os.path.join(_dp, f) for f in _fs
                              if f.lower().endswith(".md")
                              and os.path.isfile(os.path.join(_dp, f))]
        _existing += [os.path.join(_slug_dir, f) for f in
                      ("tokens.css", "tokens.json")
                      if os.path.isfile(os.path.join(_slug_dir, f))]
        _alarm = chain_alarm()
        if _alarm:
            fail(f"persist directory is a symlink or escapes the project: "
                 f"{trunc_mid(_alarm, 200)}, refusing to persist. "
                 "Nothing was written.")
        _stored = None
        if os.path.isfile(_fp) and not _is_link(_fp):
            try:
                # Bounded: a huge or swapped-in .generation must not
                # be loaded whole; oversized counts as mismatched.
                _gen_raw = read_full(_fp, 4097)
                _stored = (_gen_raw.strip() or None) \
                    if len(_gen_raw) <= 4096 else "\x00oversized"
            except OSError:
                _stored = None
        _stored_gen = _stored
        _included = {os.path.join(_pages, _pg + ".md")
                     for _pg in _included_pages}
        if "page" in opts:
            _included.add(os.path.join(
                _pages, safe_slug(opts["page"]) + ".md"))
        if opts.get("tokens") == "css":
            _included.add(os.path.join(_slug_dir, "tokens.css"))
            _included.add(os.path.join(_slug_dir, "tokens.json"))
        elif opts.get("tokens") == "dtcg":
            _included.add(os.path.join(_slug_dir, "tokens.json"))
        _uncovered = [f for f in _existing
                      if not f.endswith("MASTER.md") and f not in _included]
        _covers_all = not _uncovered
        # Interrupted-persist journal: written before upstream runs and
        # removed only after a fully successful persist (generation flip
        # included). A kill anywhere in between leaves it behind, and a
        # journal whose target differs from .generation means the files
        # may be mixed generations until a covering --force rewrites all.
        _pending = None
        if _pending_path and os.path.lexists(_pending_path):
            if _is_link(_pending_path) \
                    or not os.path.isfile(_pending_path):
                _pending = {"fp": None, "chain": None, "bad": True}
            else:
                try:
                    _pl = read_full(_pending_path, 4096).splitlines()
                    if _pl and re.fullmatch(r"[0-9a-f]{16}", _pl[0].strip()):
                        _pending = {"fp": _pl[0].strip(),
                                    "chain": _pl[1].strip()
                                    if len(_pl) > 1 else None,
                                    "bad": False}
                    else:
                        _pending = {"fp": None, "chain": None, "bad": True}
                except OSError:
                    _pending = {"fp": None, "chain": None, "bad": True}
        _chain_match = bool(_in_multi_chain and _pending
                            and not _pending["bad"]
                            and _pending["chain"] == _chain_id
                            and _pending["fp"] == pre_fingerprint)
        _interrupted = bool(_pending and (_pending["bad"]
                                          or _pending["fp"] != _stored))
        if not _existing and not os.path.isdir(_slug_dir):
            _interrupted = False
        if _interrupted and not _chain_match \
                and not (opts.get("force") and _covers_all):
            if opts.get("force") and _uncovered:
                fail(stale_message(_uncovered, _slug_dir))
            _journal_note = ""
            if _pending_path and os.path.isdir(_pending_path) \
                    and not _is_link(_pending_path):
                _journal_note = (" The journal path is a directory: a "
                                 "covering --force removes it if empty; "
                                 "if it is not empty, inspect and remove "
                                 "that directory manually first.")
            fail("a previous persist for this project was interrupted "
                 "(killed or failed part-way), so existing files may be "
                 "mixed generations. Nothing was written. Back up hand "
                 "edits, then re-run with --force plus --page/--tokens "
                 "flags covering every existing page and token file, or "
                 "delete the slug directory." + _journal_note)
        # Per-file generation markers: a marked file disagreeing with
        # .generation is mixed-generation evidence even without a journal.
        # Only exact comment-form markers count (MARKER_RE), so a quoted
        # mention in a hand note does not false-alarm. tokens.json has
        # no marker and a marker past the 10MB read cap is unseen;
        # both are documented limits, not evidence of purity. A symlink
        # inside the project is judged by its target's markers, not
        # skipped: an old-generation file behind a symlink is still
        # old-generation content the reader will open. A symlink whose
        # target escapes the project or is not a regular file cannot
        # be judged and counts as mismatched. (A covering --force
        # replaces the symlink itself, so covered files stay exempt
        # here and are rechecked after writing, before the flip.)
        def _marker_state(_path):
            if _is_link(_path):
                _target = os.path.realpath(_path)
                _inside = _within_root(_target, opts["output"])
                if not _inside or not os.path.isfile(_target):
                    return [], True
                _path = _target
            elif not os.path.isfile(_path):
                return [], os.path.lexists(_path)
            try:
                return MARKER_RE.findall(read_full(_path)), False
            except OSError:
                return [], True
        _mismatched = []
        for _f in _existing:
            _marks, _bad_link = _marker_state(_f)
            if _bad_link or (_marks and any(m != _stored for m in _marks)):
                if _chain_match and not _bad_link and _marks and all(
                        m in (_stored, pre_fingerprint) for m in _marks):
                    continue
                if opts.get("force") and (_f.endswith("MASTER.md")
                                          or _f in _included):
                    continue
                _mismatched.append(_f)
        if _mismatched:
            fail("existing files are mixed generations (their generation "
                 "markers disagree with .generation): "
                 + ", ".join(trunc_mid(os.path.relpath(f, _slug_dir), 120)
                             for f in sorted(_mismatched)[:10])
                 + ". Nothing was written. Back up hand edits, then re-run "
                 "with --force plus --page/--tokens flags covering every "
                 "existing page and token file, or delete the slug "
                 "directory.")
        if _existing and _stored != pre_fingerprint and not _chain_match:
            if opts.get("force"):
                if _uncovered:
                    fail(stale_message(_uncovered, _slug_dir))
            else:
                fail("existing design-system files belong to a different or "
                     "unknown generation (query/lang/dials changed, or "
                     "fingerprint missing). Nothing was written except possibly the lock file. Back up hand "
                     "edits, then re-run with --force and the same --page/"
                     "--tokens flags, or delete the slug directory.")
        _alarm = chain_alarm()
        if _alarm:
            fail(f"persist directory is a symlink or escapes the project: "
                 f"{trunc_mid(_alarm, 200)}, refusing to persist. "
                 "Nothing was written.")
        # A journal path that is a directory blocks the atomic replace,
        # which used to make the covering --force remedy itself fail.
        # Reaching this write means recovery was authorised (covering
        # --force, chain continuation, or no existing files), so remove
        # an empty directory there; a non-empty one is never deleted
        # for the user, the message names the manual step instead.
        if _pending_path and os.path.isdir(_pending_path) \
                and not _is_link(_pending_path):
            try:
                os.rmdir(_pending_path)
            except OSError:
                fail("persist journal path is a non-empty directory: "
                     f"{trunc_mid(_pending_path, 200)}. Inspect and "
                     "remove that directory manually, then re-run with "
                     "--force plus --page/--tokens flags covering every "
                     "existing page and token file. Nothing was written.")
        # The matching in-flight chain already has a durable journal.
        # Never skip initial creation, recovery or the final marker checks.
        if not _chain_match:
            try:
                atomic_write_text(
                    _pending_path,
                    pre_fingerprint + "\n"
                    + (_chain_id if _in_multi_chain else "-") + "\n")
            except OSError as e:
                fail(f"cannot write persist journal safely: {e}")
    # A token export and its diagnostics must describe the same model.
    # The isolated worker can return both renderings in one response.
    payload = dict(plan=plan, opts=opts)
    if opts.get("page") and pre_fingerprint:
        payload["fingerprint"] = pre_fingerprint
    diagnostics = bool(opts.get("tokens") and not opts.get("persist"))
    if diagnostics:
        payload["warnings"] = True
    if _batch is not None:
        if "system" in _batch:
            payload["cached"] = _batch["system"]
        else:
            payload["share"] = True
    r = run_capture("recommend.py", [], payload=json.dumps(payload))
    persist_css = opts.get("tokens") == "css" and opts.get("persist") and opts.get("brand")
    brand_css = ""
    if not r.returncode and (diagnostics or payload.get("share") or persist_css):
        try:
            packet = json.loads(r.stdout)
            r.stdout = packet["output"] + "\n"
            if persist_css:
                brand_css = packet["brand_css"]
                if not isinstance(brand_css, str) or not brand_css:
                    raise ValueError("missing brand CSS")
            if diagnostics:
                warning_markdown = _esc_splitlines(packet["markdown"])
            if payload.get("share"):
                _batch.update(system=packet["system"], fingerprint=pre_fingerprint)
        except (TypeError, KeyError, ValueError):
            fail("invalid response from generation worker; run validate")
    out = re.sub(r"/\* === \w+ === \*/\s*:root \{\s*\}\n?", "",
                 _esc_splitlines(r.stdout))
    out = out.replace("Do not edit directly - modify tokens.json instead",
                      "Regenerated from the design query, hand edits are overwritten")
    if opts.get("persist") and r.returncode == 0:
        _alarm = chain_alarm()
        if _alarm:
            # Directory chain was swapped for a symlink while upstream
            # ran: writes may have landed outside the project. Never
            # report success, do not flip .generation, keep the journal
            # so the next persist is blocked until a covering --force.
            print(f"error: persist directory became a symlink or escaped "
                  f"the project during persist: {trunc_mid(_alarm, 200)}. "
                  "Files may have been written outside the project; "
                  "inspect and remove the symlink, then re-run with "
                  "--force covering every existing page and token file.",
                  file=sys.stderr)
            sys.exit(2)
        after = snapshot()
        written = sorted(f for f in after if before.get(f) != after[f])
        unchanged = sorted(f for f in before if f in after and before[f] == after[f])
        for _f in written:
            if _is_link(_f) and not _within_root(os.path.realpath(_f), opts["output"]):
                print(f"error: written file is a symlink escaping the "
                      f"project: {trunc_mid(_f, 200)}. Inspect it, remove "
                      "the symlink, then re-run with --force covering "
                      "every existing page and token file.",
                      file=sys.stderr)
                sys.exit(2)
        # Upstream lines are quoted, not wrapper claims: drop any
        # that start with a wrapper status prefix (a newline in the
        # output-dir path could otherwise forge a 'written:' line
        # through the upstream path echo) and escape controls.
        keep = [disp(ln) for ln in (out + _esc_splitlines(r.stderr)).splitlines()
                if ("MASTER.md" in ln or "pages/" in ln
                    or "pages\\" in ln
                    or "override" in ln.lower())
                and not ln.lstrip().startswith(
                    ("written:", "NOT written", "warning:",
                     "unchanged existing", "persisted under",
                     "existing MASTER", "tokens.json already"))]
        print("\n".join(dict.fromkeys(keep)) if keep else
              f"persisted under {disp(opts['output'])}/design-system/")
        for f in written:
            print(f"written: {disp(f)}")
        fingerprint = pre_fingerprint
        for css in written:
            if css.endswith("tokens.css") and not _is_link(css) \
                    and os.path.getsize(css) < 1024 * 1024:
                # Full-file read or skip: rewriting a capped prefix
                # would truncate the tail if the file grew meanwhile.
                txt = _read_for_rewrite(css, 1024 * 1024)
                if txt is None:
                    continue
                cleaned = re.sub(r"/\* === \w+ === \*/\s*:root \{\s*\}\n?", "", txt)
                cleaned = cleaned.replace(
                    "Do not edit directly - modify tokens.json instead",
                    "Regenerated from the design query, hand edits are overwritten")
                cleaned = re.sub(r"(?m)^/\* design-generation: [0-9a-f]{16} \*/\n?",
                                 "", cleaned)
                if brand_css and "--color-brand-500:" not in cleaned:
                    cleaned = cleaned.rstrip("\n") + "\n\n" + brand_css + "\n"
                cleaned = _craft_css_append(cleaned, still).rstrip("\n") + \
                    f"\n/* design-generation: {fingerprint} */\n"
                if cleaned != txt:
                    try:
                        atomic_write_text(css, cleaned)
                    except OSError as e:
                        fail(f"cannot finalize tokens.css atomically: {e}. "
                             "Persist may be mixed generations; re-run "
                             "with --force covering every existing file.")
        # Upstream writes tokens.json itself, so under a strict umask
        # it lands mode 000 while every wrapper-written content file
        # is 600. Fix the mode on the regular file only, never
        # through a symlink (finalize_generation refuses those).
        for _tj in written:
            if os.path.basename(_tj) != "tokens.json":
                continue
            try:
                _fd = os.open(_tj, os.O_RDONLY
                              | getattr(os, "O_NOFOLLOW", 0)
                              | getattr(os, "O_NONBLOCK", 0))
                try:
                    import stat as _stat
                    if hasattr(os, "fchmod") and _stat.S_ISREG(os.fstat(_fd).st_mode):
                        os.fchmod(_fd, 0o600)
                finally:
                    os.close(_fd)
            except OSError:
                pass
            # Craft scale into the DTCG file upstream just wrote
            # (written files only, regular file, bounded read; an
            # unparseable file is left exactly as upstream left it).
            if not _is_link(_tj):
                _tj_text = _read_for_rewrite(_tj, 1024 * 1024)
                if _tj_text is not None:
                    try:
                        _tj_data = json.loads(_tj_text)
                    except ValueError:
                        _tj_data = None
                    if isinstance(_tj_data, dict) and \
                            "duration" not in _tj_data:
                        try:
                            atomic_write_text(
                                _tj, json.dumps(
                                    _craft_dtcg_inject(_tj_data, still),
                                    indent=2, ensure_ascii=False) + "\n")
                        except OSError as e:
                            fail(f"cannot finalize tokens.json atomically: {e}. "
                                 "Persist may be mixed generations; re-run "
                                 "with --force covering every existing file.")
        master_written = any(f.endswith("MASTER.md") for f in written)
        master_unchanged = [f for f in unchanged if f.endswith("MASTER.md")]
        written_master = [f for f in written if f.endswith("MASTER.md")]
        written_page = [f for f in written if _in_pages_dir(f)]
        slug = safe_slug(opts.get("project", ""))
        candidate = os.path.join(opts["output"], "design-system", slug)
        slug_dir = (os.path.dirname(written_master[0]) if written_master else
                    os.path.dirname(os.path.dirname(written_page[0])) if written_page else
                    candidate if os.path.isdir(candidate) else None)
        same_generation = (_stored_gen == fingerprint or _chain_match)
        def finalize_generation():
            """Flip .generation last (atomically) and clear the journal.
            Chain-intermediate children do neither: the journal and the
            old .generation stay until the last page lands, so a kill
            mid-chain is detected by the next persist instead of looking
            like a completed generation change."""
            if _in_multi_chain and not _chain_last:
                return
            # A restored timestamp or a same-size edit can defeat a metadata
            # check. Rehash all bytes before publishing or clearing the journal.
            if _batch is not None:
                _catalog_digest(_batch, verify=True)
            # Pre-flip validation, the backstop against a forged chain
            # payload or a file swapped in mid-run: every existing
            # file's marker must already match the target fingerprint
            # before .generation flips or the journal clears. On any
            # mismatch exit 2 with the journal kept and .generation
            # unflipped, so the next persist refuses until a covering
            # --force. Unmarked files (hand notes, tokens.json, which
            # carries no marker) and markers past the 10MB read cap
            # cannot be judged and are not treated as evidence either
            # way. Any symlink still standing in a checked path
            # blocks the flip outright, whatever its target's markers
            # say: an alias such as pages/about.md -> tokens.css (or
            # MASTER.md, another page, tokens.json) inherits the
            # target's freshly written marker, or its unmarked state,
            # and would launder content that is not this generation's
            # page past the marker check. A covering --force that
            # really rewrites a file replaces the symlink itself with
            # a regular file, so a surviving symlink was not rewritten
            # this round (or was swapped in mid-run). tokens.json is
            # checked for symlink-ness only; it carries no marker.
            if slug_dir and os.path.isdir(slug_dir):
                _check = [os.path.join(slug_dir, "MASTER.md"),
                          os.path.join(slug_dir, "tokens.css"),
                          os.path.join(slug_dir, "tokens.json")]
                _pages_dir = os.path.join(slug_dir, "pages")
                if os.path.isdir(_pages_dir):
                    for _dp, _, _fs in os.walk(_pages_dir):
                        _check += [os.path.join(_dp, f) for f in _fs
                                   if f.lower().endswith(".md")]
                _bad = []
                for _f in _check:
                    if not os.path.lexists(_f):
                        continue
                    if _is_link(_f):
                        _bad.append(_f)
                        continue
                    if os.path.basename(_f) == "tokens.json":
                        continue
                    _marks, _bad_link = _marker_state(_f)
                    if _bad_link or any(m != fingerprint for m in _marks):
                        _bad.append(_f)
                if _bad:
                    fail("persisted files are mixed generations (their "
                         "generation markers do not match the target "
                         "generation, or a checked file is still a "
                         "symlink whose target's marker does not make "
                         "it this generation's file): "
                         + ", ".join(trunc_mid(os.path.relpath(f, slug_dir), 120)
                                     for f in sorted(_bad)[:10])
                         + ". The generation was not flipped and the "
                         "persist journal was kept; back up hand edits, "
                         "then re-run with --force plus --page/--tokens "
                         "flags covering every existing page and token "
                         "file, or delete the slug directory.")
            _alarm = chain_alarm()
            if _alarm:
                print(f"error: persist directory became a symlink or "
                      f"escaped the project during persist: "
                      f"{trunc_mid(_alarm, 200)}. Files may have been "
                      "written outside the project; inspect and remove "
                      "the symlink, then re-run with --force covering "
                      "every existing page and token file.",
                      file=sys.stderr)
                sys.exit(2)
            if slug_dir and (master_written
                             or (_chain_last
                                 and _stored_gen != fingerprint)):
                fp_path = os.path.join(slug_dir, ".generation")
                if os.path.isdir(fp_path) and not _is_link(fp_path):
                    warn("warning: .generation is a directory, "
                         "generation tracking disabled")
                else:
                    try:
                        atomic_write_text(fp_path, fingerprint + "\n")
                    except OSError as e:
                        fail(f"cannot write .generation atomically: {e}. "
                             "Persist may be mixed generations; re-run "
                             "with --force covering every existing file.")
            if _pending_path:
                try:
                    os.unlink(_pending_path)
                except OSError:
                    pass
        stale = [f for f in unchanged
                 if _in_pages_dir(f) or os.path.basename(f) in ("tokens.css", "tokens.json")]
        stale_marker = os.path.join(slug_dir, ".stale") if slug_dir else None
        if stale_marker and os.path.isfile(stale_marker) \
                and not _is_link(stale_marker):
            try:
                marked = []
                for ln in read_full(stale_marker, 65536).splitlines():
                    ln = ln.strip()
                    if re.fullmatch(r"(pages/[A-Za-z0-9_\-\u4e00-\u9fff]+\.md"
                                    r"|tokens\.(css|json))", ln) \
                            and ln not in marked:
                        marked.append(ln)
            except OSError:
                marked = []
            remaining = [m for m in marked
                         if os.path.isfile(os.path.join(slug_dir, m))
                         and os.path.join(slug_dir, m) not in written]
            if remaining and not opts.get("force"):
                print("warning: stale files from a previous generation remain: "
                      + ", ".join(sorted(remaining)[:10])
                      + ". Delete them or re-run with --force plus the matching "
                      "--page/--tokens flags before building.")
                if _stored_gen == fingerprint and _pending_path \
                        and not (_in_multi_chain and not _chain_last):
                    try:
                        os.unlink(_pending_path)
                    except OSError:
                        pass
                sys.exit(1)
            if not remaining:
                try:
                    os.unlink(stale_marker)
                except OSError:
                    pass
        _env_pages = {pg + ".md" for pg in _included_pages}
        stale = [f for f in stale if os.path.basename(f) not in _env_pages]
        if master_written and stale and not same_generation \
                and not _in_multi_chain:
            _rels = sorted(os.path.relpath(f, slug_dir) if slug_dir
                           else os.path.basename(f) for f in stale)
            _subdir = [r for r in _rels if r.startswith("pages" + os.sep)
                       and os.sep in r[len("pages" + os.sep):]]
            print("warning: MASTER was rewritten but stale files from the "
                  "previous generation remain: " +
                  ", ".join(trunc_mid(r, 120) for r in _rels[:10]) +
                  ". Delete them or re-run with --force plus the matching "
                  "--page/--tokens flags before building."
                  + (" Files in a pages/ subdirectory cannot be regenerated "
                     "by --page; delete or move them out of pages/."
                     if _subdir else ""))
            sys.exit(1)
        if not written:
            print("NOT written: files already exist. Read the existing MASTER.md "
                  "first, back up hand edits, then pass --force only if you mean "
                  "to overwrite MASTER, page overrides and tokens together.")
            if opts.get("tokens") == "dtcg" and any(
                    f.endswith("tokens.json") for f in unchanged):
                print("tokens.json already exists beside MASTER.md, dtcg export "
                      "is already satisfied, nothing needed writing.")
            for f in master_unchanged:
                # Bounded regular-file read: an unchanged MASTER.md
                # that is a FIFO must not hang the NOT-written path.
                try:
                    head = read_full(f, 400) \
                        if not _is_link(f) else ""
                except OSError:
                    head = ""
                proj = re.search(r"Project:\s*(.+)", head)
                if proj:
                    print("existing MASTER belongs to project: " +
                          trunc_mid(proj.group(1).strip().strip("*").strip(), 80))
            # Exit 3 is internal chain signalling ("nothing written,
            # keep going"). It requires a chain payload whose parent
            # verifiably holds the persist lock (a forged payload
            # without that is demoted above and exits 1 here), and
            # finalize_generation has just validated every marker
            # against the target before flipping or clearing anything.
            finalize_generation()
            sys.exit(3 if _in_multi_chain else 1)
        if master_unchanged and not master_written and same_generation \
                and not VERBOSE:
            _dropped = _drop_buffered_tips()
            if _dropped:
                tip(f"MASTER unchanged; {_dropped} recommendation "
                    "prompt(s) from first generation not repeated, "
                    "palette warnings recorded only (report has "
                    "them, --verbose shows).")
        else:
            _flush_tips()
        if master_unchanged and not master_written and not same_generation:
            warn("warning: MASTER.md was NOT updated but other files were written. "
                  "Page overrides and tokens may now come from a different "
                  "generation than MASTER. Re-run with --force after backing up "
                  "hand edits, or delete the stale files, before building.")
            sys.exit(1)
        if "page" in opts:
            _page_file = os.path.join(opts["output"], "design-system", slug,
                                      "pages", safe_slug(opts["page"]) + ".md")
            if _page_file in written and not _is_link(_page_file):
                # Full read or none: rewriting a capped prefix would
                # silently truncate a huge page override's tail.
                _pt = _read_for_rewrite(_page_file)
                if _pt is None:
                    warn("warning: page override is too large or not a "
                         "regular file, left untouched without design "
                         "markers; check it belongs to this generation.")
                elif not _pt.endswith(policy.marked_page("", opts["page"], fingerprint)):
                    _pt = policy.marked_page(_pt, opts["page"], fingerprint)
                    try:
                        atomic_write_text(_page_file, _pt)
                    except OSError as e:
                        fail(f"cannot finalize page override atomically: {e}. "
                             "Persist may be mixed generations; re-run with "
                             "--force covering every existing file.")
        _master_path = os.path.join(opts["output"], "design-system", slug,
                                    "MASTER.md")
        _mt = None
        _token_files = [f for f in ("tokens.css", "tokens.json")
                        if os.path.isfile(os.path.join(
                            opts["output"], "design-system", slug, f))]
        if os.path.isfile(_master_path) and not _is_link(_master_path) \
                and (master_written or _token_files):
            # Full read or none: annotating a capped prefix and
            # writing it back silently truncated a huge hand-edited
            # MASTER.md (tail lost, exit 0). Skip and warn instead.
            _mt = _read_for_rewrite(_master_path)
            if _mt is None:
                warn("warning: MASTER.md is too large or not a regular "
                     "file, left untouched without the token/generation "
                     "annotation; check it belongs to this generation.")
                _orig_mt = None
            else:
                _orig_mt = _mt
            if _mt is not None and master_written:
                _mt = re.sub(r"(?m)^<!-- design-generation: [0-9a-f]{16} -->\n?",
                             "", _mt)
            if _mt is not None and _token_files:
                _token_line = ("Token files beside MASTER.md: "
                               + ", ".join(_token_files))
                if _token_line not in _mt:
                    if re.search(r"(?m)^Token files beside MASTER\.md:.*$", _mt):
                        _mt = re.sub(r"(?m)^Token files beside MASTER\.md:.*$",
                                     _token_line, _mt)
                    else:
                        _mt = _mt.rstrip("\n") + "\n\n" + _token_line + "\n"
            if _mt is not None and master_written:
                _mt = _mt.replace("design-system/pages/",
                                  f"design-system/{slug}/pages/")
                _mt = policy.tune_text(_mt, plan).rstrip("\n") + \
                    f"\n\n<!-- design-generation: {fingerprint} -->\n"
            if _mt is not None and _mt != _orig_mt:
                try:
                    atomic_write_text(_master_path, _mt)
                except OSError as e:
                    fail(f"cannot finalize MASTER.md atomically: {e}. "
                         "Persist may be mixed generations; re-run with "
                         "--force covering every existing file.")
                if _master_path in unchanged:
                    unchanged.remove(_master_path)
                    written.append(_master_path)
                    print(f"written: {disp(_master_path)}")
        slug_dirs = {os.path.dirname(f) for f in written}
        same_slug_unchanged = [f for f in unchanged
                               if os.path.dirname(f) in slug_dirs
                               or os.path.dirname(os.path.dirname(f)) in slug_dirs]
        if same_slug_unchanged:
            names = sorted({os.path.basename(f) for f in same_slug_unchanged
                            if os.path.basename(f) != ".generation"})
            if names:
                shown = ", ".join(disp(n) for n in names[:10])
                if len(names) > 10:
                    shown += f", and {len(names) - 10} more"
                print("unchanged existing files kept: " + shown +
                      ". Check they belong to the same generation.")
        if opts.get("tokens") == "dtcg" and any(
                f.endswith("tokens.css") for f in unchanged):
            warn("warning: tokens.css from a previous css export remains, "
                 "delete it if dtcg is now the source")
        if "tokens" in opts and any(f.endswith("tokens.css") or f.endswith("tokens.json")
                                    for f in written):
            print("Token files written beside MASTER.md, read them from disk.")
        master_text = ""
        for f in written + master_unchanged:
            if f.endswith("MASTER.md") and not _is_link(f):
                # Diagnostics only. Final generation validation independently
                # rereads the on-disk markers, even for a newly written master.
                if f == _master_path and _mt is not None and len(_mt) <= 512 * 1024:
                    master_text = _mt
                    continue
                try:
                    master_text = read_full(f, 2 * 1024 * 1024)
                except OSError:
                    master_text = ""
        if master_unchanged and not master_written and same_generation \
                and not VERBOSE:
            _TIP_BUFFER = []
            _all_system_warnings((master_text + "\n" + out)
                                 if master_text else out, pos[0])
            _drop_buffered_tips()
        else:
            _all_system_warnings((master_text + "\n" + out)
                                 if master_text else out, pos[0])
        finalize_generation()
        if not (_in_multi_chain and not _chain_last):
            print("Craft tokens: static feedback, all durations 0ms." if still else CRAFT_NOTE)
        print("Read MASTER.md once. Confirm the proposed workflow and style before applying.")
    elif opts.get("persist") and r.returncode != 0:
        _alarm = chain_alarm()
        after = snapshot()
        partial = sorted(f for f in after if before.get(f) != after[f])
        if partial:
            print("persist partially failed, written before failure: " +
                  ", ".join(trunc_mid(f, 200) for f in partial[:10]))
            slug_dir = os.path.join(opts["output"], "design-system",
                                    safe_slug(opts.get("project", "")))
            fp = os.path.join(slug_dir, ".generation")
            if os.path.isfile(fp) and not _is_link(fp):
                os.unlink(fp)
            print("generation fingerprint invalidated and persist journal "
                  "kept, next persist will refuse mixed generations until "
                  "--force rewrites every existing file.")
        elif _pending_path and not (_in_multi_chain and not _chain_last):
            try:
                os.unlink(_pending_path)
            except OSError:
                pass
        if _alarm:
            print(f"error: persist directory became a symlink or escaped "
                  f"the project during persist: {trunc_mid(_alarm, 200)}. "
                  "Files may have been written outside the project.",
                  file=sys.stderr)
        print("\n".join(
            disp(ln) for ln in out.splitlines()
            if not ln.lstrip().startswith(("written:", "NOT written"))),
            end="\n" if out.strip() else "")
        if r.stderr:
            err_lines = [disp(ln) for ln in _esc_splitlines(r.stderr).splitlines()
                         if not ln.startswith(("Traceback", '  File "', "    "))
                         and not ln.lstrip().startswith(
                             ("written:", "NOT written"))]
            print("\n".join(err_lines[-3:]), file=sys.stderr)
    else:
        shown_out = (_craft_token_export(out, opts.get("tokens", ""), still)
                     if r.returncode == 0 and "tokens" in opts
                     else (_compact_system_markdown(out)
                           if r.returncode == 0 and not VERBOSE else out))
        print(shown_out, end="")
        if r.returncode == 0:
            _all_system_warnings(warning_markdown if diagnostics else out, pos[0])
        if r.returncode == 0 and "tokens" not in opts:
            print(SCALE_NOTE)
            print(_state_note(warning_markdown if diagnostics else out))
            print("Craft: static, 0ms durations." if still else CRAFT_NOTE)
        if r.stderr:
            print("\n".join(_esc_splitlines(r.stderr).splitlines()[-6:]), file=sys.stderr)
    sys.exit(r.returncode if r.returncode in (0, 1, 2) else 2)

def _compact_system_markdown(text):
    """Trim boilerplate sections/lines from direct system stdout without dropping tokens, palette, workflow or Avoid."""
    out = []
    section = ""
    skip_section = False
    for line in text.splitlines():
        if line.startswith("### "):
            section = line.strip()
            skip_section = section == "### Pre-Delivery Checklist"
            if skip_section:
                continue
        if skip_section:
            continue
        if section == "### Style" and line.startswith(("- **Best For:**", "- **Performance:**")):
            continue
        if section == "### Typography" and line.startswith(("- **Mood:**", "- **Best For:**")):
            continue
        out.append(line)
    # Collapse excess blank lines created by removing sections.
    cleaned = re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip()
    return cleaned + ("\n" if cleaned else "")

def _state_note(out):
    """Semantic + categorical colours derived at print time.

    Palettes ship no success/warning/error/info or chart series, so
    agents improvise them per page. Fixed semantic hues, lightness
    searched until text contrast on Background reaches 4.5:1;
    categorical hues rotate from Primary at >=3:1 (graphical objects).
    """
    import colorsys
    pal = dict(re.findall(r"\| ([A-Za-z/ ]+) \| `#([0-9A-Fa-f]{6})`", out))
    bg = pal.get("Background", "FFFFFF").upper()
    def hexhsl(h, sat, light):
        r, g, b = colorsys.hls_to_rgb((h % 360) / 360, light, sat)
        return "".join(f"{round(c * 255):02X}" for c in (r, g, b))
    def fit(h, sat, target):
        best = None
        for i in range(5, 96):
            cand = hexhsl(h, sat, i / 100)
            if _contrast(cand, bg) >= target:
                if best is None or abs(i - 42) < abs(best[0] - 42):
                    best = (i, cand)
        return best[1] if best else hexhsl(h, sat, 0.3)
    sem = " / ".join(f"{name} #{fit(h, 0.72, 4.5)}" for name, h in
                     (("success", 152), ("warning", 38), ("error", 4), ("info", 212)))
    prim = pal.get("Primary", "2563EB").upper()
    pr, pg, pb = (int(prim[i:i + 2], 16) / 255 for i in (0, 2, 4))
    ph = colorsys.rgb_to_hls(pr, pg, pb)[0] * 360
    cats = " ".join("#" + fit(ph + 60 * i, 0.62, 3.0) for i in range(6))
    return (f"State (>=4.5:1): {sem} (10-14% tint bg; open=success, "
            "pending=warning, booked/full=muted, failed=error; pair w/ text).\n"
            f"Chart (>=3:1): {cats} (assign in order).")

SCALE_NOTE = """Scale: type 12/13/14/16/20/28px (w400/500/600, lh 1.5-1.6 body, 1.2 heading); space 4/8/12/16/24/32/48; max 1200, pad 16/24-32.
Build: complete the core action and result before polish, reuse styles and data-driven rows. Wrap 390px titles (min-width:0, stack badges below); tabular-nums; mutually exclusive states (skeleton/empty/error/success); no single-char colour-block placeholders or fake logos; accent <=10%; fake links use button/span."""

def cmd_registries(keyword, offline=False, refresh=False):
    try:
        data = json.loads(_read_file(
            os.path.join(ROOT, "references", "registries.json"),
            encoding="utf-8"))
        regs = data["registries"]
        gate = data["stack_gate"]
    except Exception as e:
        fail(f"registries.json unreadable: {e}, run validate")
    if keyword:
        check_text(keyword, "keyword", 100)
        if keyword.lstrip().startswith("-"):
            fail("registries keyword must not start with a dash")
    if keyword is not None and not keyword.strip():
        fail("registries keyword must not be empty")
    note(gate)
    if not data.get("checked"):
        tip("warning: registries.json has no licence check date, run validate")
    if data.get("checked"):
        note(f"Licences checked {data['checked']}, paid tiers and redistribution "
             "limits apply, see references/registries.json licence_note.")
        try:
            _age = (datetime.date.today() -
                    datetime.date.fromisoformat(str(data["checked"]))).days
            if _age < 0 or _age > 180:
                tip("warning: registries licence check date is " +
                     f"{'in the future' if _age < 0 else str(_age) + ' days old'}, " +
                     "run validate and recheck licences")
        except ValueError:
            tip("warning: registries checked date is invalid, run validate")
    # Merged directory: curated six (licence-checked, marked *) first,
    # then the official shadcn directory from local cache / network.
    # Offline or no cache degrades to the curated six alone.
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "registries_fetch", os.path.join(ROOT, "scripts", "registries_fetch.py"))
    fetch = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fetch)
    entries, status = fetch.load_directory(
        cache_file=os.environ.get("DESIGN_REGISTRIES_CACHE") or None,
        refresh=refresh,
        offline=offline or os.environ.get("DESIGN_REGISTRIES_OFFLINE") == "1",
        quiet=True)
    merged = fetch.merged_registries(curated=data, directory_entries=entries)
    total = len(merged)
    directory_count = total - len(regs)
    status_text = {"fresh": "directory fetched now", "cache": "directory from cache",
                   "stale-cache": "directory from stale cache",
                   "curated-only": "directory unavailable, curated only"}[status]
    note(f"registries: {total} merged ({len(regs)} curated licence-checked "
         f"{data.get('checked', '?')} + {directory_count} directory "
         f"licence-unknown), {status_text}; directory entries need a "
         "licence/price check before use.")
    if status == "curated-only":
        tip("registry directory unavailable (offline or no cache): search "
            "covers the curated six only; reconnect and rerun to search "
            "the full directory")
    elif status == "stale-cache":
        note("registry directory cache is stale and refresh failed; "
             "newer namespaces may be missing.")

    def show(entry):
        mark = "* curated" if entry.get("curated") else "directory"
        use = trunc_mid(str(entry.get("use") or ""), 110)
        print(disp(f"{entry['name']} {entry['namespace']} [{mark}] | {use} | "
                   f"{entry.get('licence', '')} | {entry.get('install', '')} | "
                   f"{entry.get('site', '')}"))

    if not keyword:
        print(f"registries: {total} merged ({len(regs)} curated "
              f"licence-checked {data.get('checked', '?')}, marked *"
              + (f"; {directory_count} directory licence-unknown"
                 if directory_count else "")
              + f"; {status_text}). "
              "Keyword search covers all, e.g. registries chart.")
        for entry in merged[:len(regs)]:
            show(entry)
        if directory_count:
            print(f"+{directory_count} directory registries not listed; "
                  "search by keyword and check licence/price before use.")
        note("Install needs shadcn init first when components.json is missing. "
             "Use --dry-run or --diff before overwriting customised components.")
        return
    keyword = " ".join(keyword.split()).lower()
    stripped_kw = keyword.lstrip("!@#%^*+=|~`")
    if not re.search(r"[a-z0-9\u4e00-\u9fff]", stripped_kw):
        print(f"no registry matched '{keyword}' in {total} merged registries, "
              "run without a keyword to list the curated six.")
        sys.exit(1)
    keyword = stripped_kw
    compact_kw = re.sub(r"[-\s@]", "", keyword)
    words = keyword.split()
    hits = []
    for entry in merged:
        hay = " ".join([str(entry.get(k, "")) for k in
                        ("name", "namespace", "use", "licence", "site",
                         "directory_description")] +
                       [str(a) for a in entry.get("aliases", [])]).lower()
        compact_hay = re.sub(r"[-\s@]", "", hay)
        namespace = str(entry.get("namespace", "")).lstrip("@").lower()
        name = str(entry.get("name", "")).lower()
        if keyword in (namespace, name) or compact_kw == re.sub(r"[-\s@]", "", namespace):
            score = 0
        elif namespace.startswith(keyword) or name.startswith(keyword):
            score = 1
        elif any(keyword == str(a).lower() for a in entry.get("aliases", [])):
            score = 2
        elif re.search(r"(?<![a-z0-9])" + re.escape(keyword) + r"(?![a-z0-9])", hay):
            score = 3
        elif keyword in hay or compact_kw in compact_hay:
            # Short keywords need a boundary or alias hit, so "ui" does
            # not match every description containing those letters.
            if len(keyword) <= 3 and keyword.isascii():
                continue
            score = 4
        elif len(words) > 1 and all(w in hay for w in words):
            score = 5
        else:
            continue
        hits.append((score, not entry.get("curated"), namespace, entry))
    hits.sort(key=lambda h: h[:3])
    if not hits:
        print(f"no registry matched '{keyword}' in {total} merged registries; "
              "try a shorter keyword or run without a keyword for the "
              "curated six. Licence keywords: mit, paid, commons clause.")
        sys.exit(1)
    limit = 20
    print(f"registries matching '{keyword}': {len(hits)} of {total} merged "
          f"(showing {min(limit, len(hits))}; * = curated licence-checked, "
          f"directory = licence unknown; {status_text})")
    for _, _, _, entry in hits[:limit]:
        show(entry)
    if len(hits) > limit:
        print(f"+{len(hits) - limit} more; narrow the keyword.")
    note("Install needs shadcn init first when components.json is missing. "
         "Use --dry-run or --diff before overwriting customised components.")

def cmd_reference(keyword, offset=0):
    check_text(keyword, "keyword", 100)
    if keyword.lstrip().startswith("-"):
        fail("reference keyword must not start with a dash")
    keyword = " ".join(keyword.split())
    if len(keyword) < 3 and not (len(keyword) >= 2 and CJK.search(keyword)):
        fail("reference keyword needs at least 3 characters")
    _persist_kw = ("persist", "journal", "symlink", "marker",
                   "generation", "multi-page", "token switching")
    _craft_kw = ("craft", "micro-interaction", "micro-interactions",
                 "microinteraction", "state completeness", "skeleton",
                 "empty state", "empty states", "optimistic",
                 "perceived performance", "elevation", "keyboard craft",
                 "craft tokens", "motion tokens", "质感", "微交互",
                 "骨架屏", "空状态", "乐观更新", "感知性能", "阴影层级",
                 "动效 token", "键盘可达", "状态完整", "landing",
                 "落地页", "营销页", "单强调色", "placeholders", "placeholder",
                 "missing assets", "screenshot self-review",
                 "self-review", "占位", "截图自查",
                 "aesthetic", "aesthetics", "slop", "anti-slop",
                 "critique", "visual quality", "color harmony",
                 "审美", "去ai味", "模板感", "视觉质量", "色彩协调")
    _fname = ("persist-guide.md" if keyword.lower() in _persist_kw
              else "craft-guide.md" if keyword.lower() in _craft_kw
              else "quick-reference.md")
    path = os.path.join(ROOT, "references", _fname)
    if not os.path.isfile(path):
        fail(f"{_fname} missing, run validate")
    try:
        text = _read_file(path, encoding="utf-8")
    except OSError as e:
        fail(f"{_fname} unreadable: {e}, run validate")
    sections = [s for s in re.split(r"(?m)(?=^###? )", text) if s.strip().startswith("#")]
    def norm(t):
        return " ".join(t.lower().replace("&", " ").split())
    aliases = {"spacing": "layout responsive", "margin": "layout responsive",
               "contrast": "accessibility", "dark mode": "typography color", "dark": "typography color",
               "dark-mode": "typography color", "color typography": "typography color",
               "color": "typography color", "font": "typography color",
               "animation": "animation", "motion": "animation",
               "focus": "accessibility", "touch": "touch interaction",
               "form": "forms feedback", "chart": "charts data",
               "navigation": "navigation patterns", "performance": "performance",
               "style": "style selection", "how to use": "rule categories",
               "colour": "typography color", "type": "typography color",
               "a11y": "accessibility", "布局": "layout responsive",
               "间距": "layout responsive", "对比度": "accessibility",
               "无障碍": "accessibility", "动画": "animation",
               "表单": "forms feedback", "导航": "navigation patterns",
               "图表": "charts data", "字体": "typography color",
               "颜色": "typography color", "触控": "touch interaction",
               "性能": "performance", "token switching": "token export",
               "multi-page": "multi-page persist",
               "persist": "multi-page persist",
               "generation": "generation markers",
               "craft": "craft guide", "质感": "craft guide",
               "micro-interaction": "micro-interactions",
               "micro-interactions": "micro-interactions",
               "microinteraction": "micro-interactions",
               "微交互": "micro-interactions",
               "state completeness": "state completeness",
               "状态完整": "state completeness",
               "skeleton": "state completeness",
               "骨架屏": "state completeness",
               "empty state": "state completeness",
               "empty states": "state completeness",
               "空状态": "state completeness",
               "optimistic": "perceived performance",
               "乐观更新": "perceived performance",
               "perceived performance": "perceived performance",
               "感知性能": "perceived performance",
               "elevation": "motion elevation radius tokens",
               "阴影层级": "motion elevation radius tokens",
               "craft tokens": "motion elevation radius tokens",
               "motion tokens": "motion elevation radius tokens",
               "动效 token": "motion elevation radius tokens",
               "keyboard craft": "keyboard reachability",
               "键盘可达": "keyboard reachability",
               "aesthetic": "aesthetic critique and anti-slop",
               "aesthetics": "aesthetic critique and anti-slop",
               "slop": "aesthetic critique and anti-slop",
               "anti-slop": "aesthetic critique and anti-slop",
               "critique": "aesthetic critique and anti-slop",
               "visual quality": "aesthetic critique and anti-slop",
               "color harmony": "aesthetic critique and anti-slop",
               "审美": "aesthetic critique and anti-slop",
               "去ai味": "aesthetic critique and anti-slop",
               "模板感": "aesthetic critique and anti-slop",
               "视觉质量": "aesthetic critique and anti-slop",
               "色彩协调": "aesthetic critique and anti-slop"}
    if norm(keyword) in ("craft", "质感"):
        _heads = [sec.splitlines()[0].lstrip("# ").strip()
                  for sec in sections[1:]]
        print("# Craft Guide — sections (extract one by keyword)\n")
        for _h in _heads:
            print(f"- {_h}: reference {_h.lower()}")
        print("\nStart with micro-interactions + state completeness "
              "for any build; motion elevation radius tokens for "
              "values; landing colour discipline for marketing pages.")
        return
    lookup = aliases.get(norm(keyword), keyword)
    hits = []
    for idx, sec in enumerate(sections):
        if norm(lookup) in norm(sec.splitlines()[0]):
            body_sec = sec.strip()
            if len(body_sec) < 1000:
                level = len(sec.splitlines()[0]) - len(sec.splitlines()[0].lstrip("#"))
                for nxt in sections[idx + 1:]:
                    nlevel = len(nxt.splitlines()[0]) - len(nxt.splitlines()[0].lstrip("#"))
                    if nlevel <= level:
                        break
                    body_sec += "\n\n" + nxt.strip()
                    if len(body_sec) >= 1000:
                        break
            hits.append(body_sec)
    if not hits:
        print(f"no section matched '{keyword}'. Sections:\n" +
              "\n".join(s.splitlines()[0] for s in sections))
        sys.exit(1)
    if len(hits) > 1 and sum(len(h) for h in hits) > 4000:
        print(f"'{keyword}' matches {len(hits)} sections, narrow the keyword:\n" +
              "\n".join(h.splitlines()[0] for h in hits))
        sys.exit(1)
    deduped = []
    for h in hits:
        if h in deduped:
            continue
        if not any(h != o and h.strip() in o for o in hits):
            deduped.append(h)
    hits = deduped
    body = "\n\n".join(hits)
    if offset >= len(body):
        fail(f"offset {offset} beyond section length {len(body)}")
    chunk = body[offset:offset + 4000]
    if offset:
        print(f"[{body.splitlines()[0]} continued at offset {offset}]")
    print(chunk)
    if offset + 4000 < len(body):
        print(f"[truncated at {offset + len(chunk)} of {len(body)} chars, "
              f"continue with: {PYTHON_CMD} "
              f"{shell_arg(os.path.join(ROOT, 'scripts', 'design.py'))} "
              f"reference {shell_arg(keyword)} {offset + len(chunk)}]")

# Verify is a compliance report, not a beauty verdict: axe
# serious/critical plus geometry/a11y smoke are hard failures;
# craft numeric advice (>500ms, linear, >300ms delay, 44px touch
# suggestion over the WCAG 24px hard minimum) only warns.
# Local relative CSS inlines into the probe copy (cmd_verify) so its
# rules are checked; remote CSS stays unchecked and warned.
# Skeleton quality, empty/error completeness, optimistic update and
# press latency are interaction judgements, deliberately not checked.
GEO_JS = r"""
const geoIssues = [], geoWarnings = [];
let hasAnimation = false;
let hasCraftKeyframe = false;
(() => {
  const W = innerWidth, min = 24;
  const vis = el => { const s = getComputedStyle(el), r = el.getBoundingClientRect();
    return s.display !== 'none' && s.visibility !== 'hidden' && r.width > 0 && r.height > 0; };
  const name = el => el.tagName.toLowerCase() +
    (el.textContent.trim() ? ' "' + el.textContent.trim().slice(0, 16) + '"' : '');
  const all = document.querySelectorAll('body *');
  if (all.length > 10000)
    geoWarnings.push('over 10000 elements, geometry checks are partial');
  if (document.querySelector('iframe,object'))
    geoWarnings.push('embedded iframe/object content is not checked');
  if ([...all].some(el => el.shadowRoot))
    geoWarnings.push('shadow DOM content is not checked');
  try { hasAnimation = document.getAnimations().some(a => {
    const t = a.effect && a.effect.getTiming();
    if (!t || !(t.iterations === Infinity ||
      (typeof t.duration === 'number' && t.duration > 10000)))
      return false;
    // A true spinner (small and empty/loading-only, or a thin
    // progress bar) may keep running under reduced motion; a role
    // or aria-label on a wide text banner does not exempt it.
    const el = a.effect.target;
    if (el && el.getBoundingClientRect) {
      const r = el.getBoundingClientRect();
      const txt = (el.textContent || '').trim();
      const loadingOnly = !txt ||
        /^(loading|please wait|加载中?|载入中?|正在加载.*|\d{1,3}%?)$/i
          .test(txt);
      if (loadingOnly && r.width > 0 && r.height > 0 &&
          ((r.width <= 96 && r.height <= 96) || r.height <= 16))
        return false;
    }
    return true; });
  } catch (e) {}
  // Blank: injected probe/axe scripts live in body, so raw
  // textContent is never empty; strip script/style and count
  // visible media as content (image-only pages are not blank).
  const _clone = document.body ? document.body.cloneNode(true) : null;
  if (_clone) _clone.querySelectorAll('script,style,template,noscript')
    .forEach(n => n.remove());
  const _hasMedia = [...document.querySelectorAll('img,canvas,svg,video')]
    .some(el => vis(el));
  if (!_clone || (!_clone.textContent.trim() && !_hasMedia))
    geoIssues.push('blank page');
  const vp = document.querySelector('meta[name=viewport]');
  if (!vp) geoIssues.push('missing meta viewport');
  else if (/user-scalable\s*=\s*no|maximum-scale\s*=\s*1(\.0)?\b/.test(vp.content))
    geoIssues.push('meta viewport defeats zoom');
  const ids = {}; for (const el of document.querySelectorAll('[id]')) ids[el.id] = (ids[el.id] || 0) + 1;
  for (const [id, n] of Object.entries(ids)) if (n > 1) geoIssues.push(`duplicate id "${id}" x${n}`);
  for (const el of document.querySelectorAll('video[autoplay],audio[autoplay]'))
    if (!el.muted) geoIssues.push(`autoplay without muted: ${name(el)}`);
  for (const el of document.querySelectorAll('input,select,textarea')) {
    if (['hidden','submit','button','reset','image'].includes(el.type)) continue;
    const labelled = el.closest('label') || (el.id && document.querySelector(`label[for="${CSS.escape(el.id)}"]`)) ||
      el.getAttribute('aria-label') || el.getAttribute('aria-labelledby') || el.title;
    if (!labelled) geoIssues.push(`form field has no label (placeholder does not count): ${name(el)}`);
  }
  for (const el of document.querySelectorAll('[role=button],[role=link],[role=checkbox],[role=tab],[role=menuitem]'))
    if (!/^(BUTTON|A|INPUT|SELECT|TEXTAREA)$/.test(el.tagName) && el.tabIndex < 0)
      geoIssues.push(`interactive role not focusable: ${name(el)}`);
  // Overflow: outermost crossing element, not clipped by an overflow
  // ancestor, not a fully offscreen-right drawer, not SVG internals.
  // overflow-x:clip/hidden on html or body exempts decorative bleed.
  const clipX = ['clip','hidden'].includes(getComputedStyle(document.documentElement).overflowX) ||
                ['clip','hidden'].includes(getComputedStyle(document.body).overflowX);
  if (!clipX) {
    const flagged = new Set();
    for (const el of all) {
      if (!vis(el)) continue;
      if (el.namespaceURI.includes('svg') && el.tagName !== 'svg') continue;
      if ([...flagged].some(f => f.contains(el))) continue;
      const r = el.getBoundingClientRect();
      if (getComputedStyle(el).position === 'fixed' || r.left >= W || r.right <= 0) continue;
      if (!(r.right > W + 1 || r.left < -1)) continue;
      let clipped = false;
      for (let a = el.parentElement; a && a !== document.body; a = a.parentElement) {
        if (['hidden','clip','auto','scroll'].includes(getComputedStyle(a).overflowX)) {
          const ar = a.getBoundingClientRect();
          if (ar.right <= W + 1 && ar.left >= -1) { clipped = true; break; }
        }
      }
      if (!clipped) { flagged.add(el);
        geoIssues.push(`overflow: ${name(el)} spans ${Math.round(r.left)}..${Math.round(r.right)}px, viewport ${W}px`); }
      if (flagged.size > 20) break;
    }
  }
  const interactive = 'a[href],button,input,select,textarea,[role=button],[tabindex]';
  const smallTargets = new Map();
  for (const el of document.querySelectorAll(interactive)) {
    if (!vis(el) || el.disabled || el.type === 'hidden') continue;
    if (el.getAttribute('tabindex') === '-1') continue;
    let r = el.getBoundingClientRect();
    const lab = el.closest('label') || (el.id && document.querySelector(`label[for="${CSS.escape(el.id)}"]`));
    if (lab && vis(lab)) { const lr = lab.getBoundingClientRect();
      r = {width: Math.max(r.width, lr.width), height: Math.max(r.height, lr.height)}; }
    const inline = el.tagName === 'A' && getComputedStyle(el).display === 'inline' &&
      el.parentElement && /^(P|LI|TD)$/.test(el.parentElement.tagName) &&
      el.parentElement.textContent.trim().length > el.textContent.trim().length + 20;
    if (!inline && (r.width < min || r.height < min))
      geoIssues.push(`touch target ${Math.round(r.width)}x${Math.round(r.height)}px below ${min}px WCAG minimum: ${name(el)}`);
    else if (!inline && W < 1280 && (r.width < 44 || r.height < 44)) {
      const key = `${Math.round(r.width)}x${Math.round(r.height)}`;
      const agg = smallTargets.get(key) || {n: 0, ex: []};
      agg.n++; if (agg.ex.length < 2) agg.ex.push(name(el));
      smallTargets.set(key, agg);
    }
  }
  const denseLayout = document.querySelectorAll(interactive).length > 60 ||
    document.querySelectorAll('table tr').length > 20;
  if (denseLayout && smallTargets.size) {
    let totalSmall = 0; const exSmall = [];
    for (const agg of smallTargets.values()) { totalSmall += agg.n; exSmall.push(...agg.ex); }
    geoWarnings.push(`touch targets below suggested 44px (WCAG 24px minimum met) ` +
      `x${totalSmall} on a dense layout, e.g. ${exSmall.slice(0, 2).join(', ')}; ` +
      `44px matters most on touch-first screens, keep primary actions >=44px`);
  } else for (const [size, agg] of smallTargets)
    geoWarnings.push(`touch target ${size}px below suggested 44px ` +
      `(WCAG 24px minimum met) x${agg.n}, e.g. ${agg.ex.join(', ')}`);
  for (const el of all) {
    if (!vis(el) || ![...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())) continue;
    const s = getComputedStyle(el); let scale = 1;
    const m = /matrix\(([^)]+)\)/.exec(s.transform);
    if (m) { const [a, b] = m[1].split(',').map(Number); scale = Math.hypot(a, b); }
    const px = parseFloat(s.fontSize) * scale;
    if (px < 12) geoIssues.push(`text ${px.toFixed(1)}px below 12px: ${name(el)}`);
  }
  // Focus differential: inspect visual style changes on focus across the
  // control itself, up to 3 ancestors (:focus-within), next sibling, up to 8
  // visible descendants (e.g. .slot:focus-visible .face), and ::before/::after.
  const focusableAll = [...document.querySelectorAll(interactive)]
    .filter(el => vis(el) && !el.disabled && el.tabIndex >= 0);
  if (focusableAll.length > 300)
    geoWarnings.push('over 300 focusable elements, focus check ' +
      'samples the first 300');
  const focusables = focusableAll.slice(0, 300);
  // A transitioned focus ring reads as its start value in an
  // immediate snapshot (and a universal reduced-motion
  // transition-duration makes every property transition), so
  // freeze transitions while diffing focus styles.
  const freeze = document.createElement('style');
  freeze.textContent = '*,*::before,*::after{transition:none!important}';
  document.head.appendChild(freeze);
  const styleSig = n => {
    const s = getComputedStyle(n);
    const parts = [s.outlineStyle, s.outlineWidth, s.outlineColor, s.outlineOffset,
      s.boxShadow, s.borderTopColor, s.borderRightColor, s.borderBottomColor,
      s.borderLeftColor, s.borderTopWidth, s.borderBottomWidth,
      s.backgroundColor, s.color, s.textDecorationLine, s.opacity];
    for (const ps of ['::before', '::after']) {
      const p = getComputedStyle(n, ps);
      if (p.content && p.content !== 'none' && p.content !== 'normal') {
        parts.push(ps, p.outlineStyle, p.outlineWidth, p.outlineColor,
          p.boxShadow, p.borderTopColor, p.backgroundColor, p.opacity, p.transform);
      }
    }
    return parts.join('|');
  };
  const savedScrollX = scrollX, savedScrollY = scrollY;
  for (const el of focusables) {
    const ownVisible = parseFloat(getComputedStyle(el).opacity) > 0.05;
    const targets = [];
    if (ownVisible) targets.push(el);
    let anc = el.parentElement;
    for (let d = 0; d < 3 && anc && anc !== document.body; d++, anc = anc.parentElement)
      targets.push(anc);
    if (el.nextElementSibling) targets.push(el.nextElementSibling);
    let descCount = 0;
    for (const ch of el.querySelectorAll('*')) {
      if (descCount >= 8) break;
      if (vis(ch)) { targets.push(ch); descCount++; }
    }
    const snap = () => targets.map(styleSig).join('~');
    el.blur(); const before = snap(); el.focus({preventScroll: true});
    if (document.activeElement === el && snap() === before)
      geoIssues.push(`no visible focus indicator: ${name(el)}`);
    el.blur();
  }
  scrollTo(savedScrollX, savedScrollY);
  freeze.remove();
  // Disabled must look disabled (craft-guide): only judged when the
  // page actually disables something (attribute or inline script),
  // by computed-style differential on the controls it disables.
  try {
    const scriptText = [...document.querySelectorAll('script')]
      .map(s => s.textContent).join('\n');
    const varId = {};
    for (const m of scriptText.matchAll(
        /(\w+)\s*=\s*(?:document\.getElementById\(['"]([^'"]+)|(?:\$|document\.querySelector)\(['"]#([\w-]+))/g))
      varId[m[1]] = m[2] || m[3];
    const candIds = new Set();
    for (const m of scriptText.matchAll(/(\w+)\.disabled\s*=\s*true/g))
      if (varId[m[1]]) candIds.add(varId[m[1]]);
    const cands = [...document.querySelectorAll('[disabled]')];
    for (const id of candIds) {
      const el = document.getElementById(id);
      if (el && !cands.includes(el)) cands.push(el);
    }
    if (cands.length) {
      const snapD = el => { const s = getComputedStyle(el);
        return [s.color, s.backgroundColor, s.opacity, s.cursor,
                s.borderTopColor, s.boxShadow].join('|'); };
      for (const el of cands.slice(0, 40)) {
        if (!vis(el) || el.type === 'hidden') continue;
        const was = el.disabled;
        el.disabled = false; const before = snapD(el);
        el.disabled = true; const after = snapD(el); el.disabled = was;
        if (before === after)
          geoIssues.push('craft: disabled state has no visual style: ' +
            name(el));
      }
    }
    // Fake links (href="#" or empty) in tab order: a cluster inside
    // one container is a decorative preview polluting keyboard
    // order (issue); a lone one (logo) only warns.
    const fake = [...document.querySelectorAll('a[href="#"],a[href=""]')]
      .filter(el => vis(el) && el.tabIndex >= 0 &&
        !el.closest('[aria-hidden="true"]'));
    const byParent = new Map();
    for (const el of fake) {
      const p = el.parentElement;
      byParent.set(p, (byParent.get(p) || 0) + 1);
    }
    let clustered = 0;
    for (const [p, n] of byParent) if (n >= 3) {
      clustered += n;
      geoIssues.push(`craft: ${n} fake links (href="#") in tab order ` +
        `inside ${name(p)}; decorative previews must not be links ` +
        '(use spans, or aria-hidden with tabindex="-1")');
    }
    if (fake.length > clustered)
      geoWarnings.push(`craft: ${fake.length - clustered} fake ` +
        'link(s) (href="#") in tab order; point them at a real ' +
        'target or use a non-link element');
  } catch (e) {}
  // Craft smoke: state coverage and motion discipline from CSSOM.
  // Issues are the silent/bad-motion classes; partial coverage warns
  // so a normal page with hover+focus but no :active is not red.
  // State rules must be real: non-empty visual declarations, not
  // print-only, and visibly different from the normal state when
  // that can be judged (unjudgeable counts, with a warning). Fake
  // Tailwind classes (no Tailwind evidence on the page) and noop
  // inline handlers do not count; real JS hover/press handlers in
  // inline scripts count for the elements their selectors match,
  // otherwise silent findings downgrade to warnings. var()/calc()
  // durations and easings are resolved against computed custom
  // properties; unresolvable ones warn as unchecked, never pass
  // silently. Reduced-motion credit needs a disabling/shortening
  // declaration inside a reduce block covering an animated element;
  // script strings and empty reduce blocks do not count. Spinner
  // exemption needs name plus form (small, role=status/progressbar,
  // loading label, or empty skeleton/shimmer), not name alone.
  try {
    const layoutProps = new Set(['width','height','min-width','max-width',
      'min-height','max-height','top','left','right','bottom','inset',
      'inset-block','inset-inline','inset-block-start','inset-block-end',
      'inset-inline-start','inset-inline-end','margin','padding',
      'font-size','line-height','border-width','flex','flex-basis',
      'flex-grow','flex-shrink','order','gap','row-gap','column-gap',
      'text-indent','letter-spacing','word-spacing','inline-size',
      'block-size','min-inline-size','max-inline-size','min-block-size',
      'max-block-size','grid-template-columns','grid-template-rows',
      'grid-template-areas','grid-auto-columns','grid-auto-rows',
      'column-width','column-count','aspect-ratio','zoom']);
    const isLayout = p => layoutProps.has(p) ||
      /^(margin|padding|border-(top|right|bottom|left|inline|block)(-start|-end)?-width)/.test(p);
    const stateCands = {hover: [], active: [], focus: []};
    const stateUnevaluable = {hover: [], active: [], focus: []};
    const keyframeLayout = {}; const referencedAnims = new Set();
    let hasKeyframeAnim = false, hasTransition = false;
    let unreadableSheets = 0, tailwindEvidence = false, orderSeq = 0;
    const transitionAllEls = new Set(), animatedEls = new Set(),
          transitionEls = new Set();
    const animMeta = new Map(), transMeta = new Map();
    const reducedAnim = new Map(), reducedTrans = new Map();
    const reducedAnimSels = [], reducedTransSels = [];
    const animatedSels = [], transitionSels = [];
    const stateLayout = []; const uncheckedSeen = new Set();
    const usedCustom = new Set(); const craftIssueSeen = new Set();
    const issue = msg => { if (!craftIssueSeen.has(msg)) {
      craftIssueSeen.add(msg); geoIssues.push(msg); } };
    const warnCraft = msg => { if (!craftIssueSeen.has(msg)) {
      craftIssueSeen.add(msg); geoWarnings.push(msg); } };
    const splitTop = s => { const out = []; let d = 0, cur = '';
      for (const c of s) { if (c === '(' || c === '[') d++;
        if (c === ')' || c === ']') d--;
        if (c === ',' && d === 0) { out.push(cur); cur = ''; }
        else cur += c; }
      if (cur) out.push(cur); return out.map(x => x.trim()).filter(Boolean); };
    const tokenize = s => { const out = []; let d = 0, cur = '';
      for (const c of s) { if (c === '(') d++; if (c === ')') d--;
        if (/\s/.test(c) && d === 0) { if (cur) out.push(cur); cur = ''; }
        else cur += c; }
      if (cur) out.push(cur); return out; };
    const baseSel = s => s
      .replace(/::[a-z-]+(\([^)]*\))?/gi, '')
      .replace(/:(hover|active|focus-visible|focus-within|focus|checked|target)\b/gi, '')
      .trim() || '*';
    const safeMatches = (el, sel) => { try { return el.matches(sel); }
      catch (e) { return false; } };
    // Cap 1000 so 71 identical buttons are judged whole; verdict
    // caching keeps repeated elements cheap.
    const matchedEls = sel => { try {
        return [...document.querySelectorAll(sel)].slice(0, 1000); }
      catch (e) { return null; } };
    const specificity = sel => {
      const s = sel.replace(/\[[^\]]*\]/g, ' A ')
                   .replace(/"[^"]*"|'[^']*'/g, '');
      return [(s.match(/#[\w-]+/g) || []).length,
              (s.match(/\.[\w-]+/g) || []).length +
              (s.match(/ A /g) || []).length +
              (s.match(/:(?!:)[a-z-]+/gi) || []).length,
              (s.match(/::[a-z-]+/gi) || []).length +
              (s.match(/(^|[\s>+~])([a-z][\w-]*)/gi) || []).length];
    };
    const specCmp = (a, b) => { for (let i = 0; i < 3; i++)
      if (a[i] !== b[i]) return a[i] - b[i]; return 0; };
    const unchecked = (what, where) => {
      const key = what + '|' + where;
      if (uncheckedSeen.has(key)) return; uncheckedSeen.add(key);
      geoWarnings.push(`craft: ${what} uses var()/calc() that could ` +
        `not be resolved, unchecked (${where})`); };
    const rootStyle = getComputedStyle(document.documentElement);
    const resolveVars = (value, el, customMap) => {
      if (value == null) return null;
      let v = String(value).trim();
      for (let guard = 0; guard < 32 && /var\(/.test(v); guard++) {
        let failed = false, replaced = false;
        v = v.replace(/var\(\s*(--[\w-]+)\s*(?:,((?:[^()]|\([^()]*\))*)?)?\)/,
          (m, prop, fb) => { replaced = true; let val = '';
            if (customMap && customMap.has(prop))
              val = customMap.get(prop).value;
            else try { val = (el ? getComputedStyle(el)
              .getPropertyValue(prop) : '') ||
              rootStyle.getPropertyValue(prop); } catch (e) {}
            val = (val || '').trim();
            if (!val && fb !== undefined) val = fb.trim();
            if (!val) { failed = true; return m; }
            return val; });
        if (failed || !replaced) return null;
      }
      return /var\(/.test(v) ? null : v;
    };
    const evalCalc = expr => {
      const src = expr.replace(/calc\(/gi, '(');
      const toks = src.match(/(\d*\.?\d+)(ms|s)?|[()+\-*/]/g);
      if (!toks || toks.join('') !== src.replace(/\s/g, '')) return null;
      let pos = 0; const peek = () => toks[pos];
      function parseExpr() { let a = parseTerm(); if (!a) return null;
        while (peek() === '+' || peek() === '-') { const op = toks[pos++];
          const b = parseTerm(); if (!b || a.unit !== b.unit) return null;
          a = {v: op === '+' ? a.v + b.v : a.v - b.v, unit: a.unit}; }
        return a; }
      function parseTerm() { let a = parseFactor(); if (!a) return null;
        while (peek() === '*' || peek() === '/') { const op = toks[pos++];
          const b = parseFactor(); if (!b) return null;
          if (op === '*') { if (a.unit && b.unit) return null;
            a = {v: a.v * b.v, unit: a.unit || b.unit}; }
          else { if (!b.v || (b.unit && a.unit !== b.unit)) return null;
            a = {v: a.v / b.v, unit: b.unit ? '' : a.unit}; } }
        return a; }
      function parseFactor() { const t = toks[pos++];
        if (t === '(') { const a = parseExpr();
          return toks[pos++] === ')' ? a : null; }
        if (t === '-') { const a = parseFactor();
          return a ? {v: -a.v, unit: a.unit} : null; }
        if (t === '+') return parseFactor();
        const m = /^(\d*\.?\d+)(ms|s)?$/.exec(t || '');
        return m ? {v: parseFloat(m[1]) * (m[2] === 's' ? 1000 : 1),
                    unit: m[2] ? 'ms' : ''} : null; }
      const r = parseExpr();
      return r && pos === toks.length ? r : null;
    };
    const timeMs = (token, el) => {
      if (token == null) return null;
      const v0 = resolveVars(token, el); if (v0 === null) return null;
      const v = v0.trim();
      const m = /^(-?[\d.]+)(ms|s)$/.exec(v);
      if (m) return parseFloat(m[1]) * (m[2] === 's' ? 1000 : 1);
      if (v === '0') return 0;
      const fm = /^(min|max|clamp)\((.*)\)$/.exec(v);
      if (fm) { const args = splitTop(fm[2]).map(a => timeMs(a, el));
        if (args.some(a => a === null)) return null;
        return fm[1] === 'min' ? Math.min(...args)
             : fm[1] === 'max' ? Math.max(...args)
             : Math.max(args[0], Math.min(args[1], args[2])); }
      const cm = /^calc\((.*)\)$/.exec(v);
      if (cm) { const r = evalCalc(cm[1]);
        if (r && (r.unit === 'ms' || r.unit === '')) return r.v; }
      return null;
    };
    const looksTemporal = t => /var\(|calc\(|min\(|max\(|clamp\(/.test(t || '');
    const timeMsAny = (token, els) => {
      let best = null;
      for (const el of (els && els.length ? els.slice(0, 1000)
                           : [document.documentElement])) {
        const ms = timeMs(token, el);
        if (ms !== null && (best === null || ms > best)) best = ms;
      }
      return best;
    };
    const timingWords = new Set(['ease','ease-in','ease-out',
      'ease-in-out','linear','step-start','step-end']);
    const isTimingTok = t => timingWords.has(t) ||
      /^(cubic-bezier|steps)\(/.test(t);
    const isLinearTok = t => t === 'linear' ||
      /^cubic-bezier\(\s*0\s*,\s*0\s*,\s*1\s*,\s*1\s*\)$/.test(t);
    // Conditional rules count only if they can hold on a real
    // screen: @supports false values, (hover: none) for state
    // credit, impossible widths (min-width: 99999px) do not count.
    // Plausible widths/schemes count at any pass width, so a
    // tablet-only hover is not false-red at 390px. Reduced-motion
    // parts count only when the rest of the query can hold too.
    const pxVal = v => { const m = /^(-?[\d.]+)(px|em|rem|vw|vh)?$/
      .exec((v || '').trim());
      if (!m) return null;
      const n = parseFloat(m[1]);
      return (m[2] === 'em' || m[2] === 'rem') ? n * 16 : n; };
    const mediaEval = condRaw => {
      const cond = (condRaw || '').toLowerCase().trim();
      if (!cond) return {applies: true, state: true, reduced: false};
      let applies = false, state = false, reduced = false;
      for (const part0 of splitTop(cond)) {
        let part = part0.trim(), negate = false;
        if (/^not\b/.test(part)) { negate = true;
          part = part.replace(/^not\s+/, ''); }
        part = part.replace(/^only\s+/, '');
        const terms = []; let d = 0, cur = '';
        for (let i = 0; i < part.length; i++) {
          if (part[i] === '(') d++; if (part[i] === ')') d--;
          if (d === 0 && part.startsWith(' and ', i)) {
            terms.push(cur); cur = ''; i += 4; }
          else cur += part[i];
        }
        if (cur.trim()) terms.push(cur);
        let never = false, stateNever = false, allAlways = true,
            sawReduced = false, sawNoPref = false;
        for (const term0 of terms) {
          const term = term0.trim();
          if (!term.startsWith('(')) {
            if (term === 'screen' || term === 'all') continue;
            never = true; stateNever = true; continue;
          }
          const inner = term.replace(/^\(|\)$/g, '').trim();
          const range = /^([\w-]+)\s*(>=|<=|>|<)\s*([\d.]+(?:px|em|rem)?)$/
            .exec(inner) ||
            /^([\d.]+(?:px|em|rem)?)\s*(>=|<=|>|<)\s*([\w-]+)$/.exec(inner);
          let feat, val;
          if (range && /width|height/.test(range[1] + range[3])) {
            const featFirst = /width|height/.test(range[1]);
            feat = featFirst ? range[1] : range[3];
            const n = pxVal(featFirst ? range[3] : range[1]);
            const lo = featFirst
              ? (range[2] === '>=' || range[2] === '>')
              : (range[2] === '<=' || range[2] === '<');
            feat = (lo ? 'min-' : 'max-') + feat; val = String(n) + 'px';
          } else {
            const ci = inner.indexOf(':');
            feat = (ci < 0 ? inner : inner.slice(0, ci)).trim()
              .replace(/^-(webkit|moz|o|ms)-/, '');
            val = ci < 0 ? '' : inner.slice(ci + 1).trim();
          }
          if (feat === 'prefers-reduced-motion') {
            if (val === 'reduce') sawReduced = true;
            else sawNoPref = true;
            allAlways = false; continue;
          }
          if (feat === 'hover' || feat === 'any-hover' ||
              feat === 'pointer' || feat === 'any-pointer') {
            allAlways = false;
            if (val === 'none') stateNever = true;
            continue;
          }
          if (/^(min|max)-(device-)?(width|height)$/.test(feat) ||
              /^(device-)?(width|height)$/.test(feat)) {
            allAlways = false;
            const n = pxVal(val);
            if (n !== null && ((feat.startsWith('min-') && n > 5120) ||
                (feat.startsWith('max-') && n < 200) ||
                (!feat.startsWith('min-') && !feat.startsWith('max-') &&
                 (n < 200 || n > 5120)))) {
              never = true; stateNever = true;
            }
            continue;
          }
          allAlways = false;  // scheme/orientation/unknown: plausible
        }
        if (sawReduced && !sawNoPref) {
          if (!never && !negate) reduced = true;
          continue;
        }
        let pApplies = !never, pState = !never && !stateNever;
        if (negate) {
          pApplies = never ? true : !allAlways;
          pState = stateNever ? true : pApplies && !allAlways;
        }
        applies = applies || pApplies;
        state = state || pState;
      }
      return {applies, state, reduced};
    };
    const supportsEval = cond => {
      if (!cond) return true;
      try { return CSS.supports(cond); } catch (e) { return true; }
    };
    const containerEval = cond => {
      const m = /\((min|max)-(width|height)\s*:\s*([\d.]+(?:px|em|rem)?)\)/g;
      let mm;
      while ((mm = m.exec((cond || '').toLowerCase()))) {
        const n = pxVal(mm[3]);
        if (n !== null && ((mm[1] === 'min' && n > 5120) ||
                           (mm[1] === 'max' && n < 200))) return false;
      }
      return true;
    };
    const parseShorthand = (value, kind, els, where) => {
      // A var() shorthand may resolve differently per element
      // (the 9th button is slow); judge every distinct resolution.
      if (/var\(/.test(value) && els && els.length > 1) {
        const variants = new Set();
        for (const el of els.slice(0, 1000)) {
          const r = resolveVars(value, el);
          if (r === null) unchecked(kind, where);
          else variants.add(r);
        }
        if (variants.size)
          return [...variants].flatMap(v =>
            parseShorthand(v, kind, [els[0]], where));
      }
      const entries = [];
      for (const part of splitTop(value)) {
        const e = kind === 'transition'
          ? {prop: 'all', dur: null, delay: null, timing: ''}
          : {name: '', dur: null, delay: null, timing: '', iter: '1'};
        let times = 0;
        const feed = (tokens, depth) => {
          for (const raw of tokens) {
            let tok = raw;
            if (/var\(/.test(tok)) {
              const resolved = resolveVars(tok,
                els && els[0] ? els[0] : document.documentElement);
              if (resolved === null) {
                unchecked(kind, where); e.unchecked = true; continue; }
              if (depth < 4) { feed(tokenize(resolved), depth + 1);
                continue; }
              tok = resolved;
            }
            const ms = timeMs(tok, els && els[0]);
            if (ms !== null || /^(calc|min|max|clamp)\(/.test(tok) ||
                /^-?[\d.]+(ms|s)$/.test(tok)) {
              if (ms === null) { unchecked(kind, where);
                e.unchecked = true; }
              if (times === 0) e.dur = ms; else if (times === 1)
                e.delay = ms;
              times++; continue;
            }
            if (isTimingTok(tok)) { e.timing = tok; continue; }
            if (kind === 'animation') {
              if (tok === 'infinite' || /^[\d.]+$/.test(tok)) {
                e.iter = tok; continue; }
              if (['normal','reverse','alternate','alternate-reverse',
                   'forwards','backwards','both','running','paused',
                   'none'].includes(tok)) {
                if (tok === 'none' && !e.name) e.name = 'none';
                continue; }
              if (!e.name) e.name = tok;
            } else if (/^-{0,2}[a-zA-Z_][\w-]*$/.test(tok)) e.prop = tok;
          }
        };
        feed(tokenize(part), 0);
        entries.push(e);
      }
      return entries;
    };
    const longhandEntries = (style, kind, els, where) => {
      const get = p => style.getPropertyValue(p);
      const zip = (a, b) => a.map((x, i) => b.length ? b[i % b.length] : '');
      if (kind === 'transition') {
        const props = splitTop(get('transition-property'))
          .map(p => { const r = resolveVars(p, els && els[0]);
            if (r === null) { unchecked('transition property', where);
              return p; } return r.trim(); });
        const durs = splitTop(get('transition-duration'));
        const delays = splitTop(get('transition-delay'));
        const timings = splitTop(get('transition-timing-function'))
          .map(t => { const r = resolveVars(t, els && els[0]);
            if (r === null) { unchecked('transition easing', where);
              return ''; } return r.trim(); });
        return props.map((prop, i) => ({
          prop,
          dur: timeMsAny(zip(props, durs)[i], els),
          delay: timeMsAny(zip(props, delays)[i], els),
          timing: zip(props, timings)[i] || '',
          unchecked: [zip(props, durs)[i], zip(props, delays)[i]]
            .some(t => t && looksTemporal(t) &&
                       timeMsAny(t, els) === null)}));
      }
      const names = splitTop(get('animation-name'))
        .map(n => { const r = resolveVars(n, els && els[0]);
          return r === null ? n : r.trim(); });
      const durs = splitTop(get('animation-duration'));
      const delays = splitTop(get('animation-delay'));
      const timings = splitTop(get('animation-timing-function'))
        .map(t => { const r = resolveVars(t, els && els[0]);
          if (r === null) { unchecked('animation easing', where);
            return ''; } return r.trim(); });
      const iters = splitTop(get('animation-iteration-count'))
        .map(t => { const r = resolveVars(t, els && els[0]);
          return r === null ? t : r.trim(); });
      return names.map((name, i) => ({
        name,
        dur: timeMsAny(zip(names, durs)[i], els),
        delay: timeMsAny(zip(names, delays)[i], els),
        timing: zip(names, timings)[i] || '',
        iter: zip(names, iters)[i] || '1',
        unchecked: [zip(names, durs)[i], zip(names, delays)[i]]
          .some(t => t && looksTemporal(t) &&
                     timeMsAny(t, els) === null)}));
    };
    // Spinner exemption: name plus form. Loading-only text
    // (element and pseudo-element) and a size fitting the form; a
    // role or aria-label does not rescue a wide SALE banner.
    const loadingText = t => !t ||
      /^(loading|please wait|spinner|加载中?|载入中?|正在加载.*|\d{1,3}%?)$/i
        .test(t.trim());
    const pseudoText = el => {
      let out = '';
      for (const p of ['::before', '::after']) {
        try { const c = getComputedStyle(el, p).content;
          const m = /^"([\s\S]*)"$/.exec(c || '');
          if (m) out += m[1]; } catch (e) {}
      }
      return out.trim();
    };
    const spinnerExempt = (nm, els, selector) => {
      if (!/spin|spinner|loader|loading|shimmer|skeleton|progress|pulse/i
            .test(nm || '')) return false;
      if (!els || !els.length) return true;  // unmatched: name only
      return els.every(el => {
        const r = el.getBoundingClientRect();
        if (!loadingText((el.textContent || '').trim()) ||
            !loadingText(pseudoText(el))) return false;
        if (/shimmer|skeleton/i.test(nm))
          return r.height > 0 && r.height <= 160;
        if (/pulse/i.test(nm))
          return r.height > 0 && (r.height <= 64 ||
            (r.width <= 96 && r.height <= 96));
        if (/progress/i.test(nm) && r.height > 0 && r.height <= 16)
          return true;
        return r.width > 0 && r.width <= 96 &&
               r.height > 0 && r.height <= 96;
      });
    };
    const recordMeta = (map, els, meta) => {
      for (const el of els) {
        const cur = map.get(el);
        if (!cur || (meta.important && !cur.important) ||
            (meta.important === cur.important &&
             (specCmp(meta.spec, cur.spec) > 0 ||
              (specCmp(meta.spec, cur.spec) === 0 &&
               meta.order >= cur.order))))
          map.set(el, meta);
      }
    };
    const checkDecl = (style, where, els, selector, meta) => {
      els = els || [];
      const resolveEls = els.length ? els : [document.documentElement];
      let trans = [];
      if (style.getPropertyValue('transition-duration') ||
          style.getPropertyValue('transition-property'))
        trans = longhandEntries(style, 'transition', resolveEls, where);
      else if (style.getPropertyValue('transition'))
        trans = parseShorthand(style.getPropertyValue('transition'),
                               'transition', resolveEls, where);
      for (const e of trans) {
        if (e.unchecked) unchecked('transition', where);
        if (e.prop === 'none') continue;
        if (e.dur !== null && e.dur > 0) {
          hasTransition = true;
          for (const el of els) transitionEls.add(el);
          transitionSels.push({sel: selector, els, ...meta});
          recordMeta(transMeta, els, meta);
        }
        if (e.prop === 'all' && e.dur > 0)
          for (const el of els) transitionAllEls.add(el);
        else if (isLayout(e.prop) && (e.dur === null || e.dur > 0))
          issue(`craft: transition animates layout ` +
            `property ${e.prop} (${where})`);
        if (e.dur !== null && e.dur > 500)
          warnCraft(`craft: transition duration ` +
            `${Math.round(e.dur)}ms over 500ms (${where})`);
        if (e.delay !== null && e.delay > 300)
          warnCraft(`craft: transition delay ` +
            `${Math.round(e.delay)}ms over 300ms, press feedback ` +
            `arrives late (${where})`);
        if (isLinearTok(e.timing) && e.dur > 0)
          warnCraft(`craft: linear transition easing, use ` +
            `ease-out (${where})`);
      }
      let anims = [];
      if (style.getPropertyValue('animation-name') ||
          style.getPropertyValue('animation-duration'))
        anims = longhandEntries(style, 'animation', resolveEls, where);
      else if (style.getPropertyValue('animation'))
        anims = parseShorthand(style.getPropertyValue('animation'),
                               'animation', resolveEls, where);
      for (const e of anims) {
        if (!e.name || e.name === 'none') continue;
        if (e.unchecked) unchecked('animation', where);
        hasKeyframeAnim = true; referencedAnims.add(e.name);
        for (const el of els) animatedEls.add(el);
        animatedSels.push({sel: selector, els, ...meta});
        recordMeta(animMeta, els, meta);
        const infinite = e.iter === 'infinite';
        const iterN = infinite ? Infinity : parseFloat(e.iter);
        const exempt = spinnerExempt(e.name, els, selector);
        const total = e.dur !== null && isFinite(iterN)
          ? e.dur * iterN + Math.max(0, e.delay || 0) : null;
        if (infinite && !exempt)
          issue(`craft: infinite animation "${e.name}" ` +
            `duration ${e.dur === null ? '?' : Math.round(e.dur)}ms, ` +
            `not a spinner/shimmer form (${where})`);
        else if (total !== null && total > 500 && !exempt)
          warnCraft(e.dur > 500
            ? `craft: animation duration ${Math.round(e.dur)}ms ` +
              `over 500ms (${where})`
            : `craft: animation "${e.name}" total ` +
              `${Math.round(total)}ms over 500ms ` +
              `(duration x iterations + delay) (${where})`);
        if (isLinearTok(e.timing) && e.dur > 0 && !exempt && !infinite)
          warnCraft(`craft: linear animation easing, use ease-out (${where})`);
      }
    };
    const visualRe = /^(color|background|border|outline|box-shadow|transform|opacity|text-decoration|filter|scale|rotate|translate|font-weight|visibility|display|fill|stroke|backdrop-filter|content|animation-name|width|height|padding|margin|font-size|letter-spacing|top|left|right|bottom|inset|clip-path|mask)/;
    const declList = style => { const out = [];
      for (let i = 0; i < style.length; i++) {
        const v = style.getPropertyValue(style[i]);
        if (v) out.push([style[i], v,
                  style.getPropertyPriority(style[i]) === 'important']);
      }
      for (const p of ['background','border','outline','box-shadow',
                       'transform','color','opacity','transition',
                       'animation'])
        if (style.getPropertyValue(p) &&
            !out.some(d => d[0] === p))
          out.push([p, style.getPropertyValue(p),
                    style.getPropertyPriority(p) === 'important']);
      return out; };
    const expandProp = p => ({
      'background': ['background-color','background-image'],
      'border': ['border-top-width','border-top-style','border-top-color'],
      'outline': ['outline-width','outline-style','outline-color'],
      'text-decoration': ['text-decoration-line','text-decoration-color'],
    }[p] || [p]);
    const probeEl = document.createElement('div');
    probeEl.style.cssText = 'position:absolute;visibility:hidden;' +
      'pointer-events:none;left:-9999px;top:0;transition:none!important;animation:none!important';
    document.body.appendChild(probeEl);
    const normVal = v => (v || '').trim().toLowerCase()
      .replace(/\s+/g, ' ');
    // Micro differences are not feedback: colour channels under
    // 2/255, scale under 0.005, sub-pixel lengths, opacity <0.01.
    const microSame = (prop, pv, bv) => {
      if (pv === bv) return true;
      const nums = s => [...s.matchAll(/-?[\d.]+/g)]
        .map(m => parseFloat(m[0]));
      if (pv.replace(/-?[\d.]+/g, '#') !==
          bv.replace(/-?[\d.]+/g, '#')) return false;
      const a = nums(pv), b = nums(bv);
      if (a.length !== b.length || !a.length) return false;
      const units = [...pv.matchAll(/-?[\d.]+([a-z%]*)/g)]
        .map(m => m[1]);
      return a.every((n, i) => {
        const d = Math.abs(n - b[i]);
        if (/color|background|shadow|fill|stroke/.test(prop) &&
            (pv.includes('rgb') || pv.includes('color(')))
          return d < 2 || (n <= 1 && b[i] <= 1 && d < 2 / 255);
        if (units[i] === 'px') return d < 0.5;
        if (units[i] === 'deg') return d < 0.1;
        if (units[i] === '%') return d < 0.5;
        if (prop === 'transform' || prop === 'scale') return d < 0.005;
        if (prop === 'opacity') return d < 0.01;
        return d < 0.01;
      });
    };
    const customOnlyDiff = (custom, el) => {
      for (const [p, d] of custom) {
        if (!usedCustom.has(p)) continue;
        const cur = normVal(getComputedStyle(el).getPropertyValue(p));
        const next = normVal(resolveVars(d.value, el) || d.value);
        if (cur !== next && !microSame('color', next, cur)) return true;
      }
      return false;
    };
    // eff: cascade-merged declarations for one (credit, target)
    // pair, so a later same-colour !important override cancels an
    // earlier real hover.
    const stateVerdict = (eff, el, sel) => {
      const pseudo = /::(before|after)\b/.exec(sel);
      const custom = new Map([...eff].filter(([p]) => p.startsWith('--')));
      const visual = [...eff].filter(([p]) => visualRe.test(p));
      if (!visual.length)
        return customOnlyDiff(custom, el) ? 'diff' : 'empty';
      const base = pseudo ? getComputedStyle(el, '::' + pseudo[1])
                          : getComputedStyle(el);
      if (pseudo) {
        const contentDecl = eff.get('content');
        const baseContent = normVal(base.content);
        const nextContent = contentDecl
          ? normVal(resolveVars(contentDecl.value, el, custom) || '')
          : baseContent;
        const hasContent = c => c && c !== 'none' && c !== 'normal';
        if (!hasContent(baseContent) && !hasContent(nextContent))
          return 'empty';
        const opDecl = eff.get('opacity');
        const baseOp = parseFloat(base.opacity);
        const nextOp = opDecl
          ? parseFloat(resolveVars(opDecl.value, el, custom)) : baseOp;
        if (!(baseOp > 0.01) && !(nextOp > 0.01)) return 'empty';
      }
      const effVal = p => eff.has(p)
        ? normVal(resolveVars(eff.get(p).value, el, custom) || '')
        : null;
      const sideName = side =>
        side[0].toUpperCase() + side.slice(1);
      const borderVisible = side => {
        const st = effVal(`border-${side}-style`) ||
          effVal('border-style') ||
          normVal(base[`border${sideName(side)}Style`]);
        const wd = effVal(`border-${side}-width`) ||
          effVal('border-width') ||
          normVal(base[`border${sideName(side)}Width`]);
        return st && st !== 'none' && st !== 'hidden' &&
               parseFloat(wd) > 0;
      };
      const outlineVisible = () => {
        const st = effVal('outline-style') || normVal(base.outlineStyle);
        const wd = effVal('outline-width') || normVal(base.outlineWidth);
        return st && st !== 'none' && st !== 'hidden' &&
               parseFloat(wd) > 0;
      };
      let unknown = false;
      for (const [p, d] of visual) {
        if (p === 'outline-offset' && !outlineVisible()) continue;
        if (/^border-(top|right|bottom|left)-color$/.test(p) &&
            !borderVisible(p.split('-')[1])) continue;
        if (p === 'border-color' &&
            !['top','right','bottom','left'].some(borderVisible))
          continue;
        if (p === 'outline-color' && !outlineVisible()) continue;
        if (p === 'text-decoration-color') {
          const line = effVal('text-decoration-line') ||
            normVal(base.textDecorationLine);
          if (!line || line === 'none') continue;
        }
        if (/^(top|left|right|bottom|inset)/.test(p) &&
            normVal(base.position) === 'static' && !eff.has('position'))
          continue;
        if (p === 'animation-name') {
          const v = effVal(p);
          if (v && v !== 'none' &&
              v !== normVal(base.animationName)) return 'diff';
          continue;
        }
        const resolved = resolveVars(d.value, el, custom);
        if (resolved === null) { unknown = true; continue; }
        probeEl.style.cssText = 'position:absolute;visibility:hidden;' +
          'pointer-events:none;left:-9999px;top:0;transition:none!important;animation:none!important';
        try { probeEl.style.setProperty(p, resolved); } catch (e) {}
        const pc = getComputedStyle(probeEl);
        for (const lh of expandProp(p)) {
          let pv = normVal(pc.getPropertyValue(lh));
          let bv = normVal(base.getPropertyValue(lh));
          const identity = {transform: 'matrix(1, 0, 0, 1, 0, 0)',
            scale: '1', rotate: '0deg', translate: '0px'};
          if (identity[lh]) {
            if (pv === 'none') pv = identity[lh];
            if (bv === 'none') bv = identity[lh];
          }
          if (!pv) { unknown = true; continue; }
          if (!microSame(lh, pv, bv)) return 'diff';
        }
      }
      if (custom.size && customOnlyDiff(custom, el)) return 'diff';
      return unknown ? 'unknown' : 'same';
    };
    const clickableSel = 'a[href],button,[role=button],[role=tab],' +
      '[role=menuitem],summary,input[type=button],input[type=submit],' +
      'input[type=reset]';
    const registerState = (kind, sel, style, order) => {
      const bs = baseSel(sel);
      const targetEls = matchedEls(bs);
      const decls = declList(style)
        .filter(([p]) => visualRe.test(p) || p.startsWith('--'));
      if (!decls.length) return;
      if (targetEls === null) {
        stateUnevaluable[kind].push(bs); return;
      }
      if (!targetEls.length) return;
      // Sibling feedback (.btn:hover + .hint) credits the trigger
      // when the changed element is not itself clickable.
      const pseudoAt = sel.search(/:(hover|active|focus-visible|focus)\b/);
      let triggerEls = targetEls;
      if (pseudoAt > 0) {
        let end = sel.length, d = 0;
        for (let i = pseudoAt; i < sel.length; i++) {
          if (sel[i] === '(' || sel[i] === '[') d++;
          if (sel[i] === ')' || sel[i] === ']') d--;
          if (d === 0 && /[\s>+~]/.test(sel[i]) && i > pseudoAt) {
            end = i; break; }
        }
        const found = matchedEls(baseSel(sel.slice(0, end)));
        if (found && found.length) triggerEls = found;
      }
      const clickableTargets = targetEls.filter(el =>
        safeMatches(el, clickableSel));
      const creditEls = clickableTargets.length
        ? clickableTargets : triggerEls;
      const spec = specificity(sel);
      for (const credit of creditEls) {
        const targets = targetEls.includes(credit) ? [credit]
          : targetEls.length * creditEls.length > 2000
            ? [targetEls[0]] : targetEls;
        for (const target of targets)
          stateCands[kind].push({credit, target, sel, decls, spec, order});
      }
    };
    const reducedDisables = style => {
      const get = p => style.getPropertyValue(p);
      const prio = p => style.getPropertyPriority(p) === 'important';
      const nearInstant = v => splitTop(v || '').some(t => {
        const ms = timeMs(t, document.documentElement);
        return ms !== null && ms <= 100; });
      const anim = /(^|,)\s*none\s*(,|$)/.test(get('animation-name')) ||
        nearInstant(get('animation-duration')) ||
        splitTop(get('animation-iteration-count')).some(t => t === '1') ||
        (get('animation') &&
         /(^|[\s,])none([\s,]|$)/.test(get('animation')));
      const trans = /(^|,)\s*none\s*(,|$)/.test(get('transition-property')) ||
        nearInstant(get('transition-duration')) ||
        (get('transition') &&
         /(^|[\s,])none([\s,]|$)/.test(get('transition')));
      return {anim, trans,
              animImportant: prio('animation') ||
                prio('animation-name') || prio('animation-duration') ||
                prio('animation-iteration-count'),
              transImportant: prio('transition') ||
                prio('transition-property') ||
                prio('transition-duration')};
    };
    const resolveNested = (sel, parents) => {
      if (!parents || !parents.length) return [sel];
      if (sel.includes('&')) {
        const parent = parents.length === 1 ? parents[0]
          : ':is(' + parents.join(', ') + ')';
        return [sel.replace(/&/g, parent)];
      }
      return parents.map(p => p + ' ' + sel);
    };
    const walkRules = (rules, ctx) => { for (const rule of rules) {
      const ctor = rule.constructor ? rule.constructor.name : '';
      if (ctor === 'CSSKeyframesRule' || rule.type === 7) {
        const props = [];
        for (const kf of rule.cssRules || [])
          for (let i = 0; i < kf.style.length; i++) {
            if (isLayout(kf.style[i])) props.push(kf.style[i]);
            for (const m of kf.style.getPropertyValue(kf.style[i])
                   .matchAll(/var\(\s*(--[\w-]+)/g)) usedCustom.add(m[1]);
          }
        if (props.length) keyframeLayout[rule.name] = [...new Set(props)];
        continue;
      }
      if (ctor === 'CSSImportRule') {
        if (!supportsEval(rule.supportsText)) continue;
        const ev = mediaEval(rule.media && rule.media.mediaText);
        if (!ev.applies && !ev.reduced) continue;
        try {
          if (rule.styleSheet && rule.styleSheet.cssRules)
            walkRules(rule.styleSheet.cssRules,
              {...ctx, applies: ctx.applies && ev.applies,
               state: ctx.state && ev.state,
               reduced: ctx.reduced || ev.reduced});
        } catch (e) { unreadableSheets++; }
        continue;
      }
      if (ctor === 'CSSMediaRule' || rule.type === 4) {
        const ev = mediaEval(rule.conditionText ||
          (rule.media && rule.media.mediaText) || '');
        if (ev.applies)
          walkRules(rule.cssRules,
            {...ctx, state: ctx.state && ev.state});
        if (ev.reduced)
          walkRules(rule.cssRules, {...ctx, reduced: true});
        continue;
      }
      if (ctor === 'CSSSupportsRule' || rule.type === 12) {
        if (supportsEval(rule.conditionText))
          walkRules(rule.cssRules, ctx);
        continue;
      }
      if (ctor === 'CSSContainerRule') {
        if (containerEval(rule.conditionText))
          walkRules(rule.cssRules, ctx);
        continue;
      }
      if (ctor === 'CSSStartingStyleRule') {
        walkRules(rule.cssRules, {...ctx, state: false});
        continue;
      }
      if (!rule.selectorText && rule.cssRules &&
          ctor !== 'CSSNestedDeclarations') {
        walkRules(rule.cssRules, ctx);  // @layer, @scope, grouping
        continue;
      }
      if (!rule.style) continue;
      const order = ++orderSeq;
      const rawSels = rule.selectorText
        ? splitTop(rule.selectorText) : ['&'];
      const sels = rawSels.flatMap(s => resolveNested(s, ctx.parents));
      for (const [p, v] of declList(rule.style)) {
        if (p.startsWith('--tw-')) tailwindEvidence = true;
        for (const m of String(v).matchAll(/var\(\s*(--[\w-]+)/g))
          usedCustom.add(m[1]);
      }
      if (ctx.reduced) {
        const dis = reducedDisables(rule.style);
        if (dis.anim || dis.trans) {
          for (const sel of sels) {
            const bs = baseSel(sel);
            const els = matchedEls(bs) || [];
            if (dis.anim) {
              const meta = {spec: specificity(sel), order,
                            important: dis.animImportant};
              recordMeta(reducedAnim, els, meta);
              reducedAnimSels.push({sel: bs, ...meta});
            }
            if (dis.trans) {
              const meta = {spec: specificity(sel), order,
                            important: dis.transImportant};
              recordMeta(reducedTrans, els, meta);
              reducedTransSels.push({sel: bs, ...meta});
            }
          }
        }
        if (rule.cssRules && rule.cssRules.length)
          walkRules(rule.cssRules, {...ctx, parents: sels});
        continue;
      }
      if (!ctx.applies) continue;
      const where = rule.selectorText
        ? rule.selectorText.slice(0, 40)
        : (ctx.parents || []).join(', ').slice(0, 40);
      for (const sel of sels) {
        if (/\\:(hover|active)/.test(sel)) tailwindEvidence = true;
        const els = matchedEls(baseSel(sel)) || [];
        if (ctx.state) {
          if (/:hover\b/.test(sel))
            registerState('hover', sel, rule.style, order);
          if (/:active\b/.test(sel))
            registerState('active', sel, rule.style, order);
          if (/:(focus-visible|focus)\b/.test(sel) &&
              !/:focus-within\b/.test(sel))
            registerState('focus', sel, rule.style, order);
        }
        if (/:hover\b|:active\b/.test(sel) && els.length) {
          const lp = declList(rule.style).map(d => d[0])
            .filter(isLayout);
          if (lp.length) stateLayout.push({sel, props: lp, els});
        }
        // Unmatched selectors checked too: .toast.show motion
        // counts before JS adds the class.
        checkDecl(rule.style, where, els, sel,
          {spec: specificity(sel), order, inline: false,
           important: rule.style.getPropertyPriority('animation') ===
             'important' ||
             rule.style.getPropertyPriority('transition') ===
             'important'});
      }
      if (rule.cssRules && rule.cssRules.length)
        walkRules(rule.cssRules, {...ctx, parents: sels});
    } };
    for (const sheet of document.styleSheets) {
      if (sheet.disabled) continue;
      const ev = mediaEval((sheet.media && sheet.media.mediaText) || '');
      if (!ev.applies && !ev.reduced) continue;
      try { walkRules(sheet.cssRules,
        {applies: ev.applies, state: ev.state, reduced: ev.reduced,
         parents: null}); }
      catch (e) { unreadableSheets++; }
    }
    if (unreadableSheets)
      geoWarnings.push(`craft: ${unreadableSheets} stylesheet(s) unreadable ` +
        'in the probe, their hover/active/motion rules are unchecked');
    for (const el of [...document.querySelectorAll('[style]')]
           .slice(0, 5000)) {
      for (const m of (el.getAttribute('style') || '')
             .matchAll(/var\(\s*(--[\w-]+)/g)) usedCustom.add(m[1]);
      checkDecl(el.style, name(el), [el], '',
        {spec: [1, 0, 0], order: ++orderSeq, inline: true,
         important: el.style.getPropertyPriority('animation') ===
           'important' ||
           el.style.getPropertyPriority('transition') === 'important'});
    }
    // Resolve state candidates through the cascade.
    const stateOk = {hover: new Set(), active: new Set(),
                     focus: new Set()};
    const verdictCache = new Map();
    let warnedUnknownState = false;
    for (const kind of ['hover', 'active', 'focus']) {
      const byCredit = new Map();
      for (const cand of stateCands[kind]) {
        if (!byCredit.has(cand.credit))
          byCredit.set(cand.credit, new Map());
        const byTarget = byCredit.get(cand.credit);
        if (!byTarget.has(cand.target)) byTarget.set(cand.target, []);
        byTarget.get(cand.target).push(cand);
      }
      for (const [credit, byTarget] of byCredit) {
        for (const [target, cands] of byTarget) {
          const eff = new Map();
          for (const cand of cands)
            for (const [p, v, important] of cand.decls) {
              const cur = eff.get(p);
              const next = {value: v, important, spec: cand.spec,
                            order: cand.order};
              if (!cur || (important && !cur.important) ||
                  (important === cur.important &&
                   (specCmp(cand.spec, cur.spec) > 0 ||
                    (specCmp(cand.spec, cur.spec) === 0 &&
                     cand.order >= cur.order))))
                eff.set(p, next);
            }
          const sel = cands[cands.length - 1].sel;
          const base = getComputedStyle(target);
          const cacheKey = kind + '|' + sel + '|' +
            [...eff].map(([p, d]) => p + ':' + d.value).join(';') +
            '|' + [...eff.keys()]
              .map(p => base.getPropertyValue(p)).join(';');
          let verdict = verdictCache.get(cacheKey);
          if (verdict === undefined) {
            verdict = stateVerdict(eff, target, sel);
            verdictCache.set(cacheKey, verdict);
          }
          if (verdict === 'diff') stateOk[kind].add(credit);
          else if (verdict === 'unknown') {
            stateOk[kind].add(credit);
            if (kind !== 'focus' && !warnedUnknownState) {
              warnedUnknownState = true;
              geoWarnings.push('craft: could not verify a hover/active ' +
                'style differs from the normal state, counted as ' +
                'state (' + sel.slice(0, 40) + ')');
            }
          }
        }
      }
    }
    probeEl.remove();
    for (const nm of referencedAnims)
      if (keyframeLayout[nm])
        issue(`craft: @keyframes ${nm} animates layout ` +
          `propert${keyframeLayout[nm].length > 1 ? 'ies' : 'y'} ` +
          keyframeLayout[nm].join(', '));
    let allLayoutIssue = false;
    for (const sl of stateLayout) {
      if (!sl.els.some(el => transitionAllEls.has(el))) continue;
      allLayoutIssue = true;
      for (const p of [...new Set(sl.props)])
        issue(`craft: transition: all animates layout ` +
          `property ${p} on hover/active (${sl.sel.slice(0, 40)})`);
    }
    if (transitionAllEls.size && !allLayoutIssue)
      geoWarnings.push('craft: transition: all animates layout ' +
        'properties too, name transform/opacity/colour instead');
    // Reduced coverage: every animated element needs an
    // animation-disabling rule (transition-only and fake universal
    // `html .nonexistent` do not count). A cover that may lose on
    // specificity/order/layers warns instead of passing silently.
    const coverVerdict = (meta, cover) => {
      if (!cover) return 'uncovered';
      if (cover.important && !(meta && meta.inline && meta.important))
        return 'covered';
      if (meta && (meta.inline || meta.important)) return 'uncertain';
      if (!meta) return 'covered';
      const cmp = specCmp(cover.spec, meta.spec);
      if (cmp > 0 || (cmp === 0 && cover.order >= meta.order))
        return 'covered';
      return 'uncertain';
    };
    const selCover = (entry, reducedSels) => {
      let best = 'uncovered';
      for (const r of reducedSels) {
        const universal = /^(\*|html|body|:root)(::(before|after))?$/
          .test(r.sel);
        const textual = universal || r.sel === entry.sel ||
          (entry.sel && entry.sel.startsWith(r.sel) &&
           /[\s>+~.:#\[]/.test(entry.sel[r.sel.length] || ''));
        if (!textual) continue;
        const v = coverVerdict(entry, r);
        if (v === 'covered') return 'covered';
        if (v === 'uncertain') best = 'uncertain';
      }
      return best;
    };
    // Cover lookup falls back to selector matching so elements
    // past the matched-element cap still get universal cover.
    const coverFor = (el, map, sels) => {
      if (map.has(el)) return map.get(el);
      let best = null;
      for (const r of sels)
        if (safeMatches(el, r.sel) &&
            (!best || (r.important && !best.important) ||
             (r.important === best.important &&
              specCmp(r.spec, best.spec) > 0)))
          best = r;
      return best;
    };
    if (hasKeyframeAnim) {
      let uncovered = 0, uncertain = 0;
      for (const el of animatedEls) {
        const v = coverVerdict(animMeta.get(el),
          coverFor(el, reducedAnim, reducedAnimSels));
        if (v === 'uncovered') uncovered++;
        else if (v === 'uncertain') uncertain++;
      }
      for (const entry of animatedSels) {
        if (entry.els.length) continue;
        const v = selCover(entry, reducedAnimSels);
        if (v === 'uncovered') uncovered++;
        else if (v === 'uncertain') uncertain++;
      }
      if (uncovered)
        issue('craft: keyframe animation with no ' +
          'prefers-reduced-motion rule disabling or shortening it');
      else if (uncertain)
        geoWarnings.push('craft: reduced-motion rule may not ' +
          'override the animation (specificity/order), verify it ' +
          'actually disables the animation');
    } else if (hasTransition) {
      let uncovered = 0;
      for (const el of transitionEls)
        if (coverVerdict(transMeta.get(el),
            coverFor(el, reducedTrans, reducedTransSels)) !== 'covered')
          uncovered++;
      for (const entry of transitionSels)
        if (!entry.els.length &&
            selCover(entry, reducedTransSels) !== 'covered')
          uncovered++;
      if (uncovered)
        geoWarnings.push(reducedTransSels.length
          ? 'craft: prefers-reduced-motion rule exists but may not ' +
            'override the transition (specificity/order); add ' +
            '!important or repeat the animated selector, e.g. ' +
            '@media (prefers-reduced-motion: reduce)' +
            '{*{transition-duration:.01ms !important}}'
          : 'craft: transitions with no prefers-reduced-motion ' +
            'rule; add @media (prefers-reduced-motion: reduce)' +
            '{*{transition-duration:.01ms !important}}');
    }
    hasCraftKeyframe = hasKeyframeAnim;
    // Tailwind classes count only with real evidence: script/link,
    // generated .hover\: rules, or --tw- declarations in CSSOM. A
    // comment mentioning --tw- is not evidence.
    const hasTailwind = tailwindEvidence ||
      [...document.scripts].some(s => /tailwind/i.test(s.src || '')) ||
      [...document.querySelectorAll('link[href]')]
        .some(l => /tailwind/i.test(l.href || ''));
    // JS handlers: the mutation must be inside the callback, not
    // elsewhere in the script.
    const mutationRe = /\.style\s*\.\s*[\w-]+\s*=|\.style\.setProperty|classList\.(add|toggle|replace)|className\s*=|setAttribute\(\s*['"](style|class)|dataset\.[\w-]+\s*=|\.animate\s*\(/;
    const scriptTexts = [...document.scripts]
      .map(s => s.textContent || '')
      .filter(t => !/geoIssues|design-probe|axe\.run/.test(t));
    const braceBody = (t, openAt) => {
      let d = 0;
      for (let i = openAt; i < t.length; i++) {
        if (t[i] === '{') d++;
        if (t[i] === '}' && --d === 0) return t.slice(openAt, i + 1);
      }
      return t.slice(openAt);
    };
    const fnBody = fname => {
      for (const t of scriptTexts) {
        const re = new RegExp(
          '(?:function\\s+' + fname + '\\s*\\([^)]*\\)|' +
          '(?:const|let|var)\\s+' + fname +
          '\\s*=\\s*(?:\\([^)]*\\)|[\\w$]+)\\s*=>|' +
          fname + '\\s*=\\s*function\\s*\\([^)]*\\))\\s*\\{');
        const m = re.exec(t);
        if (m) return braceBody(t, m.index + m[0].length - 1);
        const arrow = new RegExp(
          '(?:const|let|var)\\s+' + fname +
          '\\s*=\\s*(?:\\([^)]*\\)|[\\w$]+)\\s*=>\\s*([^;\\n]+)');
        const am = arrow.exec(t);
        if (am) return am[1];
      }
      return null;
    };
    const handlerBodyCounts = body => {
      if (!body) return false;
      const c = body.replace(/\/\*[\s\S]*?\*\//g, '')
                    .replace(/\/\/[^\n]*/g, '');
      const delayed = /setTimeout\s*\([\s\S]*?,\s*(\d+)\s*\)/.exec(c);
      if (delayed && parseInt(delayed[1], 10) > 300 &&
          !mutationRe.test(c.replace(delayed[0], ''))) return false;
      if (mutationRe.test(c)) return true;
      for (const m of c.matchAll(/(?:^|[^\w$.])([A-Za-z_$][\w$]*)\s*\(/g)) {
        if (['if','for','while','return','typeof','setTimeout',
             'requestAnimationFrame'].includes(m[1])) continue;
        const inner = fnBody(m[1]);
        if (inner !== null && mutationRe.test(inner)) return true;
      }
      return false;
    };
    const jsHoverEls = new Set(), jsActiveEls = new Set();
    let jsGlobalHover = false, jsGlobalActive = false;
    for (const t of scriptTexts) {
      const varSels = {};
      for (const m of t.matchAll(
            /(?:const|let|var)\s+([\w$]+)\s*=\s*document\.querySelector(?:All)?\(\s*['"]([^'"]+)['"]/g))
        varSels[m[1]] = m[2];
      for (const m of t.matchAll(
            /(?:const|let|var)\s+([\w$]+)\s*=\s*document\.getElementById\(\s*['"]([^'"]+)['"]/g))
        varSels[m[1]] = '#' + CSS.escape(m[2]);
      const credit = (kind, receiver) => {
        let sels = [];
        const q = /querySelector(?:All)?\(\s*['"]([^'"]+)['"]/
          .exec(receiver);
        const byId = /getElementById\(\s*['"]([^'"]+)['"]/
          .exec(receiver);
        if (q) sels = [q[1]];
        else if (byId) sels = ['#' + CSS.escape(byId[1])];
        else if (varSels[receiver.trim()])
          sels = [varSels[receiver.trim()]];
        let matchedAny = false;
        for (const sel of sels) {
          const els = matchedEls(sel);
          if (els && els.length) { matchedAny = true;
            for (const el of els)
              (kind === 'hover' ? jsHoverEls : jsActiveEls).add(el);
          }
        }
        if (!matchedAny) {
          if (kind === 'hover') jsGlobalHover = true;
          else jsGlobalActive = true;
        }
      };
      for (const m of t.matchAll(
            /([\w$]+(?:\([^)]*\))?(?:\.[\w$]+(?:\([^)]*\))?)*)\.addEventListener\(\s*['"](mouseover|mouseenter|pointerover|mousedown|pointerdown|touchstart)['"]\s*,\s*/g)) {
        const kind = /over|enter/.test(m[2]) ? 'hover' : 'active';
        const rest = t.slice(m.index + m[0].length);
        let body = null;
        const named = /^([A-Za-z_$][\w$]*)\s*[,)]/.exec(rest);
        if (named) body = fnBody(named[1]);
        else {
          const braceAt = rest.indexOf('{');
          const arrowAt = rest.indexOf('=>');
          if (braceAt >= 0 && (arrowAt < 0 || braceAt < arrowAt + 40))
            body = braceBody(rest, braceAt);
          else if (arrowAt >= 0) body = rest.slice(arrowAt, arrowAt + 200);
        }
        if (handlerBodyCounts(body)) credit(kind, m[1]);
      }
      for (const m of t.matchAll(
            /([\w$]+)\.(onmouseover|onmouseenter|onmousedown|onpointerdown|ontouchstart)\s*=\s*/g)) {
        const kind = /over|enter/.test(m[2]) ? 'hover' : 'active';
        const rest = t.slice(m.index + m[0].length);
        const braceAt = rest.indexOf('{');
        const body = braceAt >= 0 ? braceBody(rest, braceAt)
                                  : rest.slice(0, 200);
        if (handlerBodyCounts(body)) credit(kind, m[1]);
      }
    }
    const handlerCounts = code => {
      if (!code) return false;
      const c = code.replace(/\/\*[\s\S]*?\*\//g, '')
                    .replace(/\/\/[^\n]*/g, '').trim();
      if (!c) return false;
      if (handlerBodyCounts(c)) return true;
      const calls = [...c.matchAll(/(?:^|[^\w$.])([A-Za-z_$][\w$]*)\s*\(/g)]
        .map(m => m[1])
        .filter(fn => !['void','if','for','while','return','typeof',
                        'setTimeout','requestAnimationFrame'].includes(fn));
      // Defined-but-empty does not count; undefined may be external.
      return calls.some(fn => fnBody(fn) === null);
    };
    const clickables = [...document.querySelectorAll(clickableSel)]
      .filter(el => vis(el) && !el.disabled);
    const opacityChain = el => { let o = 1;
      for (let n = el; n; n = n.parentElement)
        o *= parseFloat(getComputedStyle(n).opacity);
      return o; };
    for (const el of clickables)
      // A hidden-until-dirty save bar (opacity 0, pointer-events
      // none until shown) is a pattern, not a dead button.
      if (getComputedStyle(el).pointerEvents === 'none' &&
          opacityChain(el) > 0.05 &&
          !el.closest('[hidden],[aria-hidden="true"],[inert]'))
        issue(`craft: clickable element has pointer-events: none, ` +
          `it cannot be hovered or pressed: ${name(el)}`);
    const hasState = (el, kind) => {
      const cls = typeof el.className === 'string' ? el.className : '';
      if (hasTailwind &&
          new RegExp('(^|\\s)' + kind + ':').test(cls)) return true;
      if (kind === 'hover' && (jsHoverEls.has(el) ||
          handlerCounts(el.getAttribute('onmouseover')) ||
          handlerCounts(el.getAttribute('onmouseenter')))) return true;
      if (kind === 'active' && (jsActiveEls.has(el) ||
          handlerCounts(el.getAttribute('onmousedown')) ||
          handlerCounts(el.getAttribute('onpointerdown')) ||
          handlerCounts(el.getAttribute('ontouchstart')))) return true;
      if (stateOk[kind].has(el)) return true;
      return stateUnevaluable[kind].some(sel => safeMatches(el, sel));
    };
    const silent = [], noActive = [], noHover = [];
    for (const el of clickables) {
      const h = hasState(el, 'hover'), a = hasState(el, 'active');
      if (!h && !a) silent.push(el);
      else if (!a) noActive.push(el);
      else if (!h) noHover.push(el);
    }
    const silentButtons = silent.filter(el =>
      /^(BUTTON|INPUT)$/.test(el.tagName) ||
      el.getAttribute('role') === 'button');
    const silentSink = (unreadableSheets || jsGlobalHover ||
                        jsGlobalActive) ? geoWarnings : geoIssues;
    if (silentButtons.length === 1)
      silentSink.push(`craft: silent button, no hover/active style: ${name(silentButtons[0])}`);
    else if (silentButtons.length > 1)
      silentSink.push(`craft: ${silentButtons.length} silent buttons ` +
        'with no hover/active style, e.g. ' + name(silentButtons[0]));
    if (clickables.length && silent.length === clickables.length &&
        !silentButtons.length)
      silentSink.push('craft: no hover/active styling on any clickable element');
    else if (silent.length && silent.length > silentButtons.length)
      geoWarnings.push(`craft: ${silent.length - silentButtons.length} ` +
        'clickable element(s) lack hover/active style, e.g. ' +
        name(silent.find(el => !silentButtons.includes(el))));
    if (noActive.length)
      geoWarnings.push(`craft: ${noActive.length} clickable element(s) ` +
        'have hover but no active/press style, e.g. ' + name(noActive[0]));
    if (noHover.length)
      geoWarnings.push(`craft: ${noHover.length} clickable element(s) ` +
        'have active but no hover style, e.g. ' + name(noHover[0]));
  } catch (e) { geoWarnings.push('craft check error: ' + e.message); }
  // Fixed/sticky overlay occlusion & mobile initial-viewport (scroll=0) checks.
  const isDialog = el => el.matches('dialog,[role=dialog],[aria-modal=true]') ||
    !!el.closest('dialog,[role=dialog],[aria-modal=true]');
  const scrollClipRect = el => {
    let left = 0, top = 0, right = W, bottom = innerHeight;
    for (let a = el.parentElement; a && a !== document.body; a = a.parentElement) {
      const s = getComputedStyle(a);
      if (['hidden','clip','auto','scroll'].includes(s.overflowX) ||
          ['hidden','clip','auto','scroll'].includes(s.overflowY)) {
        const ar = a.getBoundingClientRect();
        left = Math.max(left, ar.left);
        top = Math.max(top, ar.top);
        right = Math.min(right, ar.right);
        bottom = Math.min(bottom, ar.bottom);
      }
    }
    return {left, top, right, bottom};
  };
  const findOverlayAncestor = node => {
    for (let a = node; a && a !== document.body; a = a.parentElement) {
      const pos = getComputedStyle(a).position;
      if ((pos === 'fixed' || pos === 'sticky') && vis(a) && !isDialog(a)) return a;
    }
    return null;
  };
  const coveredByOverlay = new Map();
  for (const el of focusables) {
    if (el.closest('[inert]') || el.getAttribute('aria-disabled') === 'true') continue;
    if (findOverlayAncestor(el)) continue;
    const r = el.getBoundingClientRect();
    const cx = r.left + r.width / 2, cy = r.top + r.height / 2;
    const clip = scrollClipRect(el);
    if (cx < clip.left || cy < clip.top || cx >= clip.right || cy >= clip.bottom) continue;
    const hit = document.elementFromPoint(cx, cy);
    if (!hit || el.contains(hit)) continue;
    const lab = hit.closest('label');
    if (lab && lab.control === el) continue;
    const overlay = findOverlayAncestor(hit);
    if (overlay) {
      const entry = coveredByOverlay.get(overlay) || {count: 0, first: name(el)};
      entry.count++;
      coveredByOverlay.set(overlay, entry);
    }
  }
  for (const [overlay, info] of coveredByOverlay) {
    geoIssues.push(`fixed/sticky overlay ${name(overlay)} covers ${info.count} interactive control(s), e.g. ${info.first}`);
  }
  if (W <= 480) {
    for (const el of all) {
      if (!vis(el) || isDialog(el)) continue;
      if (getComputedStyle(el).position !== 'fixed') continue;
      const r = el.getBoundingClientRect();
      const vh = Math.max(0, Math.min(r.bottom, innerHeight) - Math.max(r.top, 0));
      const vw = Math.max(0, Math.min(r.right, W) - Math.max(r.left, 0));
      if (vw >= W * 0.5 && vh > innerHeight * 0.35) {
        const pct = Math.round((vh / innerHeight) * 100);
        geoWarnings.push(`fixed overlay covers ${pct}% of initial mobile viewport (${name(el)}), consider making it compact or collapsible`);
      }
    }
    const asides = [...document.querySelectorAll('aside,[role=complementary]')].filter(el => vis(el) && !isDialog(el));
    const primaries = [...document.querySelectorAll('main,[role=grid],table')].filter(el => vis(el) && !isDialog(el));
    for (const aside of asides) {
      const ar = aside.getBoundingClientRect();
      if (ar.height < innerHeight * 0.45) continue;
      const pushed = primaries.find(p => !aside.contains(p) && !p.contains(aside) &&
        p.getBoundingClientRect().top >= Math.max(ar.bottom - 8, innerHeight - 40));
      if (pushed) {
        geoWarnings.push(`secondary panel (${name(aside)}) pushes primary content below the initial mobile fold`);
        break;
      }
    }
  }
  // Fixed bottom bar covering the last in-flow element at max scroll.
  const bars = [...all].filter(el => vis(el) &&
    getComputedStyle(el).position === 'fixed' &&
    Math.abs(el.getBoundingClientRect().bottom - innerHeight) < 2);
  if (bars.length) {
    const flow = [...document.querySelectorAll('main *,body > *')].filter(el => vis(el) &&
      getComputedStyle(el).position === 'static' && el.children.length === 0);
    const last = flow[flow.length - 1];
    if (last) { const docBottom = last.getBoundingClientRect().bottom + scrollY;
      const reachable = docBottom - (document.documentElement.scrollHeight - innerHeight);
      for (const bar of bars) if (reachable > innerHeight - bar.getBoundingClientRect().height)
        geoIssues.push(`fixed bottom bar covers last element ${name(last)}`);
    }
  }
})();
"""

VERIFY_RUNNER = r"""
<script>
(async () => {
  const out = {issues: [], warnings: [], width: innerWidth, hasAnimation: false, hasKeyframe: false,
               darkMatches: matchMedia('(prefers-color-scheme: dark)').matches};
  await new Promise(r => document.readyState === 'complete' ? r() : addEventListener('load', r));
  try { await Promise.race([document.fonts.ready, new Promise(r => setTimeout(r, 500))]); } catch (e) {}
  await new Promise(r => setTimeout(r, 300));
  try { __GEO__ out.issues.push(...geoIssues); out.warnings.push(...geoWarnings);
        out.hasAnimation = hasAnimation; out.hasKeyframe = hasCraftKeyframe; }
  catch (e) { out.issues.push('geometry check error: ' + e.message); }
  if (window.axe) {
    try {
      const r = await axe.run(document, {
        runOnly: {type: 'tag', values: ['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa','best-practice']},
        resultTypes: ['violations', 'incomplete'],
        rules: {region: {enabled: false}, 'landmark-one-main': {enabled: false}}});
      for (const v of r.violations) {
        const node = v.nodes[0] || {};
        const line = `axe[${v.impact}] ${v.id} x${v.nodes.length} ` +
          `${(node.target || []).join(' ')} ${(node.html || '').slice(0, 90)}`;
        if (v.impact === 'serious' || v.impact === 'critical')
          out.issues.push(line);
        else
          out.warnings.push(line + ' (advisory, below serious/critical)');
      }
      for (const v of r.incomplete)
        out.warnings.push(`axe incomplete ${v.id} x${v.nodes.length}: ` +
          'needs review, not counted' +
          (v.id === 'color-contrast'
            ? ' (gradient or image contrast lands here)' : ''));
    } catch (e) { out.issues.push('axe error: ' + e.message); }
  }
  const pre = document.createElement('pre');
  pre.id = 'design-probe-__NONCE__';
  pre.textContent = JSON.stringify(out);
  document.body.appendChild(pre);
})();
</script>
"""

def _find_chrome():
    env_chrome = os.environ.get("DESIGN_CHROME", "")
    if env_chrome and not (os.path.isfile(env_chrome) and os.access(env_chrome, os.X_OK)):
        fail(f"DESIGN_CHROME is set but not an executable file: {env_chrome}")
    homes = []
    for cand_home in (os.path.expanduser("~"), str(Path(ROOT).resolve().parent.parent.parent)):
        if cand_home and cand_home not in homes:
            homes.append(cand_home)
    try:
        import pwd
        pw_home = pwd.getpwuid(os.getuid()).pw_dir
        if pw_home not in homes:
            homes.append(pw_home)
    except Exception:
        pass
    candidates = [env_chrome]
    if os.name == "nt":
        local = os.environ.get("LOCALAPPDATA", os.path.expanduser("~/AppData/Local"))
        caches = [os.environ.get("PLAYWRIGHT_BROWSERS_PATH"), os.path.join(local, "ms-playwright")]
        for cache in filter(None, caches):
            for pattern in ("chromium_headless_shell-*/chrome*/chrome-headless-shell.exe",
                            "chromium_headless_shell-*/chrome*/headless_shell.exe",
                            "chromium-*/chrome*/chrome.exe"):
                candidates.extend(sorted(glob.glob(os.path.join(glob.escape(cache), pattern)),
                                         key=os.path.getmtime, reverse=True))
        for base in (local, os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)")):
            if base:
                candidates.extend(os.path.join(base, name) for name in
                                  ("Google/Chrome/Application/chrome.exe",
                                   "Microsoft/Edge/Application/msedge.exe"))
    for h in homes:
        candidates.append(os.path.join(
            h, "workspace/opt/chromium-headless/chrome-headless-shell"))
        candidates += sorted(glob.glob(os.path.join(
            h, ".cache/ms-playwright/*/chrome-headless-shell-linux64/chrome-headless-shell")))
    import shutil
    candidates += [shutil.which(n) or "" for n in
                   ("chromium", "chromium-browser", "google-chrome", "chrome")]
    chrome = next((c for c in candidates if c and os.path.exists(c)), None)
    if not chrome and os.name == "nt":
        fail("Chrome/Edge missing. Set DESIGN_CHROME to chrome.exe or msedge.exe, "
             "or run python -m playwright install chromium")
    if not chrome:
        fail("headless chrome missing, reinstall with: pip install --target ~/workspace/opt/pylibs playwright && "
             "PYTHONPATH=~/workspace/opt/pylibs python3 -m playwright install chromium-headless-shell, "
             "then copy chrome-headless-shell-linux64 to ~/workspace/opt/chromium-headless")
    return chrome

def _inline_local_css(html, base_dir):
    """Inline local relative stylesheets into the probe copy.

    file:// stylesheets are opaque-origin, so CSSOM cannot read
    their rules; inlining the same text as a <style> keeps rendering
    identical and makes hover/active/motion rules checkable. Local
    @import chains inline recursively (media conditions preserved),
    relative url() rebases to file:// so assets still resolve.
    Remote sheets/imports stay as-is (network blocked, caller
    warns). Only regular .css files up to 2MB inline. Returns
    (html, warnings)."""
    from urllib.parse import unquote as _unquote
    warnings = []

    def _local_path(ref, ref_dir):
        if not ref or re.match(r"(?i)(?:[a-z][a-z0-9+.-]*:|//|#)", ref):
            return None
        path = os.path.join(ref_dir,
                            _unquote(ref.split("?")[0].split("#")[0]))
        return path if path.lower().endswith(".css") else None

    def read_css(path, depth, seen):
        real = os.path.realpath(path)
        if real in seen or depth > 4:
            return ""
        try:
            raw, _st = _read_regular(real, 2 * 1024 * 1024 + 1)
        except OSError:
            return None
        if len(raw) > 2 * 1024 * 1024:
            warnings.append("warning: local stylesheet over 2MB not "
                            f"inlined for verify, unchecked: {disp(path)}")
            return None
        css = raw.decode("utf-8-sig", errors="replace")
        css_dir = os.path.dirname(real)
        seen = seen | {real}
        css = _expand_imports(css, css_dir, depth, seen)
        def _url_re(m):
            ref = m.group(2).strip()
            if not ref or re.match(r"(?i)(?:[a-z][a-z0-9+.-]*:|//|#)",
                                   ref):
                return m.group(0)
            target = os.path.join(
                css_dir, _unquote(ref.split("?")[0].split("#")[0]))
            return 'url("' + Path(target).as_uri() + '")'
        return re.sub(r"url\(\s*([\"']?)([^\"')]+)\1\s*\)", _url_re,
                      css, flags=re.I)

    def _expand_imports(css, css_dir, depth, seen):
        def _imp(m):
            ref = m.group(2).strip()
            tail = (m.group(3) or "").strip()
            path = _local_path(ref, css_dir)
            if path is None:
                if re.match(r"(?i)(?:https?:)?//", ref):
                    warnings.append(
                        "warning: remote @import stylesheet will not "
                        "load during verify (network blocked), its "
                        f"rules are not checked: {disp(ref)}")
                return m.group(0)
            sub = read_css(path, depth + 1, seen)
            if sub is None:
                return m.group(0)
            # Preserve supports()/layer/media conditions as wrappers
            # so the probe evaluates them instead of dropping the
            # import (or crediting it unconditionally).
            wrappers = []
            rest = tail
            sm = re.match(r"supports\s*\(", rest, re.I)
            if sm:
                depth_paren = 0
                for i in range(sm.end() - 1, len(rest)):
                    if rest[i] == "(":
                        depth_paren += 1
                    elif rest[i] == ")":
                        depth_paren -= 1
                        if depth_paren == 0:
                            wrappers.append(
                                "@supports " + rest[sm.end() - 1:i + 1])
                            rest = rest[i + 1:].strip()
                            break
            lm = re.match(r"layer(?:\s+([\w-]+))?\b", rest, re.I)
            if lm:
                wrappers.append("@layer" +
                                (f" {lm.group(1)}" if lm.group(1) else ""))
                rest = rest[lm.end():].strip()
            if rest:
                wrappers.append(f"@media {rest}")
            for wrapper in reversed(wrappers):
                sub = f"{wrapper} {{\n{sub}\n}}"
            return sub
        return re.sub(
            r"@import\s+(?:url\(\s*)?([\"'])([^\"']+)\1\s*\)?([^;]*);",
            _imp, css, flags=re.I)

    def _link_sub(m):
        tag = m.group(0)
        if re.search(r"rel\s*=\s*[\"'][^\"']*alternate", tag, re.I):
            return tag
        if re.search(r"\bdisabled\b", tag, re.I):
            # A disabled stylesheet must stay disabled in the probe;
            # inlining it would credit rules the page never applies.
            return tag
        if not re.search(r"rel\s*=\s*[\"'][^\"']*stylesheet", tag, re.I):
            return tag
        href_m = re.search(r"href\s*=\s*[\"']([^\"']+)[\"']", tag, re.I)
        if not href_m:
            return tag
        path = _local_path(href_m.group(1).strip(), base_dir)
        if path is None:
            return tag
        css = read_css(path, 0, set())
        if css is None:
            return tag
        media_m = re.search(r"media\s*=\s*[\"']([^\"']+)[\"']", tag, re.I)
        media = ""
        if media_m:
            import html as _html_mod
            media = f' media="{_html_mod.escape(media_m.group(1), quote=True)}"'
        css = css.replace("</style", "<\\/style")
        return f"<style{media}>\n{css}\n</style>"

    html = re.sub(r"<link\b[^>]*>", _link_sub, html, flags=re.I)

    def _style_sub(m):
        css = _expand_imports(m.group(2), base_dir, 0, set())
        return m.group(1) + css + m.group(3)
    html = re.sub(r"(<style\b[^>]*>)(.*?)(</style\s*>)", _style_sub,
                  html, flags=re.I | re.S)
    return html, warnings

def _parallel_checks():
    # Load the trusted sibling explicitly. Isolated Python excludes scripts/
    # from sys.path. Read once per invocation, including in a long-lived MCP.
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "browser_settings", os.path.join(ROOT, "scripts", "browser_settings.py"))
    settings = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(settings)
    return settings.allow_parallel()


class _ProbeIncomplete(Exception):
    pass


def _probe_result(run, match, width):
    """A crashed browser or missing probe is not a page compliance issue."""
    from html import unescape
    if run.returncode:
        return None, f"browser exited {run.returncode}"
    if not match:
        return None, "probe did not finish"
    try:
        parsed = json.loads(match.group(1))
        if parsed["width"] != width:
            return None, f"expected {width}px but rendered {parsed['width']}px"
        for key in ("issues", "warnings"):
            values = parsed[key]
            if not isinstance(values, list) or not all(isinstance(v, str) for v in values):
                return None, "invalid probe findings"
            parsed[key] = [unescape(v) for v in values]
        for issue in parsed["issues"]:
            if issue.startswith(("geometry check error:", "axe error:")):
                return None, disp(issue[:180])
    except (KeyError, TypeError, ValueError):
        return None, "invalid probe response"
    return parsed, None


def cmd_verify(path):
    delayed = []
    try:
        return _verify_page(path, delayed)
    finally:
        # On Windows late Chromium handles can outlive --dump-dom. Retry
        # only our own profiles as a group after the other widths have run.
        # Do not spend each width's render budget waiting for earlier ones.
        for delay in (0, .2, .4, .8, 1.6):
            if not delayed:
                break
            time.sleep(delay)
            for profile in delayed.copy():
                try:
                    profile.cleanup()
                    delayed.remove(profile)
                except OSError:
                    continue
        for profile in delayed:
            note(f"warning: could not clean browser profile {profile.name}")


def _verify_page(path, delayed):
    if not os.path.isfile(path):
        fail(f"verify: not a file: {path} — check the path, or write "
             "the page first")
    if not path.lower().endswith((".html", ".htm")):
        tip(f"warning: {path} is not .html/.htm, verify renders it "
            "as HTML anyway; if you passed the wrong file, stop here")
    if os.path.getsize(path) > 8 * 1024 * 1024:
        fail("verify: file over 8MB, too large for smoke check")
    axe_path = os.path.join(ROOT, "upstream", "axe-core", "axe.min.js")
    try:
        axe_raw, _st = _read_regular(axe_path, 4 * 1024 * 1024)
        axe_js = axe_raw.decode("utf-8", "replace")
        # Only link a local, regular, bounded bundle. Never turn a UNC
        # installation into a browser network request.
        axe_uri = Path(axe_path).resolve().as_uri()
        linked_axe = axe_uri.startswith("file:///") and len(axe_raw) == _st.st_size
    except OSError:
        fail("verify: vendored axe-core missing at upstream/axe-core/axe.min.js, "
             "restore it per UPSTREAM.md")
    real = os.path.realpath(path)
    try:
        # Bounded regular-file read: the getsize check above races a
        # swap to a FIFO/device/huge file, which must not hang or OOM.
        raw, _raw_st = _read_regular(real, 8 * 1024 * 1024 + 1)
    except OSError as e:
        fail(f"verify: cannot read file: {e}")
    if len(raw) > 8 * 1024 * 1024:
        fail("verify: file over 8MB, too large for smoke check")
    source_hash = hashlib.sha256(raw).hexdigest()
    if raw.startswith((codecs.BOM_UTF32_LE, codecs.BOM_UTF32_BE)):
        html = raw.decode("utf-32", errors="replace")
    elif raw.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        html = raw.decode("utf-16", errors="replace")
    elif (lambda m: m and re.search(rb"gb[k2312]", m.group(1), re.I))(
            re.search(rb'charset\s*=\s*["\']?([a-z0-9_-]+)', raw[:1024], re.I)):
        html = raw.decode("gbk", errors="replace")
    elif (lambda m: m and re.search(rb"iso-8859|latin|windows-125", m.group(1), re.I))(
            re.search(rb'charset\s*=\s*["\']?([a-z0-9_-]+)', raw[:1024], re.I)):
        html = raw.decode("iso-8859-1", errors="replace")
    else:
        html = raw.decode("utf-8-sig", errors="replace")
    html = re.sub(r'charset=["\'][^"\']*["\']', 'charset="utf-8"', html, count=1, flags=re.I)
    if not html.strip():
        fail("verify: file is empty, nothing to render")
    reason = _shared.incomplete_html(html)
    if reason:
        fail(f"verify incomplete: {reason}. Restore the missing source and rerun. "
             "No viewports checked.")
    chrome = _find_chrome()
    if "<frameset" in html.lower():
        fail("verify: frameset pages are not supported")
    if path.lower().endswith(".svg") or re.match(
            r"\s*(<\?xml[^>]*>\s*)?(<!--.*?-->\s*)?<svg[\s>]", html, re.I | re.S):
        fail("verify: expects an HTML page, not a standalone SVG file")
    if re.search(r'<link\b[^>]*href\s*=\s*["\']?(?:https?:)?//', html, re.I) or \
            re.search(r'@import\s+(?:url\()?[\"\']?(?:https?:)?//', html, re.I):
        tip("warning: external stylesheet will not load during verify "
             "(network blocked), its rules are not checked")
    _base = re.search(r'<base\b[^>]*href\s*=\s*["\']?(https?://[^"\' >]+)', html, re.I)
    if _base:
        tip(f"warning: remote <base href> {_base.group(1)}, relative assets "
             "will not load during verify (network blocked)")
    static_issues = []
    if re.search(r'<script\b[^>]*type\s*=\s*["\']?module["\']?[^>]*\bsrc\s*=', html, re.I) or \
            re.search(r'<script\b[^>]*\bsrc\s*=[^>]*type\s*=\s*["\']?module', html, re.I):
        static_issues.append("external module scripts do not run under file://, "
                             "verify over http for module SPAs")
    if re.search(r'<meta\b[^>]*http-equiv\s*=\s*["\']?refresh', html, re.I):
        static_issues.append("meta refresh redirects the page, remove it")
        html = re.sub(r'<meta\b[^>]*http-equiv\s*=\s*["\']?refresh[^>]*>', '', html, flags=re.I)
    # CSP meta would block the injected probe; strip it in the copy only.
    html = re.sub(r'<meta[^>]+http-equiv\s*=\s*["\']?content-security-policy[^>]*>',
                  '', html, flags=re.I)
    # Non-regular local subresources (FIFO/device stylesheet, script or
    # image) block chrome's loader until the render timeout.
    # Neutralize them in the probe copy only and warn.
    def _nonregular_local(ref):
        ref = ref.strip().strip("\"'")
        if not ref or re.match(r"(?i)(?:[a-z][a-z0-9+.-]*:|//|#)", ref):
            return False
        from urllib.parse import unquote as _unquote
        _p = os.path.join(os.path.dirname(real),
                          _unquote(ref.split("?")[0].split("#")[0]))
        return os.path.exists(_p) and not os.path.isfile(_p)
    _neutralized = []
    def _sub_ref(m):
        if _nonregular_local(m.group(2)):
            _neutralized.append(m.group(2))
            return m.group(1) + "data:," + m.group(3)
        return m.group(0)
    html = re.sub(r"((?:href|src)\s*=\s*[\"'])([^\"']+)([\"'])", _sub_ref, html, flags=re.I)
    html = re.sub(r"(@import\s+(?:url\(\s*)?[\"'])([^\"']+)([\"']\s*\)?)", _sub_ref, html, flags=re.I)
    html = re.sub(r"(url\(\s*[\"']?)([^\"')]+)([\"']?\s*\))", _sub_ref, html, flags=re.I)
    if _neutralized:
        tip("warning: local subresource(s) are not regular files and "
             "were not loaded during verify: "
             + ", ".join(disp(x) for x in _neutralized[:5]))
    # Local relative CSS inlines into the probe copy so its rules
    # are checked, not just warned about; remote CSS stays unchecked.
    html, _css_warnings = _inline_local_css(html, os.path.dirname(real))
    for _w in _css_warnings:
        tip(_w)
    has_dark = bool(re.search(
        r"prefers-color-scheme\s*:\s*dark|light-dark\(|color-scheme\s*:[^;}]*\bdark\b",
        html, re.I))
    # Global chrome deadline: per-run timeouts alone let several slow
    # runs stretch verify past two minutes. Budget is 75s total;
    # exhausting it is a timeout (exit 2), never a pass.
    _deadline = time.monotonic() + 75
    def _run_chrome(argv):
        _remaining = _deadline - time.monotonic()
        if _remaining <= 0:
            raise subprocess.TimeoutExpired(argv, 0)
        # Full Chrome/Edge must run headless in a fresh profile. Never
        # attach --dump-dom to the user's existing desktop session.
        profile = tempfile.TemporaryDirectory(prefix="design-browser-")
        try:
            argv[1:1] = ["--headless", "--no-first-run", "--no-default-browser-check",
                         "--disable-background-networking", "--disable-breakpad", "--disable-logging",
                         "--disable-gpu-shader-disk-cache", "--disk-cache-size=1",
                         "--user-data-dir=" + profile.name]
            argv[0] = os.path.abspath(argv[0])
            return subprocess.run(argv, capture_output=True, text=True,
                                  encoding="utf-8", errors="replace",
                                  cwd=os.path.dirname(argv[0]),
                                  timeout=min(25, _remaining))
        finally:
            # Chromium helpers may still have open files after --dump-dom
            # exits. Windows denies deletion until the last handle closes.
            for delay in (0, .05, .1):
                time.sleep(delay)
                try:
                    profile.cleanup()
                    break
                except OSError:
                    continue
            else:
                delayed.append(profile)
    def _render(width, use_axe, extra_flags=()):
        """Retry transient failures once with a fresh profile and inline axe."""
        nonce = secrets.token_hex(6)
        runner = VERIFY_RUNNER.replace("__GEO__", GEO_JS).replace("__NONCE__", nonce)
        # Full Chromium on Windows clamps the top-level window to ~500px
        # and reserves height for its toolbar even when headless. A srcdoc
        # frame inherits the probe's base URL and has an exact CSS viewport.
        framed = os.name == "nt" and "shell" not in os.path.basename(chrome).lower()
        if framed:
            runner = runner.replace("document.body.appendChild(pre);",
                                    "parent.document.body.appendChild(pre);")

        def viewport(source):
            if not framed:
                return source
            from html import escape
            return ('<!doctype html><meta charset="utf-8"><body style="margin:0">'
                    f'<iframe style="border:0;width:{width}px;height:900px" '
                    f'srcdoc="{escape(source)}"></iframe></body>')

        # Never accept a green check when the browser could not load axe.
        # On engines restricting file: scripts the second attempt uses the
        # original inline bundle, including for srcdoc and read-only paths.
        if use_axe:
            runner = runner.replace("if (window.axe) {",
                                    "if (typeof window.axe?.run !== 'function') return; if (window.axe) {")
        axe_tag = (f'<script charset="utf-8" src="{axe_uri}"></script>'
                   if linked_axe else f"<script>{axe_js}</script>") if use_axe else ""
        inject = axe_tag + runner
        matches = list(re.finditer(r"</body\s*>", html, re.I))
        page = (html[:matches[-1].start()] + inject + html[matches[-1].start():]
                if matches else html + inject)
        tmp = None
        retry_source = html
        try:
            try:
                fd, tmp = tempfile.mkstemp(prefix=".design-probe-", suffix=".html",
                                           dir=os.path.dirname(real))
            except OSError:
                # Read-only source dir: render from /tmp with a base so
                # relative assets still resolve.
                fd, tmp = tempfile.mkstemp(prefix="design-probe-", suffix=".html")
                if "<base" not in page.lower():
                    base = Path(os.path.dirname(real)).as_uri() + "/"
                    head_m = re.search(r"<head\b[^>]*>", page, re.I)
                    if head_m:
                        page = page[:head_m.end()] + f'<base href="{base}">' + page[head_m.end():]
                    else:
                        page = f'<head><base href="{base}"></head>' + page
                    retry_source = page.replace(inject, "", 1)
            with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
                f.write(viewport(page))
            import atexit, signal as _signal
            def _cleanup(tmp=tmp):
                try:
                    if tmp and os.path.exists(tmp):
                        os.unlink(tmp)
                except OSError:
                    pass
            atexit.register(_cleanup)
            for _sig in (_signal.SIGTERM, _signal.SIGINT):
                try:
                    _signal.signal(_sig, lambda *a: (_cleanup(), sys.exit(2)))
                except (ValueError, OSError):
                    pass
            for attempt in (0, 1):
                argv = [chrome, "--disable-gpu",
                     *([] if os.name == "nt" else ["--no-sandbox"]),
                     "--disable-extensions", "--hide-scrollbars",
                     "--proxy-server=127.0.0.1:9",
                     "--proxy-bypass-list=<-loopback>", *extra_flags,
                     f"--window-size={width},900", f"--virtual-time-budget={32000 if attempt else 16000}",
                     "--dump-dom", Path(tmp).as_uri()]
                run = _run_chrome(argv)
                mm = re.search(r'id="design-probe-' + nonce + r'">(\{.*?\})</pre>',
                               run.stdout, re.S)
                result, reason = _probe_result(run, mm, width)
                if result is not None:
                    if attempt:
                        result["warnings"].append("probe recovered on retry: " + first_error)
                    return result
                if not attempt:
                    first_error = reason
                    fallback = (f"<script>{axe_js}</script>" if use_axe else "") + runner
                    with open(tmp, "w", encoding="utf-8", newline="") as f:
                        f.write(viewport(retry_source + fallback))
            raise _ProbeIncomplete(f"{first_error}; retry: {reason}")
        finally:
            if tmp and os.path.exists(tmp):
                os.unlink(tmp)
    total = 0
    could_not_check = 0
    hung = False
    has_animation = False
    has_keyframe = False
    unique_issues = set()
    seen_warnings = set()
    # Independent profiles share no cookies or DOM state. Limit peak
    # memory for large inputs. Keep the existing reporting order, deadlines
    # and first-width attribution even when the second probe finishes first.
    parallel = len(html) <= 2 * 1024 * 1024 and _parallel_checks()
    dark = ("dark", ["--blink-settings=preferredColorScheme=0"])
    reduced = ("reduced-motion", ["--force-prefers-reduced-motion"])
    pending = {}

    def render_width(width):
        if width in pending:
            return pending.pop(width).result()
        pair = None
        if width == 390:
            pair = (768, 768, False, [])
        elif width == 1280 and (has_dark or has_animation or has_keyframe):
            # Prefetch only a pass already required by the earlier widths.
            label, flags = dark if has_dark else reduced
            pair = (label, 390, True, flags)
        if not parallel or pair is None:
            return _render(width, use_axe=(width != 768))
        from concurrent.futures import ThreadPoolExecutor
        key, other_width, axe, flags = pair
        with ThreadPoolExecutor(max_workers=1) as pool:
            pending[key] = pool.submit(_render, other_width, axe, flags)
            return _render(width, use_axe=(width != 768))

    _advisory_buffer = []
    def _emit_advisories(prefix, warnings):
        # Buffer advisories across widths; flushed aggregated before
        # the verdict (the decision point is fixing the page), so
        # distinct kinds are never starved by per-selector repeats.
        for w in warnings:
            if w not in seen_warnings:
                seen_warnings.add(w)
                _advisory_buffer.append((prefix, w))
    def _flush_advisories():
        # Cross-run dedup (long-session sim: identical advisory set
        # reprinted 6 verifies running, 76% of stderr was repeats).
        # An unchanged set for the same file collapses to one line
        # with count + report pointer; any change, a new file, or
        # --verbose prints in full, so recall at decision points
        # is unchanged. State is a hashed-path signature in cache.
        if _advisory_buffer and not VERBOSE:
            try:
                _sig = hashlib.sha256(
                    "\n".join(sorted(f"{a}|{b}" for a, b
                                     in _advisory_buffer))
                    .encode()).hexdigest()
                _key = hashlib.sha256(
                    os.path.realpath(real).encode()).hexdigest()
                _state_path = (_shared.user_cache_dir()
                               / "verify-advisory-state.json")
                _state = {}
                if _state_path.is_file():
                    _state = json.loads(_state_path.read_text(
                        encoding="utf-8", errors="ignore") or "{}")
                if _state.get(_key) == _sig:
                    for _a, _b in _advisory_buffer:
                        note(f"{_a} warning: {_b}")
                    tip(f"warning: same {len(set(_advisory_buffer))} "
                        "advisory warning(s) as last verify of this "
                        "file, unchanged; full list in report, "
                        "--verbose reprints.")
                    return
                _state[_key] = _sig
                _state_path.parent.mkdir(parents=True, exist_ok=True)
                _state_path.write_text(
                    json.dumps(dict(list(_state.items())[-50:])),
                    encoding="utf-8")
            except Exception:
                pass  # dedup state must never break verify
        kinds = {}
        order = []
        for prefix, w in _advisory_buffer:
            key = re.sub(r"\([^)]*\)", "(...)", w)
            key = re.sub(r"\d+(\.\d+)?", "N", key)
            if key not in kinds:
                kinds[key] = [prefix, w, 0]
                order.append(key)
            kinds[key][2] += 1
        shown = order if VERBOSE else order[:12]
        for key in shown:
            prefix, w, n = kinds[key]
            tip(f"{prefix} warning: {w}" +
                (f" (+{n - 1} similar)" if n > 1 else ""))
        suppressed = len(order) - len(shown)
        if suppressed:
            for key in order[len(shown):]:
                prefix, w, n = kinds[key]
                note(f"{prefix} warning: {w} (x{n} similar)")
            tip(f"warning: {suppressed} more advisory kind(s) not "
                "shown; fix the ones above and re-run, or use "
                "--verbose / report for the full list")
    for width in (390, 768, 1280):
        if hung:
            could_not_check += 1
            print(f"{width}px: skipped, earlier width timed out")
            continue
        try:
            parsed = render_width(width)
        except subprocess.TimeoutExpired:
            hung = True
            print(f"{width}px: incomplete, render timed out (25s per width, 75s total)")
            could_not_check += 1
            continue
        except _ProbeIncomplete as exc:
            print(f"{width}px: incomplete, {exc}")
            could_not_check += 1
            continue
        except OSError as e:
            fail(f"verify: cannot run headless chrome: {e}")
        issues = parsed["issues"]
        has_animation = has_animation or bool(parsed.get("hasAnimation"))
        has_keyframe = has_keyframe or bool(parsed.get("hasKeyframe"))
        _emit_advisories(f"{width}px", parsed.get("warnings", []))
        if width == 390:
            issues = static_issues + issues
        # Cross-width dedup: report each issue kind once, at the first
        # width it appears, so output stays small on broken pages.
        from collections import Counter as _Counter
        issues = [i + (f" (x{n})" if n > 1 else "")
                  for i, n in _Counter(issues).items()
                  if i not in unique_issues]
        total += len(issues)
        unique_issues.update(re.sub(r" \(x\d+\)$", "", i) for i in issues)
        _shell_only = bool(static_issues) and width != 390 and not issues
        print(f"{width}px: " + ("shell only (module SPA not rendered, see 390px)"
              if _shell_only else "ok" if not issues else f"{len(issues)} issues"))
        if VERBOSE:
            shown_issues = issues
        else:
            grouped_buckets = {}
            for item in issues:
                if ": " in item and not item.startswith("axe["):
                    pref, rest = item.split(": ", 1)
                    grouped_buckets.setdefault(pref, []).append((item, rest))
            # Preserve first-occurrence order deterministically.
            emitted_pref = set()
            shown_issues = []
            for item in issues:
                if ": " in item and not item.startswith("axe["):
                    pref = item.split(": ", 1)[0]
                    if pref in emitted_pref:
                        continue
                    bucket = grouped_buckets[pref]
                    if len(bucket) > 3:
                        emitted_pref.add(pref)
                        examples = ", ".join(r for _, r in bucket[:3])
                        extra = len(bucket) - 3
                        shown_issues.append(f"{pref} (x{len(bucket)}): {examples} (+{extra} more)")
                    else:
                        for raw_item, _ in bucket:
                            shown_issues.append(raw_item)
                        emitted_pref.add(pref)
                else:
                    shown_issues.append(item)
        for issue in shown_issues[:30]:
            print(f"  {disp(issue)}")
        if len(shown_issues) > 30:
            print(f"  issue list truncated: showing 30 of {len(shown_issues)}, "
                  "fix these and re-run to see the rest")
    # Conditional second passes at phone width: dark scheme and
    # reduced motion, reporting only issues not already seen.
    extra_passes = []
    if has_dark:
        extra_passes.append(dark)
    if has_animation or has_keyframe:
        extra_passes.append(reduced)
    for label, flags in extra_passes:
        if hung:
            could_not_check += 1
            print(f"390px {label}: skipped, earlier width timed out")
            continue
        try:
            parsed = (pending.pop(label).result() if label in pending else
                      _render(390, use_axe=True, extra_flags=flags))
        except (OSError, subprocess.TimeoutExpired, _ProbeIncomplete) as exc:
            reason = "render timed out" if isinstance(exc, subprocess.TimeoutExpired) else disp(str(exc)[:240])
            print(f"390px {label}: incomplete, {reason}")
            could_not_check += 1
            continue
        if label == "dark" and not parsed.get("darkMatches"):
            print("390px dark: could not check, dark emulation unavailable")
            could_not_check += 1
            continue
        found = [i for i in parsed["issues"] if i not in unique_issues]
        if label == "reduced-motion" and parsed.get("hasAnimation"):
            found.append("long or infinite animation still runs "
                         "under prefers-reduced-motion")
        _emit_advisories(f"390px {label}", parsed.get("warnings", []))
        total += len(found)
        unique_issues.update(found)
        if not found:
            print(f"390px {label}: ok")
        for issue in found[:30]:
            print(f"390px {label}: {disp(issue)}")
    try:
        _now, _now_st = _read_regular(real, 8 * 1024 * 1024 + 1)
        _changed = hashlib.sha256(_now).hexdigest() != source_hash
    except OSError:
        _changed = True
    if _changed:
        print("warning: file changed during verify, results are for the "
              "earlier version, re-run verify")
        total += 1
    _flush_advisories()
    print(f"verify passed (compliance report: no hard failures, "
          f"{len(seen_warnings)} advisory warning(s); not a beauty verdict)"
          if total == 0 and could_not_check == 0
          else ("verify incomplete, " if could_not_check else "verify ") + f"found {total} hard issues "
               f"({len(unique_issues)} unique kinds across widths, "
               f"{len(seen_warnings)} advisory warning(s); compliance report)"
               + (f", {could_not_check} checks could not run" if could_not_check else ""))
    if could_not_check:
        sys.exit(2)
    sys.exit(0 if total == 0 else 1)

def cmd_master(path, keyword=None, offset=0):
    if keyword is not None and not keyword.strip():
        fail("master section keyword must not be empty")
    if keyword:
        check_text(keyword, "keyword", 100)
        if keyword.lstrip().startswith("-"):
            fail("master section keyword must not start with a dash")
    if not os.path.isfile(path):
        fail(f"master: not a file: {path}")
    if os.path.getsize(path) > 2 * 1024 * 1024:
        fail("master: file over 2MB, not a MASTER.md")
    try:
        raw, _raw_st = _read_regular(path, 2 * 1024 * 1024 + 1)
    except OSError as e:
        fail(f"master: cannot read file: {e}")
    if len(raw) > 2 * 1024 * 1024:
        fail("master: file over 2MB, not a MASTER.md")
    if b"\x00" in raw[:4096]:
        fail("master: file looks binary, not a MASTER.md")
    text = raw.decode("utf-8-sig", errors="replace").replace("\r\n", "\n").replace("\r", "\n")
    # Strip terminal escape/control sequences a hand-edited or hostile
    # MASTER.md could smuggle to the reader's terminal: string
    # sequences (DCS/SOS/PM/APC/OSC, ST- or BEL-terminated, unterminated
    # to EOF), CSI, charset/nF sequences (ESC ( B), single-char ESC
    # sequences, C1 forms, and remaining C0/C1/DEL controls (BEL, BS,
    # VT, FF, ...) plus bidi overrides. Tab and newline are kept.
    text = re.sub(r"\x1b[PX^_].*?(?:\x1b\\|\x9c|$)", "", text, flags=re.S)
    text = re.sub(r"\x1b\].*?(?:\x07|\x1b\\|\x9c|$)", "", text, flags=re.S)
    text = re.sub(r"\x90.*?(?:\x9c|$)", "", text, flags=re.S)
    text = re.sub(r"\x9d.*?(?:\x07|\x9c|$)", "", text, flags=re.S)
    text = re.sub(r"(?:\x1b\[|\x9b)[0-?]*[ -/]*[@-~]", "", text)
    text = re.sub(r"\x1b[ -/]+[0-~]", "", text)
    text = re.sub(r"\x1b[0-~]", "", text)
    # U+2028/U+2029 become a space, not a newline: a real newline
    # would let them forge a following heading/section line.
    text = re.sub(r"[\u2028\u2029]", " ", text)
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f"
                  r"\u061c\u200e\u200f"
                  r"\u202a-\u202e\u2066-\u2069\ufeff]", "", text)
    if not text.strip():
        fail("master: file is empty")
    if "Project:" not in text[:2000] and "Design System" not in text[:2000]:
        tip("warning: file has no MASTER markers (Project:/Design System), "
             "it may not be a MASTER.md")
    sections = [sec for sec in re.split(r"(?m)(?=^#{2,3} )", text) if sec.strip()]
    if keyword:
        keyword = " ".join(keyword.split())
        if not any(keyword.lower() in sec.splitlines()[0].lower()
                   for sec in sections):
            keyword = {"colour": "color", "colors": "color", "avoid": "anti-pattern",
                       "effects": "key effects"}.get(keyword.lower(), keyword)
    if not keyword:
        heads = []
        for idx, sec in enumerate(sections):
            total_len = len(sec)
            if total_len < 200:
                level = len(sec.splitlines()[0]) - len(sec.splitlines()[0].lstrip("#"))
                for nxt in sections[idx + 1:]:
                    nlevel = len(nxt.splitlines()[0]) - len(nxt.splitlines()[0].lstrip("#"))
                    if nlevel <= level:
                        break
                    total_len += len(nxt)
            heads.append(f"{sec.splitlines()[0]} ({total_len} chars)")
        print("\n".join(heads[:60]))
        if len(heads) > 60:
            print(f"[section list truncated: {len(heads)} sections total]")
        return
    if len(keyword) < 3 and not (len(keyword) >= 2 and CJK.search(keyword)):
        fail("master section keyword needs at least 3 characters")
    hits = []
    for idx, sec in enumerate(sections):
        if keyword.lower() in sec.splitlines()[0].lower():
            body_sec = sec.strip()
            if len(body_sec) < 200:
                level = len(sec.splitlines()[0]) - len(sec.splitlines()[0].lstrip("#"))
                for nxt in sections[idx + 1:]:
                    nlevel = len(nxt.splitlines()[0]) - len(nxt.splitlines()[0].lstrip("#"))
                    if nlevel <= level:
                        break
                    body_sec += "\n\n" + nxt.strip()
            hits.append(body_sec)
    if not hits:
        heads = [sec.splitlines()[0] for sec in sections]
        print(f"no section matched '{keyword}'. Sections:\n" +
              "\n".join(heads[:60]))
        sys.exit(1)
    if len(hits) > 3:
        print(f"'{keyword}' matches {len(hits)} sections, narrow the keyword:\n" +
              "\n".join(h.splitlines()[0] for h in hits[:20]))
        sys.exit(1)
    deduped = []
    for h in hits:
        if h in deduped:
            continue
        if not any(h != o and h.strip() in o for o in hits):
            deduped.append(h)
    hits = deduped
    body = "\n\n".join(hits)
    if offset >= len(body):
        fail(f"offset {offset} beyond section length {len(body)}")
    if offset:
        print(f"[{hits[0].splitlines()[0]} continued at offset {offset}]")
    print(body[offset:offset + 5000])
    if offset + 5000 < len(body):
        print(f"[truncated at {offset + 5000} of {len(body)} chars, continue "
              f"with: {PYTHON_CMD} "
              f"{shell_arg(os.path.join(ROOT, 'scripts', 'design.py'))} "
              f"master {shell_arg(path)} "
              f"{shell_arg(keyword)} {offset + 5000}]")

EXPECTED_HASHES = {
    "references/registries.json":
        "ef85adf9d4e6371f75949cda7500b6c7b50a918afcaf495f8730ae16926b21c6",
    "references/quick-reference.md":
        "7f6a7ff42d2b10bf03a01aba0258c20735286f0e812a39b5a54fc3e785213e11",
}
EXPECTED_DATA_HASH = "2322dca8e23c217934979e9e54cdfb3049bc57d79cd49f19e01aaf6efb52775c"


STANDARD_SKILL_FIELDS = {"name", "description", "license", "compatibility",
                         "metadata", "allowed-tools"}

def _yaml_subset_load(text, label):
    """Strict YAML subset for frontmatter/skill.yaml when PyYAML is
    unavailable (the skill only requires python3, PyYAML is not
    stdlib): top-level mapping, plain/single/double-quoted scalars,
    block scalars, flow lists/maps, one level of block list or
    nested mapping, comments (including trailing comments after
    quoted/flow values), anchors/aliases, merge keys and core
    !!tags. Anything outside the subset is a problem, never a
    silent guess. Plain scalars get PyYAML's YAML 1.1 typing
    (true/yes, 0x10, 010 octal, 1:30 sexagesimal, .inf/.nan,
    dates/datetimes are not strings) so type checks match the
    PyYAML path; a value that matches a typed pattern but cannot
    be constructed (2026-13-45, a 5000-digit integer, bad base64)
    is a problem here exactly as the PyYAML path reports it,
    never a traceback and never a plain string, unless an
    explicit tag overrides resolution (!!str makes it a string)."""
    problems = []
    data = {}
    merges = []
    anchors = {}
    lines = text.splitlines()

    def problem(lineno, msg):
        problems.append(f"{label} line {lineno}: {msg}")

    # -- typed plain scalars, mirroring PyYAML's resolver patterns --
    _BOOL = {"true": True, "True": True, "TRUE": True,
             "false": False, "False": False, "FALSE": False,
             "yes": True, "Yes": True, "YES": True,
             "no": False, "No": False, "NO": False,
             "on": True, "On": True, "ON": True,
             "off": False, "Off": False, "OFF": False}
    _NULL = {"~", "null", "Null", "NULL", ""}
    _INT_RE = re.compile(
        r"[-+]?0b[0-1_]+|[-+]?0[0-7_]+|[-+]?(?:0|[1-9][0-9_]*)"
        r"|[-+]?0x[0-9a-fA-F_]+|[-+]?[1-9][0-9_]*(?::[0-5]?[0-9])+")
    _FLOAT_RE = re.compile(
        r"[-+]?(?:[0-9][0-9_]*)\.[0-9_]*(?:[eE][-+][0-9]+)?"
        r"|\.[0-9][0-9_]*(?:[eE][-+][0-9]+)?"
        r"|[-+]?[0-9][0-9_]*(?::[0-5]?[0-9])+\.[0-9_]*"
        r"|[-+]?\.(?:inf|Inf|INF)|\.(?:nan|NaN|NAN)")
    _DATE_RE = re.compile(r"([0-9]{4})-([0-9]{2})-([0-9]{2})")
    _DT_RE = re.compile(
        r"([0-9]{4})-([0-9]{1,2})-([0-9]{1,2})(?:[Tt]|[ \t]+)"
        r"([0-9]{1,2}):([0-9]{2}):([0-9]{2})(?:\.([0-9]*))?"
        r"(?:[ \t]*(Z|([-+])([0-9]{1,2})(?::([0-9]{2}))?))?")

    def parse_timestamp(raw):
        """date/datetime for a resolver-shaped timestamp, None when
        the shape does not match; ValueError when it matches but
        the value is impossible (month 13, hour 25, tz +99:00)."""
        m = _DATE_RE.fullmatch(raw)
        if m:
            return datetime.date(*(int(g) for g in m.groups()))
        m = _DT_RE.fullmatch(raw)
        if not m:
            return None
        year, month, day, hour, minute, second = (
            int(m.group(k)) for k in range(1, 7))
        fraction = (m.group(7) or "")[:6].ljust(6, "0")
        tzinfo = None
        if m.group(9):
            delta = datetime.timedelta(
                hours=int(m.group(10)), minutes=int(m.group(11) or 0))
            tzinfo = datetime.timezone(
                -delta if m.group(9) == "-" else delta)
        elif m.group(8):
            tzinfo = datetime.timezone.utc
        return datetime.datetime(year, month, day, hour, minute,
                                 second, int(fraction), tzinfo=tzinfo)

    def parse_int(raw):
        s = raw.strip().replace("_", "")
        sign = -1 if s.startswith("-") else 1
        if s[:1] in ("+", "-"):
            s = s[1:]
        if s == "0":
            return 0
        if s.startswith("0b"):
            return sign * int(s[2:], 2)
        if s.startswith("0x"):
            return sign * int(s[2:], 16)
        if ":" in s:
            value = 0
            for part in s.split(":"):
                value = value * 60 + int(part)
            return sign * value
        if len(s) > 1 and s.startswith("0"):
            return sign * int(s, 8)
        return sign * int(s)

    def parse_float(raw):
        s = raw.strip().replace("_", "")
        low = s.lower()
        if low in (".inf", "+.inf"):
            return float("inf")
        if low == "-.inf":
            return float("-inf")
        if low == ".nan":
            return float("nan")
        if ":" in s:
            sign = -1 if s.startswith("-") else 1
            value = 0.0
            for part in s.lstrip("+-").split(":"):
                value = value * 60 + float(part)
            return sign * value
        return float(s)

    def plain_value(raw, lineno):
        if raw in _NULL:
            return None
        if raw in _BOOL:
            return _BOOL[raw]
        if raw in ("=", "<<"):
            problem(lineno, f"plain value {raw!r} carries a YAML "
                            "tag this subset cannot construct, "
                            "quote it if a string was meant")
            return raw
        if _DATE_RE.fullmatch(raw) or _DT_RE.fullmatch(raw):
            try:
                return parse_timestamp(raw)
            except (ValueError, OverflowError) as e:
                problem(lineno, f"invalid timestamp {raw!r}: {e}, "
                                "quote it if a string was meant")
                return raw
        if _INT_RE.fullmatch(raw):
            try:
                return parse_int(raw)
            except (ValueError, OverflowError):
                problem(lineno, "integer value too large to "
                                "construct, quote it if a string "
                                "was meant")
                return raw
        if _FLOAT_RE.fullmatch(raw):
            try:
                return parse_float(raw)
            except (ValueError, OverflowError):
                problem(lineno, f"invalid float value {raw!r}")
                return raw
        return raw

    # -- anchors and core tags --
    def split_prefixes(s, lineno, report=True):
        """Strip one anchor and/or one tag prefix, either order.
        Returns (anchor, tag, rest)."""
        anchor = tag = None
        for _ in range(2):
            if s.startswith("&"):
                m = re.match(r"&([A-Za-z0-9_-]+)(?:[ \t]+|$)", s)
                if not m:
                    if report:
                        problem(lineno, "invalid anchor, expected "
                                        "&name followed by a value")
                    break
                if anchor is not None and report:
                    problem(lineno, "duplicate anchor on one value")
                anchor = m.group(1)
                s = s[m.end():].strip()
            elif s.startswith("!"):
                m = re.match(r"(!<[^>\s]+>|!![A-Za-z0-9_-]+"
                             r"|![A-Za-z0-9_-]*)(?:[ \t]+|$)", s)
                if not m:
                    break
                if tag is not None and report:
                    problem(lineno, "duplicate tag on one value")
                tag = m.group(1)
                s = s[m.end():].strip()
            else:
                break
        return anchor, tag, s

    def apply_tag(tag, value, raw_text, lineno):
        if tag is None or tag == "!":
            return value
        if tag.startswith("!!"):
            core = tag[2:]
        elif tag.startswith("!<tag:yaml.org,2002:") \
                and tag.endswith(">"):
            core = tag[len("!<tag:yaml.org,2002:"):-1]
        else:
            problem(lineno, f"unknown YAML tag {tag!r}")
            return value
        if core in ("seq", "map", "set", "omap", "pairs"):
            if core == "seq" and isinstance(value, list):
                return value
            if core == "map" and isinstance(value, dict):
                return value
            if core == "set" and isinstance(value, dict):
                try:
                    return set(value)
                except TypeError:
                    pass
            if core in ("omap", "pairs") and isinstance(value, list) \
                    and all(isinstance(v, dict) and len(v) == 1
                            for v in value):
                return [next(iter(v.items())) for v in value]
            problem(lineno, f"!!{core} tag on a value that is not "
                            "a matching collection")
            return value
        if core not in ("str", "int", "float", "bool", "null",
                        "timestamp", "binary"):
            problem(lineno, f"unknown YAML tag {tag!r}")
            return value
        if raw_text is None:
            problem(lineno, f"!!{core} tag on a collection, "
                            "expected a scalar")
            return value
        raw = raw_text.strip()
        try:
            if core == "str":
                return raw_text
            if core == "null":
                return None
            if core == "bool":
                if raw not in _BOOL:
                    raise ValueError(raw)
                return _BOOL[raw]
            if core == "int":
                if not _INT_RE.fullmatch(raw):
                    raise ValueError(raw)
                return parse_int(raw)
            if core == "float":
                return parse_float(raw)
            if core == "timestamp":
                stamp = parse_timestamp(raw)
                if stamp is None:
                    raise ValueError(raw)
                return stamp
            if core == "binary":
                import base64
                return base64.b64decode(
                    re.sub(r"\s+", "", raw_text), validate=True)
        except Exception:
            problem(lineno, f"invalid !!{core} value "
                            f"{trunc_mid(raw, 60)!r}")
            return b"" if core == "binary" else raw_text
        return value

    # -- quoted scalars --
    _ESCAPES = {"0": "\0", "a": "\a", "b": "\b", "t": "\t",
                "\t": "\t", "n": "\n", "v": "\v", "f": "\f",
                "r": "\r", "e": "\x1b", '"': '"', "/": "/",
                "\\": "\\", "N": "\x85", "_": "\xa0",
                "L": "\u2028", "P": "\u2029"}

    def parse_quoted(s, lineno):
        """(value, end_index) for a quoted scalar at s[0]."""
        quote = s[0]
        out = []
        i = 1
        while i < len(s):
            c = s[i]
            if quote == "'":
                if c == "'":
                    if s[i + 1:i + 2] == "'":
                        out.append("'")
                        i += 2
                        continue
                    return "".join(out), i + 1
                out.append(c)
                i += 1
                continue
            if c == '"':
                return "".join(out), i + 1
            if c == "\\":
                esc = s[i + 1:i + 2]
                if esc in _ESCAPES:
                    out.append(_ESCAPES[esc])
                    i += 2
                    continue
                widths = {"x": 2, "u": 4, "U": 8}
                if esc in widths:
                    digits = s[i + 2:i + 2 + widths[esc]]
                    try:
                        out.append(chr(int(digits, 16)))
                    except (ValueError, OverflowError):
                        problem(lineno, "invalid hex escape in "
                                        "double-quoted string")
                    i += 2 + widths[esc]
                    continue
                problem(lineno, "invalid escape in double-quoted "
                                "string")
                i += 2
                continue
            out.append(c)
            i += 1
        problem(lineno, f"unclosed {quote} quote")
        return "".join(out), len(s)

    def check_trailing(rest, lineno):
        rest = rest.strip()
        if rest and not rest.startswith("#"):
            problem(lineno, "trailing characters after value: "
                            f"{trunc_mid(rest, 60)!r}")

    # -- flow scanning: commas/colons at the top level, the
    # matching close bracket, respecting quoted nodes (a quote
    # only opens at a node start, so a plain scalar containing a
    # quote or a quoted comma cannot split an entry) --
    def scan_flow(s, content=False):
        # content=True scans a collection's inner text, whose
        # first entry may itself be a flow collection.
        starts = not content and s[:1] in ("[", "{")
        top = 1 if starts else 0
        depth = 0
        quote = None
        expect_node = True
        commas, colons, close = [], [], None
        i = 0
        while i < len(s):
            c = s[i]
            if quote:
                if quote == '"' and c == "\\":
                    i += 2
                    continue
                if c == quote:
                    if quote == "'" and s[i + 1:i + 2] == "'":
                        i += 2
                        continue
                    quote = None
                    expect_node = False
                i += 1
                continue
            if c in "\"'" and expect_node:
                quote = c
                i += 1
                continue
            if c == "#" and i > 0 and s[i - 1] in " \t":
                break  # comment runs to end of line
            if c in "[{":
                depth += 1
                expect_node = True
            elif c in "]}":
                depth -= 1
                if starts and depth == 0:
                    close = i
                    break
                if depth < 0:
                    break
                expect_node = False
            elif depth == top and c == ",":
                commas.append(i)
                expect_node = True
            elif depth == top and c == ":" and (
                    i + 1 == len(s) or s[i + 1] in " \t,]}"):
                colons.append(i)
                expect_node = True
            elif c not in " \t":
                if expect_node and c in "&!":
                    m = re.match(r"[&!][^\s\[\]{},]*", s[i:])
                    i += m.end()
                    continue
                expect_node = False
            i += 1
        return close, commas, colons

    def split_top(s):
        _, commas, _ = scan_flow(s, content=True)
        parts, start = [], 0
        for at in commas:
            parts.append(s[start:at])
            start = at + 1
        parts.append(s[start:])
        return parts

    def merge_into(out, merged, lineno):
        """YAML merge key: merged keys never override explicit
        ones, whichever order they appear in."""
        if isinstance(merged, dict):
            sources = [merged]
        elif isinstance(merged, list) and all(
                isinstance(v, dict) for v in merged):
            sources = merged
        else:
            problem(lineno, "merge key << value is not a mapping "
                            "or list of mappings")
            return out
        base = {}
        for source in sources:
            for k, v in source.items():
                base.setdefault(k, v)
        base.update(out)
        return base

    def scalar(raw, lineno, flow=False, _depth=0):
        s = raw.strip()
        if not s or s.startswith("#"):
            return None
        anchor, tag, s = split_prefixes(s, lineno)
        if not s or s.startswith("#"):
            value = apply_tag(tag, None, "", lineno)
            if anchor:
                anchors[anchor] = value
            return value
        raw_text = None
        if s.startswith("*"):
            m = re.match(r"\*([A-Za-z0-9_-]+)", s)
            if not m:
                problem(lineno, "invalid alias, expected *name")
                return s
            check_trailing(s[m.end():], lineno)
            if anchor or tag:
                problem(lineno, "anchor/tag on an alias is not "
                                "valid YAML")
            if m.group(1) not in anchors:
                problem(lineno, f"undefined alias {m.group(1)!r}")
                return s
            return anchors[m.group(1)]
        if s[0] in "\"'":
            value, end = parse_quoted(s, lineno)
            check_trailing(s[end:], lineno)
            raw_text = value
        elif s[0] in "[{":
            if _depth > 50:
                problem(lineno, "flow nesting too deep")
                return s
            close, _, _ = scan_flow(s)
            if close is None:
                problem(lineno, "unclosed flow "
                                + ("list" if s[0] == "[" else "mapping"))
                return s
            check_trailing(s[close + 1:], lineno)
            inner = s[1:close]
            parts = split_top(inner) if inner.strip() else []
            if s[0] == "[":
                value = []
                for n, part in enumerate(parts):
                    if not part.strip():
                        if n != len(parts) - 1 or len(parts) == 1:
                            problem(lineno, "empty entry in flow list")
                        continue
                    # A braced entry is a flow mapping, not a
                    # single-pair mapping (merge list sources).
                    _, _, rem = split_prefixes(
                        part.strip(), lineno, report=False)
                    _, _, colons = scan_flow(part)
                    if colons and not rem.startswith("{"):
                        at = colons[0]
                        key_raw = part[:at].strip()
                        val_raw = part[at + 1:].strip()
                        if key_raw == "<<":
                            value.append(merge_into(
                                {}, scalar(val_raw, lineno, flow=True, _depth=_depth + 1), lineno))
                        else:
                            value.append(
                                {scalar(key_raw, lineno, flow=True, _depth=_depth + 1):
                                 scalar(val_raw, lineno, flow=True, _depth=_depth + 1)
                                 if val_raw else None})
                    else:
                        value.append(scalar(part, lineno, flow=True, _depth=_depth + 1))
            else:
                value = {}
                pending_merges = []
                for n, part in enumerate(parts):
                    if not part.strip():
                        if n != len(parts) - 1 or len(parts) == 1:
                            problem(lineno, "empty entry in flow "
                                            "mapping")
                        continue
                    _, _, colons = scan_flow(part)
                    if colons:
                        at = colons[0]
                        key_raw, val_raw = part[:at], part[at + 1:]
                    else:
                        key_raw, val_raw = part, ""
                    if key_raw.strip() == "<<":
                        pending_merges.append(
                            scalar(val_raw, lineno, flow=True, _depth=_depth + 1))
                        continue
                    key = scalar(key_raw, lineno, flow=True, _depth=_depth + 1)
                    try:
                        duplicate = key in value
                    except TypeError:
                        problem(lineno, "unhashable flow mapping key")
                        continue
                    if duplicate:
                        problem(lineno, f"duplicate field: {key}")
                    value[key] = scalar(val_raw, lineno, flow=True, _depth=_depth + 1) \
                        if val_raw.strip() else None
                for merged in pending_merges:
                    value = merge_into(value, merged, lineno)
        else:
            # Plain scalar: a space-# starts a comment; ': ' inside
            # is invalid YAML (mapping value in plain scalar).
            plain = re.split(r"[ \t]+#", s, maxsplit=1)[0].strip()
            if plain[:1] in ("@", "`", "%", "]", "}", ",") \
                    or plain in ("-", "?") \
                    or plain.startswith(("- ", "? ", ": ", ">", "|")):
                problem(lineno, "invalid plain value "
                                f"{trunc_mid(plain, 60)!r}, quote "
                                "the value or reword")
            elif ": " in plain or plain.endswith(":"):
                problem(lineno, "unquoted ': ' in plain value, "
                                "quote the value or reword")
            raw_text = plain
            # An explicit tag overrides plain resolution (!!str
            # 2026-13-45 is a string, not a failed timestamp);
            # apply_tag validates the tagged form. "!" is
            # non-specific and still resolves as plain.
            value = plain if tag not in (None, "!") \
                else plain_value(plain, lineno)
        value = apply_tag(tag, value, raw_text, lineno)
        if anchor:
            anchors[anchor] = value
        return value

    def parse_key(line, lineno):
        """(key, rest, is_merge) for a mapping line, key None on
        failure. Quoted keys stay strings, plain keys get YAML
        typing, << is the merge key."""
        if line[:1] in "\"'":
            key, end = parse_quoted(line, lineno)
            rest = line[end:]
            if not rest.startswith(":") or (
                    len(rest) > 1 and rest[1] not in " \t"):
                problem(lineno, "expected ':' after quoted key")
                return None, "", False
            return key, rest[1:], False
        for at, c in enumerate(line):
            if c == ":" and (at + 1 == len(line)
                             or line[at + 1] in " \t"):
                key_raw = line[:at].strip()
                rest = line[at + 1:]
                if not key_raw or key_raw[:1] in "-?,[]{}#&*!|>'\"%@`":
                    problem(lineno, "unparseable line: "
                                    f"{trunc_mid(line, 60)!r}")
                    return None, "", False
                if key_raw == "<<":
                    return "<<", rest, True
                return plain_value(key_raw, lineno), rest, False
        problem(lineno, f"unparseable line: {trunc_mid(line, 60)!r}")
        return None, "", False

    _BLOCK_RE = re.compile(r"[>|](?:[+-]?[0-9]?|[0-9][+-]?)?")

    def block_header(s):
        """Block scalar header text without its trailing comment,
        or None."""
        head = re.split(r"[ \t]+#", s.strip(), maxsplit=1)[0].strip()
        return head if _BLOCK_RE.fullmatch(head) else None

    def block_value(header, block_lines, tag, lineno):
        content = (" " if header.startswith(">") else "\n").join(
            b for b in block_lines if b)
        return apply_tag(tag, content, content, lineno)

    def nested_value(nested, lineno, parent_key):
        """One level of block list or nested mapping. nested is a
        list of (lineno, line) with content, comments removed."""
        indent = len(nested[0][1]) - len(nested[0][1].lstrip())
        if all(re.match(r"^\s*-(?:\s+|$)", ln) for _, ln in nested
               if len(ln) - len(ln.lstrip()) == indent) and any(
                len(ln) - len(ln.lstrip()) == indent
                for _, ln in nested):
            out = []
            j = 0
            while j < len(nested):
                ln_no, ln = nested[j]
                j += 1
                if len(ln) - len(ln.lstrip()) != indent \
                        or not re.match(r"^\s*-(?:\s+|$)", ln):
                    problem(ln_no, "unsupported nested block under "
                                   f"{parent_key!r}")
                    continue
                if "\t" in ln[:indent]:
                    problem(ln_no, "tab used as YAML indentation, "
                                   "use spaces")
                item = re.sub(r"^\s*-\s*", "", ln)
                anchor, tag, rem = split_prefixes(item.strip(), ln_no, report=False) \
                    if item.strip() else (None, None, "")
                header = block_header(rem) if rem else None
                if header:
                    split_prefixes(item.strip(), ln_no)
                    block = []
                    while j < len(nested) and (
                            len(nested[j][1])
                            - len(nested[j][1].lstrip()) > indent):
                        block.append(nested[j][1].strip())
                        j += 1
                    value = block_value(header, block, tag, ln_no)
                    if anchor:
                        anchors[anchor] = value
                    out.append(value)
                else:
                    out.append(scalar(item, ln_no)
                               if item.strip() else None)
            return out
        if all(len(ln) - len(ln.lstrip()) == indent
               or j > 0 for j, (_, ln) in enumerate(nested)):
            out = {}
            pending_merges = []
            j = 0
            while j < len(nested):
                ln_no, ln = nested[j]
                j += 1
                if len(ln) - len(ln.lstrip()) != indent:
                    problem(ln_no, "unsupported nested block under "
                                   f"{parent_key!r} (deeper nesting "
                                   "needs PyYAML)")
                    continue
                if "\t" in ln[:indent]:
                    problem(ln_no, "tab used as YAML indentation, "
                                   "use spaces")
                key, rest, is_merge = parse_key(ln.strip(), ln_no)
                if key is None:
                    continue
                if rest and not rest.startswith(" "):
                    problem(ln_no, "missing space after ':'")
                    continue
                s = rest.strip()
                anchor, tag, rem = split_prefixes(s, ln_no, report=False) if s \
                    else (None, None, "")
                header = block_header(rem) if rem else None
                if header:
                    split_prefixes(s, ln_no)
                    block = []
                    while j < len(nested) and (
                            len(nested[j][1])
                            - len(nested[j][1].lstrip()) > indent):
                        block.append(nested[j][1].strip())
                        j += 1
                    value = block_value(header, block, tag, ln_no)
                    if anchor:
                        anchors[anchor] = value
                elif s:
                    value = scalar(s, ln_no)
                else:
                    value = None
                if is_merge:
                    pending_merges.append(value)
                    continue
                try:
                    duplicate = key in out
                except TypeError:
                    problem(ln_no, "unhashable mapping key")
                    continue
                if duplicate:
                    problem(ln_no, "duplicate field: "
                                   f"{parent_key}.{key}")
                out[key] = value
            for merged in pending_merges:
                out = merge_into(out, merged, lineno)
            return out
        problem(lineno, "unsupported nested block under "
                        f"{parent_key!r}")
        return None

    i = 0
    doc_started = False
    doc_ended = False
    while i < len(lines):
        line = lines[i]
        lineno = i + 1
        i += 1
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        stripped = line.strip()
        if doc_ended:
            problem(lineno, "content after document end (...), "
                            "multiple documents are not supported")
            break
        if stripped == "..." or stripped.startswith("... #"):
            doc_ended = True
            continue
        if stripped == "---" or stripped.startswith("--- #"):
            if doc_started or data or merges:
                problem(lineno, "multiple YAML documents are not "
                                "supported")
            doc_started = True
            continue
        if "\t" in line[:len(line) - len(line.lstrip())] \
                or re.match(r"^[^ \t]+:\t", line):
            problem(lineno, "tab used as YAML separator/"
                            "indentation, use spaces")
            continue
        if line[:1] in (" ", "\t"):
            problem(lineno, "unexpected indented line: "
                            f"{trunc_mid(stripped, 60)!r}")
            continue
        doc_started = True
        key, rest, is_merge = parse_key(line, lineno)
        if key is None:
            continue
        if rest and not rest.startswith(" "):
            problem(lineno, "missing space after ':'")
            continue
        if not is_merge:
            try:
                if key in data:
                    problem(lineno, f"duplicate field: {key}")
            except TypeError:
                problem(lineno, "unhashable mapping key")
                continue
        s = rest.strip()
        anchor, tag, rem = split_prefixes(s, lineno, report=False) if s \
            else (None, None, "")
        header = block_header(rem) if rem else None
        if s and rem and not header:
            value = scalar(s, lineno)
        elif header:
            split_prefixes(s, lineno)
            block = []
            while i < len(lines) and (not lines[i].strip()
                                      or lines[i][:1] in (" ", "\t")):
                block.append(lines[i].strip())
                i += 1
            value = block_value(header, block, tag, lineno)
            if anchor:
                anchors[anchor] = value
        else:
            if s:
                split_prefixes(s, lineno)
            # Empty value (anchor/tag/comment only): nested block
            # list, nested mapping, or null.
            nested = []
            while i < len(lines) and (not lines[i].strip()
                                      or lines[i].lstrip()
                                      .startswith("#")
                                      or lines[i][:1] in (" ", "\t")):
                if lines[i].strip() \
                        and not lines[i].lstrip().startswith("#"):
                    nested.append((i + 1, lines[i]))
                i += 1
            if not nested:
                value = apply_tag(tag, None, "", lineno)
            else:
                value = nested_value(nested, lineno, key)
                if tag is not None:
                    value = apply_tag(tag, value, None, lineno)
            if anchor:
                anchors[anchor] = value
        if is_merge:
            merges.append((lineno, value))
        else:
            data[key] = value
    for merge_lineno, merged in merges:
        data = merge_into(data, merged, merge_lineno)
    return data, problems

def _yaml_load(text, label):
    """Parse YAML with PyYAML when available (duplicate keys are
    problems, not last-value-wins); otherwise the strict subset
    above. Returns (data, problems); data is None on parse error."""
    try:
        import yaml
    except ImportError:
        return _yaml_subset_load(text, label)
    problems = []

    class _Loader(yaml.SafeLoader):
        pass

    checked = set()

    def _scan_mapping(loader, node, deep):
        # Duplicate explicit keys only: a merge key (<<) is not
        # constructed (SafeLoader has no constructor for its tag;
        # construct_mapping flattens it) and merged keys may be
        # overridden explicitly or by an earlier merge source.
        # Inline merge sources are spliced in by flattening and
        # never reach _mapping, so scan them here for their own
        # duplicates; checked ids keep an aliased source from
        # being rescanned after flattening expanded its merges.
        if id(node) in checked:
            return
        checked.add(id(node))
        seen = set()
        for key_node, value_node in node.value:
            if key_node.tag == "tag:yaml.org,2002:merge":
                sources = value_node.value \
                    if isinstance(value_node, yaml.SequenceNode) \
                    else [value_node]
                for source in sources:
                    if isinstance(source, yaml.MappingNode):
                        _scan_mapping(loader, source, deep)
                continue
            k = loader.construct_object(key_node, deep=deep)
            try:
                if k in seen:
                    problems.append(f"{label} duplicate field: {k}")
                seen.add(k)
            except TypeError:
                problems.append(f"{label} unhashable mapping key")

    def _mapping(loader, node, deep=False):
        _scan_mapping(loader, node, deep)
        return yaml.SafeLoader.construct_mapping(loader, node, deep=deep)

    _Loader.add_constructor(
        yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _mapping)
    try:
        return yaml.load(text, Loader=_Loader), problems
    except yaml.YAMLError as e:
        detail = getattr(e, "problem", None) or str(e).splitlines()[0]
        mark = getattr(e, "problem_mark", None)
        where = f" line {mark.line + 1}" if mark is not None else ""
        return None, problems + [f"{label} YAML parse error{where}: "
                                 f"{trunc_mid(detail, 120)}"]
    except Exception as e:
        # Construction-time failures are not YAMLError: an invalid
        # timestamp (license: 2026-13-45, hour 25, tz +99:00)
        # raises ValueError from datetime, a 5000-digit integer
        # raises ValueError from the int digit limit, !!bool with
        # an unknown word raises KeyError, deep nesting raises
        # RecursionError. All are malformed input for validate to
        # report as a problem, never a traceback.
        detail = str(e).splitlines()[0] if str(e) else ""
        return None, problems + [
            f"{label} YAML parse error: {type(e).__name__}: "
            f"{trunc_mid(detail, 120)}"]

def _frontmatter_problems(text, dirname):
    """Agent Skills (agentskills.io) frontmatter compliance for SKILL.md,
    checked on the parsed YAML, not line regexes: comments, quoted
    strings, block lists and trailing comments are YAML, and a
    non-string description or unclosed quote must not slip through."""
    m = re.match(r"^---\r?\n(.*?)(?:\r?\n---[ \t]*(?:\r?\n|$))",
                 text, re.S)
    if not text.startswith(("---\n", "---\r\n")):
        return ["SKILL.md missing YAML frontmatter (agentskills.io standard)"]
    if not m:
        return ["SKILL.md frontmatter not closed with ---"]
    fields, problems = _yaml_load(m.group(1), "SKILL.md frontmatter")
    if fields is None:
        return problems
    if not isinstance(fields, dict):
        return problems + ["SKILL.md frontmatter is not a mapping"]
    extra = sorted(str(k) for k in fields
                   if k not in STANDARD_SKILL_FIELDS)
    if extra:
        problems.append("SKILL.md frontmatter non-standard fields "
                        f"{extra}, allowed: {sorted(STANDARD_SKILL_FIELDS)}")
    for key in ("name", "description", "license", "compatibility"):
        if key in fields and not isinstance(fields[key], str):
            problems.append(f"SKILL.md frontmatter {key} must be a "
                            f"string, got {type(fields[key]).__name__}")
        elif key in fields and not fields[key].strip():
            problems.append(f"SKILL.md frontmatter {key} is empty")
    name = fields.get("name")
    if not isinstance(name, str) or not name.strip():
        if "name" not in fields:
            problems.append("SKILL.md frontmatter missing name")
    else:
        if len(name) > 64 or not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", name):
            problems.append(f"SKILL.md name {trunc_mid(name, 60)!r} violates standard: "
                            "max 64 chars, lowercase letters/digits/single hyphens")
        if name != dirname:
            problems.append(f"SKILL.md name {trunc_mid(name, 60)!r} != directory {dirname!r}")
    desc = fields.get("description")
    if not isinstance(desc, str) or not desc.strip():
        if "description" not in fields:
            problems.append("SKILL.md frontmatter missing description")
    elif len(desc) > 1024:
        problems.append(f"SKILL.md description {len(desc)} chars > 1024")
    compat = fields.get("compatibility")
    if isinstance(compat, str) and len(compat) > 500:
        problems.append(f"SKILL.md compatibility {len(compat)} chars > 500")
    if "metadata" in fields:
        meta = fields["metadata"]
        if not isinstance(meta, dict):
            problems.append("SKILL.md frontmatter metadata must be a "
                            "mapping of string keys to string values")
        else:
            for k, v in meta.items():
                if not isinstance(k, str) or not isinstance(v, str):
                    problems.append(
                        "SKILL.md frontmatter metadata "
                        f"{trunc_mid(str(k), 40)!r} must map a string key "
                        "to a string value")
    if "allowed-tools" in fields:
        tools = fields["allowed-tools"]
        if isinstance(tools, str):
            if not tools.strip():
                problems.append("SKILL.md frontmatter allowed-tools "
                                "is empty")
        elif isinstance(tools, list):
            if not tools or not all(isinstance(t, str) and t.strip()
                                    for t in tools):
                problems.append("SKILL.md frontmatter allowed-tools "
                                "list must contain non-empty strings")
        else:
            problems.append("SKILL.md frontmatter allowed-tools must "
                            "be a string or a list of strings")
    return problems

def cmd_validate():
    problems = []
    for rel, expected in EXPECTED_HASHES.items():
        full = os.path.join(ROOT, rel)
        if os.path.isfile(full):
            try:
                actual = hashlib.sha256(_read_file(full, "rb")).hexdigest()
            except OSError as e:
                problems.append(f"{rel} unreadable: {e}")
                continue
            if actual != expected:
                problems.append(f"{rel} content hash drifted from recorded "
                                "value, recheck licences/sections and update "
                                "EXPECTED_HASHES in scripts/design.py")
    _dh = hashlib.sha256()
    _dd = os.path.join(ROOT, "upstream", "ui-ux-pro-max", "data")
    if os.path.isdir(_dd):
        for _dp, _dirs, _fs in os.walk(_dd):
            _dirs.sort()  # match update_corpus.data_hash order
            for _fn in sorted(_fs):
                if _fn.endswith(".csv"):
                    try:
                        _dh.update(_read_file(os.path.join(_dp, _fn), "rb"))
                    except OSError as e:
                        problems.append(f"upstream data unreadable: {_fn}: {e}")
        if _dh.hexdigest() != EXPECTED_DATA_HASH:
            problems.append("upstream data content hash drifted, re-vendor "
                            "cleanly and update EXPECTED_DATA_HASH")
    if set(DOMAINS) != {"style", "color", "chart", "landing", "product", "ux",
                        "typography", "icons", "gsap", "react", "web", "google-fonts"}:
        problems.append("wrapper DOMAINS table drifted from expected set")
    for rel in ("SKILL.md", "skill.yaml", "UPSTREAM.md",
                os.path.join("scripts", "_shared.py"),
                os.path.join("scripts", "browser_settings.py"),
                os.path.join("scripts", "plugin_update.py"),
                os.path.join("scripts", "recommend.py"),
                os.path.join("scripts", "retrieval.py"),
                os.path.join("scripts", "color_science.py"),
                os.path.join("scripts", "aesthetics.py"),
                os.path.join("scripts", "semantic.py"),
                os.path.join("scripts", "feedback.py"),
                os.path.join("scripts", "review.py"),
                os.path.join("scripts", "review_probe.js"),
                os.path.join("scripts", "review_report.html"),
                os.path.join("scripts", "review-requirements.txt"),
                os.path.join("references", "review-guide.md"),
                os.path.join("scripts", "mcp_server.py"),
                os.path.join("scripts", "registries_fetch.py"),
                os.path.join("references", "mcp-config.example.json"),
                os.path.join("upstream", "ui-ux-pro-max", "LICENSE")):
        if not os.path.isfile(os.path.join(ROOT, rel)):
            problems.append(f"missing file: {rel}")
    try:
        data = json.loads(_read_file(
            os.path.join(ROOT, "references", "registries.json"),
            encoding="utf-8"))
        if not data.get("stack_gate"):
            problems.append("registries.json missing stack_gate")
        checked = data.get("checked", "")
        try:
            age = (datetime.date.today() -
                   datetime.date.fromisoformat(checked)).days
            if age > 180:
                problems.append(f"registries licence check is {age} days old, recheck")
            if age < 0:
                problems.append("registries checked date is in the future")
        except ValueError:
            problems.append(f"registries checked date invalid: {checked!r}")
        if len(data.get("registries", [])) != 6:
            problems.append("registries.json should record exactly six libraries")
        expected_hosts = {"@shadcn": "ui.shadcn.com", "@magicui": "magicui.design",
                          "@aceternity": "ui.aceternity.com",
                          "@react-bits": "reactbits.dev",
                          "@motion-primitives": "motion-primitives.com",
                          "@cult-ui": "cult-ui.com"}
        for r in data.get("registries", []):
            for k in ("name", "namespace", "use", "licence", "install", "site"):
                if k not in r or not str(r[k]).strip():
                    problems.append(f"registries.json entry missing {k}: {r.get('name')}")
            ns = r.get("namespace", "")
            if not ns.startswith("@"):
                problems.append(f"namespace lacks @: {r.get('name')}")
            elif ns != "@shadcn" and ns not in r.get("install", ""):
                problems.append(f"install does not contain namespace: {r.get('name')}")
            if not re.fullmatch(r"npx shadcn@latest add (@[a-z0-9-]+/)?<name>",
                                r.get("install", "")):
                problems.append(f"install command format unexpected: {r.get('name')}")
            host = expected_hosts.get(ns)
            if host:
                from urllib.parse import urlparse
                if urlparse(r.get("site", "")).netloc != host:
                    problems.append(f"site host does not exactly match namespace: {r.get('name')}")
            if ns != "@shadcn" and f"add {ns}/<name>" not in r.get("install", ""):
                problems.append(f"install namespace not exact: {r.get('name')}")
            expected_licence = {"@shadcn": "MIT", "@magicui": "MIT",
                                "@aceternity": "paid", "@react-bits": "Commons Clause",
                                "@motion-primitives": "MIT", "@cult-ui": "MIT"}
            if ns in expected_licence and expected_licence[ns] not in r.get("licence", ""):
                problems.append(f"licence note drifted: {r.get('name')}")
            if not isinstance(r.get("aliases", []), list) or \
                    not all(isinstance(a, str) for a in r.get("aliases", [])):
                problems.append(f"aliases is not a list of strings: {r.get('name')}")
        namespaces = [r.get("namespace") for r in data.get("registries", [])
                      if isinstance(r, dict)]
        if len(namespaces) != len(set(namespaces)):
            problems.append("duplicate registry namespace")
    except Exception as e:
        problems.append(f"registries.json unreadable: {e}")
    try:
        zh, zh_duplicates = _zh_parse(_read_file(
            os.path.join(ROOT, "references", "zh-keywords.json"),
            encoding="utf-8"))
        for dup in sorted(set(zh_duplicates)):
            problems.append(
                f"zh-keywords.json duplicate key: {trunc_mid(dup, 60)!r}")
        if not isinstance(zh, dict):
            problems.append("zh-keywords.json top level is not an object")
            zh = {}
        kw = zh.get("keywords")
        if not isinstance(kw, dict) or len(kw) < 200:
            problems.append("zh-keywords.json keywords missing or under 200 entries")
        else:
            # Report every bad entry, not just the first: a poisoned
            # or bloated dictionary must be fixable in one pass.
            for k, v in kw.items():
                problem = _zh_entry_problem(k, v)
                if problem:
                    problems.append(
                        f"zh-keywords.json entry {trunc_mid(k, 60)!r}: "
                        f"{problem} (value {trunc_mid(v, 60)!r})")
    except Exception as e:
        problems.append(f"zh-keywords.json unreadable: {e}")
    qr = os.path.join(ROOT, "references", "quick-reference.md")
    if not os.path.isfile(qr):
        problems.append("references/quick-reference.md missing")
    else:
        text = _read_file(qr, encoding="utf-8", errors="replace") if os.access(qr, os.R_OK) else ""
        if len(text) < 20000 or text.count("\n### ") < 10 or not all(
                h in text for h in ("Accessibility", "Touch & Interaction",
                                    "Layout & Responsive", "Forms & Feedback",
                                    "Navigation Patterns", "Charts & Data")):
            problems.append("quick-reference.md looks truncated or wrong")
        for heading in ("### 1. Accessibility", "### 2. Touch & Interaction",
                        "### 3. Performance", "### 4. Style Selection",
                        "### 5. Layout & Responsive", "### 6. Typography & Color",
                        "### 7. Animation", "### 8. Forms & Feedback",
                        "### 9. Navigation Patterns", "### 10. Charts & Data"):
            if heading not in text:
                problems.append(f"quick-reference.md missing section: {heading}")
    guide = os.path.join(ROOT, "references", "persist-guide.md")
    if not os.path.isfile(guide):
        problems.append("references/persist-guide.md missing")
    else:
        gtext = _read_file(guide, encoding="utf-8", errors="replace")
        for heading in ("## Multi-page persist", "## Interrupted persist",
                        "## Generation markers", "## Symlinks",
                        "## Output escaping and truncation",
                        "## Reading MASTER.md",
                        "## Token export switching"):
            if heading not in gtext:
                problems.append(f"persist-guide.md missing section: {heading}")
    craft = os.path.join(ROOT, "references", "craft-guide.md")
    if not os.path.isfile(craft):
        problems.append("references/craft-guide.md missing")
    else:
        ctext = _read_file(craft, encoding="utf-8", errors="replace")
        for heading in ("### Micro-interactions",
                        "### State completeness",
                        "### Perceived performance",
                        "### Motion elevation radius tokens",
                        "### Keyboard reachability",
                        "### Craft verification limits"):
            if heading not in ctext:
                problems.append(f"craft-guide.md missing section: {heading}")
    skill_md = os.path.join(ROOT, "SKILL.md")
    if os.path.isfile(skill_md):
        body = _read_file(skill_md, encoding="utf-8", errors="replace") if os.access(skill_md, os.R_OK) else ""
        if len(body) < 500 or "design.py" not in body:
            problems.append("SKILL.md suspiciously small or missing wrapper reference")
        if len(body.encode("utf-8")) > 12000:
            problems.append(f"SKILL.md is {len(body.encode('utf-8'))} bytes, "
                            "over the 12000-byte cap; move detail to references/")
        problems.extend(_frontmatter_problems(
            body, os.path.basename(os.path.normpath(ROOT))))
    upstream_md = os.path.join(ROOT, "UPSTREAM.md")
    if os.path.isfile(upstream_md) and os.path.getsize(upstream_md) < 500:
        problems.append("UPSTREAM.md suspiciously small")
    licence = os.path.join(ROOT, "upstream", "ui-ux-pro-max", "LICENSE")
    if os.path.isfile(licence) and "MIT" not in _read_file(
            licence, limit=2000, encoding="utf-8", errors="replace"):
        problems.append("upstream LICENSE does not look like MIT")
    yaml_path = os.path.join(ROOT, "skill.yaml")
    if os.path.isfile(yaml_path):
        y = _read_file(yaml_path, encoding="utf-8", errors="replace")
        ydata, yproblems = _yaml_load(y, "skill.yaml")
        problems.extend(yproblems)
        if ydata is not None and not isinstance(ydata, dict):
            problems.append("skill.yaml is not a mapping")
            ydata = {}
        if isinstance(ydata, dict):
            for key in ("name", "description", "title", "category"):
                if key in ydata and (not isinstance(ydata[key], str)
                                     or not ydata[key].strip()):
                    problems.append(f"skill.yaml {key} must be a "
                                    "non-empty string")
            if "name" not in ydata or "description" not in ydata:
                problems.append("skill.yaml missing name or description")
            if isinstance(ydata.get("name"), str) and \
                    ydata["name"] != os.path.basename(os.path.normpath(ROOT)):
                problems.append("skill.yaml name != directory name")
            if "include_in_prompt" in ydata and not isinstance(
                    ydata["include_in_prompt"], bool):
                problems.append("skill.yaml include_in_prompt must "
                                "be a boolean")
    data_dir = os.path.join(ROOT, "upstream", "ui-ux-pro-max", "data")
    expected_csv = {"app-interface.csv", "charts.csv", "colors.csv",
                    "google-fonts.csv", "icons.csv", "landing.csv",
                    "motion.csv", "products.csv", "react-performance.csv",
                    "styles.csv", "typography.csv", "ui-reasoning.csv",
                    "ux-guidelines.csv"}
    if os.path.isdir(data_dir):
        actual_csv = {f for f in os.listdir(data_dir) if f.endswith(".csv")}
        if actual_csv != expected_csv:
            problems.append(f"upstream data files drifted: extra={sorted(actual_csv - expected_csv)} "
                            f"missing={sorted(expected_csv - actual_csv)}, update wrapper DOMAINS")
    stacks_dir = os.path.join(ROOT, "upstream", "ui-ux-pro-max", "data", "stacks")
    if os.path.isdir(stacks_dir):
        on_disk = sorted(f[:-4] for f in os.listdir(stacks_dir) if f.endswith(".csv"))
        if on_disk != sorted(STACKS):
            problems.append(f"wrapper STACKS drifted from upstream data: "
                            f"disk={on_disk} wrapper={sorted(STACKS)}")
    smoke = run_capture("search.py", ["button", "--domain", "ux",
                                      "--max-results", "1"]) \
        if os.path.isfile(os.path.join(UPSTREAM, "search.py")) else None
    if smoke is not None and smoke.returncode != 0:
        problems.append("upstream search smoke test failed, CLI may have changed: " +
                        (smoke.stderr or smoke.stdout)[-300:])
    for script in ("search.py", "validate_data.py"):
        if not os.path.isfile(os.path.join(UPSTREAM, script)):
            problems.append(f"upstream script missing: {script}")
    r = run_capture("validate_data.py", []) \
        if os.path.isfile(os.path.join(UPSTREAM, "validate_data.py")) else None
    if r is not None:
        out = (r.stdout + r.stderr).strip()
        if len(out) > 3000:
            lines = out.splitlines()
            out = "\n".join(lines[:20]) + \
                f"\n[validate output truncated: {len(lines)} lines, {len(out)} chars total]"
        print(out)
        if r.returncode != 0:
            problems.append("upstream data validation failed, see above")
    for p in problems:
        print(f"local check: {p}")
    if problems:
        sys.exit(1)
    print("local references ok")


def cmd_screenshot(args):
    if len(args) not in (1, 2):
        fail("usage: design.py screenshot <file.html> [out-dir]")
    src = Path(args[0]).resolve()
    if not src.is_file():
        fail(f"screenshot: not a file: {args[0]} — write the page "
             "first, then screenshot it")
    out_dir = Path(args[1]).resolve() if len(args) == 2 else src.parent
    out_dir.mkdir(parents=True, exist_ok=True)
    chrome = _find_chrome()
    for width, height in ((390, 844), (1280, 900)):
        out = out_dir / f"{src.stem}-{width}.png"
        profile = tempfile.TemporaryDirectory(prefix="design-shot-")
        try:
            argv = [os.path.abspath(chrome), "--headless", "--no-first-run",
                    "--no-default-browser-check", "--disable-gpu",
                    "--disable-background-networking", "--disable-breakpad",
                    "--disable-logging", "--disable-gpu-shader-disk-cache",
                    "--disk-cache-size=1", "--disable-extensions",
                    "--proxy-server=127.0.0.1:9",
                    "--proxy-bypass-list=<-loopback>",
                    "--user-data-dir=" + profile.name,
                    *([] if os.name == "nt" else ["--no-sandbox"]),
                    "--hide-scrollbars", f"--window-size={width},{height}",
                    f"--screenshot={out}", src.as_uri()]
            try:
                r = subprocess.run(argv, capture_output=True, text=True,
                                   encoding="utf-8", errors="replace",
                                   timeout=30)
            except subprocess.TimeoutExpired:
                fail(f"screenshot timed out at {width}px")
            if not out.is_file() or out.stat().st_size == 0:
                fail(f"screenshot failed at {width}px: "
                     f"{(r.stderr or '').strip()[-300:]}")
            print(out)
        finally:
            for delay in (0, 0.05, 0.1):
                time.sleep(delay)
                try:
                    profile.cleanup()
                    break
                except OSError:
                    continue

def cmd_review(args):
    opts, paths = parse_args(args, {"previous": ["--previous"], "baseline": ["--baseline"]}, {})
    if len(paths) != 1:
        fail("usage: review <plan.json|file.html> [--previous report.json] [--baseline report.json]")
    source = Path(paths[0]).resolve()
    if not source.is_file() or source.suffix.lower() not in (".json", ".html", ".htm"):
        fail("review expects an existing plan.json or local HTML page")
    runtime = _shared.user_cache_dir() / "review-v1"
    legacy = Path.home() / ".cache/lean-design-system/review-v1"
    if os.name == "nt" and not runtime.exists() and legacy.exists():
        runtime = legacy
    python = runtime / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    python = os.environ.get("DESIGN_REVIEW_PYTHON") or (str(python) if python.is_file() else sys.executable)
    worker = os.path.join(ROOT, "scripts", "review.py")
    try:
        result = subprocess.run([python, "-I", "-X", "utf8", worker, str(source),
                                 os.path.abspath(_find_chrome()), opts.get("previous", ""),
                                 opts.get("baseline", "")], timeout=180, encoding="utf8",
                                env=dict(os.environ, DESIGN_SERIAL="0" if _parallel_checks() else "1"),
                                errors="replace", capture_output=True, preexec_fn=(
                                    None if os.name == "nt" else _pdeath_preexec))
    except subprocess.TimeoutExpired:
        fail("review exceeded 180 seconds. Split the plan. No passing result.")
    _err_lines = [ln.strip() for ln in
                  _esc_splitlines(result.stderr).splitlines() if ln.strip()]
    if result.returncode not in (0, 1) or not result.stdout.startswith("Review "):
        _detail = ": " + _err_lines[-1].removeprefix("Review incomplete: ")[:300] if _err_lines else ""
        fail("browser review incomplete" + _detail +
             " Check the plan, runtime and references/review-guide.md.")
    for _ln in dict.fromkeys(_err_lines[-5:]):
        tip(_ln[:500])
    print(result.stdout.rstrip())
    sys.exit(result.returncode)


def _main():
        global VERBOSE
        args = sys.argv[1:]
        if "--verbose" in args:
            VERBOSE = True
            args = [a for a in args if a != "--verbose"]
        if args:
            _REPORT_CMD.append(args[0])
        if not args:
            # No command is a usage error, not success: exit 0 here
            # would silently tell a caller that a command ran.
            print(__doc__)
            sys.exit(2)
        elif args[0] in ("--help", "-h", "help"):
            if len(args) > 1:
                fail("usage: design.py --help")
            print(__doc__)
        elif len(args) == 2 and args[1] in ("--help", "-h") and args[0] in (
                "search", "system", "registries", "reference", "verify",
                "review", "master", "validate", "report", "screenshot", "feedback"):
            _doc = __doc__
            _start = _doc.find(f"  design.py {args[0]}")
            if _start < 0:
                print(_doc)
            else:
                _next = _doc.find("\n  design.py ", _start + 1)
                print(_doc[_start:_next if _next > 0 else len(_doc)].rstrip())
        elif args[0] == "search":
            cmd_search(args[1:])
        elif args[0] == "system":
            if not _cmd_system_designmd(args[1:]):
                cmd_system(args[1:])
        elif args[0] == "screenshot":
            cmd_screenshot(args[1:])
        elif args[0] == "registries":
            _flags = [a for a in args[1:] if a in ("--offline", "--refresh")]
            _pos = [a for a in args[1:] if a not in ("--offline", "--refresh")]
            if len(_pos) > 1 or len(_flags) != len(set(_flags)):
                fail("usage: design.py registries [keyword] [--offline] [--refresh]")
            cmd_registries(_pos[0] if _pos else None,
                           offline="--offline" in _flags,
                           refresh="--refresh" in _flags)
        elif args[0] == "reference":
            if len(args) not in (2, 3) or (len(args) == 3 and not re.fullmatch(r"[0-9]{1,9}", args[2])):
                fail("usage: design.py reference <keyword> [offset]")
            cmd_reference(args[1], int(args[2]) if len(args) == 3 else 0)
        elif args[0] == "review":
            cmd_review(args[1:])
        elif args[0] == "verify":
            if len(args) != 2:
                fail("usage: design.py verify <file.html>")
            cmd_verify(args[1])
        elif args[0] == "master":
            if len(args) not in (2, 3, 4) or (len(args) == 4 and not re.fullmatch(r"[0-9]{1,9}", args[3])):
                fail("usage: design.py master <MASTER.md> [section-keyword] [offset]")
            cmd_master(args[1], args[2] if len(args) >= 3 else None,
                       int(args[3]) if len(args) == 4 else 0)
        elif args[0] == "validate":
            if len(args) != 1:
                fail("usage: design.py validate")
            cmd_validate()
        elif args[0] == "report":
            cmd_report(args[1:])
        elif args[0] == "feedback":
            cmd_feedback(args[1:])
        else:
            import difflib as _dl
            _cmds = ["search", "system", "registries", "reference",
                     "verify", "review", "master", "validate", "report",
                     "screenshot", "feedback"]
            _near = _dl.get_close_matches(args[0], _cmds, n=1)
            print(f"unknown command: {args[0]}" +
                  (f" — did you mean {_near[0]}?" if _near else "") +
                  "\ncommands: " + " ".join(_cmds) +
                  "\nfull help: design.py --help", file=sys.stderr)
            sys.exit(2)

if __name__ == "__main__":
    _exit_code = 0
    try:
        if os.name == "nt" and len(sys.argv) > 1 and sys.argv[1] in {
                "search", "system", "verify", "review", "screenshot", "validate"}:
            _windows_process_tree()
        _main()
    except (OSError, subprocess.TimeoutExpired) as exc:
        print(f"error: {disp(str(exc))}", file=sys.stderr)
        _exit_code = 2
    except SystemExit as _e:
        _exit_code = _e.code if isinstance(_e.code, int) else 2
    except KeyboardInterrupt:
        # Clean exit 2, no traceback. A persist interrupted this way
        # keeps its journal (upstream is killed by subprocess.run's
        # KeyboardInterrupt handling and the parent-death signal), so
        # the next persist refuses until a covering --force.
        if len(sys.argv) > 1 and sys.argv[1] == "system" \
                and "--persist" in sys.argv:
            print("interrupted (SIGINT); if a persist was running, its "
                  "journal remains and the next persist will refuse "
                  "until re-run with --force covering every existing "
                  "page and token file", file=sys.stderr)
        else:
            print("interrupted (SIGINT)", file=sys.stderr)
        _exit_code = 2
    # Flush explicitly: buffered output to /dev/full only fails here,
    # and swallowing that would report success for output that was
    # never delivered. A stdout write failure is exit 2 whatever the
    # command itself decided; a stderr failure keeps the intended
    # code (warnings do not change the exit code, and fail() already
    # exits 2 even when its message cannot be delivered).
    sys.stdout.flush()
    sys.stderr.flush()
    if sys.stdout.error is not None:
        try:
            os.write(2, f"error: stdout write failed "
                        f"({sys.stdout.error}), output was not "
                        "delivered\n".encode("utf-8", "replace"))
        except Exception:
            pass
        _exit_code = 2
    # os._exit, not sys.exit: streams are flushed above, and a leaked
    # PYTHONINSPECT=1 would otherwise drop into an interactive REPL
    # after a successful run (hang on open stdin, traceback on EOF).
    _flush_report_log()  # os._exit skips atexit
    os._exit(_exit_code)
