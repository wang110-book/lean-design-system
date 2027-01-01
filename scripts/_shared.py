"""Shared constants and helpers for design.py, mcp_server.py, review.py.

Loaded by explicit file path (spec_from_file_location) because the
entry points run under ``python -I``, which excludes scripts/ from
sys.path. Keep this module stdlib-only and side-effect free.
"""
import os
import re
import tempfile
import time
from pathlib import Path

VERSION = "1.3.1"

DOMAINS = ["style", "color", "chart", "landing", "product", "ux",
           "typography", "icons", "gsap", "react", "web", "google-fonts"]
STACKS = ["react", "nextjs", "vue", "svelte", "astro", "swiftui",
          "react-native", "flutter", "nuxtjs", "nuxt-ui", "html-tailwind",
          "shadcn", "jetpack-compose", "threejs", "angular", "laravel",
          "javafx", "wpf", "winui", "avalonia", "uno", "uwp",
          "pyside6-qss"]

# U+061C/U+200E/U+200F bidi marks, U+2028/U+2029 line boundaries:
# escaping these stops echoed text forging an output line.
FORGE_ORDS = frozenset((0x061c, 0x200e, 0x200f, 0x2028, 0x2029))

STRIP_CONTROLS_RE = re.compile(
    r"[\x00-\x08\x0b-\x1f\x7f-\x9f\u061c\u200e\u200f\u2028\u2029"
    r"\u202a-\u202e\u2066-\u2069\ufeff]")


def strip_controls(s):
    return STRIP_CONTROLS_RE.sub("", s)


def escape_text(s, cap=None, surrogates=False):
    """Escape control/bidi characters for display; ordinary text,
    including unicode, is unchanged. With cap, truncate the echo."""
    out = []
    for c in str(s):
        o = ord(c)
        if c == "\n":
            out.append("\\n")
        elif c == "\r":
            out.append("\\r")
        elif c == "\t":
            out.append("\\t")
        elif o < 32 or 0x7f <= o <= 0x9f or o in FORGE_ORDS \
                or 0x202a <= o <= 0x202e \
                or 0x2066 <= o <= 0x2069 or o == 0xfeff \
                or (surrogates and 0xd800 <= o <= 0xdfff):
            out.append(f"\\x{o:02x}" if o <= 0xff else f"\\u{o:04x}")
        else:
            out.append(c)
    text = "".join(out)
    if cap is not None and len(text) > cap:
        text = text[:cap] + f"...[truncated, {len(text)} chars]"
    return text


def homes():
    found = []
    cand = os.path.expanduser("~")
    if cand and cand != "~":
        found.append(os.path.realpath(cand))
    try:
        import pwd
        found.append(os.path.realpath(pwd.getpwuid(os.getuid()).pw_dir))
    except Exception:
        pass
    return tuple(dict.fromkeys(found))


def windows_system_dirs():
    if os.name != "nt":
        return ()
    return tuple(os.environ[k] for k in
                 ("SystemRoot", "ProgramFiles", "ProgramFiles(x86)",
                  "ProgramData") if os.environ.get(k))


def _credential_dirs(home_list):
    return tuple(os.path.join(h, d) for h in home_list
                 for d in (".ssh", ".aws", ".gnupg"))


def read_block_dirs():
    """System and credential directories reads must stay out of."""
    return ("/etc", "/usr", "/bin", "/sbin", "/boot", "/proc",
            "/sys", "/dev", "/var/lib", "/root/.ssh") \
        + _credential_dirs(homes()) + windows_system_dirs()


def write_block_dirs(skill_root):
    """Directories persist output must stay out of, incl. the skill."""
    return ("/etc", "/usr", "/bin", "/sbin", "/boot", "/proc",
            "/sys", "/dev", "/var", os.path.realpath(skill_root)) \
        + _credential_dirs(homes()) + windows_system_dirs()


def write_block_exact():
    return ("/", "/home", "/Users") + homes()


def within_root(path, root):
    try:
        return os.path.normcase(os.path.commonpath([path, root])) \
            == os.path.normcase(root)
    except ValueError:  # different Windows volumes
        return False


def under_any(path, dirs):
    return any(within_root(path, os.path.abspath(d)) for d in dirs)


def replace_with_retry(src, dst):
    """os.replace, retrying briefly on Windows when the destination
    is momentarily held open (antivirus, indexer, editor)."""
    delay = 0.05
    for attempt in range(7):
        try:
            os.replace(src, dst)
            return
        except PermissionError:
            if os.name != "nt" or attempt == 6:
                raise
            time.sleep(delay)
            delay *= 2


def atomic_write_text(path, text):
    """Temp file in the same directory + replace, LF preserved."""
    path = str(path)
    directory = os.path.dirname(path) or "."
    fd, tmp = tempfile.mkstemp(dir=directory, prefix=".design-tmp-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        os.chmod(tmp, 0o600)
        replace_with_retry(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def user_config_dir(app="lean-design-system"):
    if os.name == "nt":
        base = os.environ.get("APPDATA") \
            or str(Path.home() / "AppData" / "Roaming")
        return Path(base) / app
    return Path.home() / ".config" / app


def user_cache_dir(app="lean-design-system"):
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA") \
            or str(Path.home() / "AppData" / "Local")
        return Path(base) / app
    return Path.home() / ".cache" / app


def contrast_ratio(a, b):
    """WCAG contrast ratio between two RRGGBB hex colours."""
    def lum(h):
        c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
        c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4
             for x in c]
        return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
    la, lb = lum(a), lum(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def hsl_of(hexv):
    """(hue degrees, saturation, lightness) for an RRGGBB hex colour."""
    r, g, b = (int(hexv[i:i + 2], 16) / 255 for i in (0, 2, 4))
    mx, mn = max(r, g, b), min(r, g, b)
    light = (mx + mn) / 2
    if mx == mn:
        return 0.0, 0.0, light
    d = mx - mn
    sat = d / (2 - mx - mn) if (mx + mn) > 1 else d / (mx + mn)
    if mx == r:
        hue = ((g - b) / d) % 6
    elif mx == g:
        hue = (b - r) / d + 2
    else:
        hue = (r - g) / d + 4
    return hue * 60, sat, light


def hue_distance(a, b):
    """Smallest angular distance between two hues, in degrees."""
    d = abs(a - b) % 360
    return min(d, 360 - d)


def distinguishable_alternative(hexv, avoid_hue, bg):
    """Replacement colour distinguishable from a colliding partner.

    Rotates the hue of ``hexv`` until it sits at least 40 degrees
    from ``avoid_hue`` (the partner it collides with), keeps the
    saturation recognisable, and searches lightness until text
    contrast on ``bg`` reaches 4.5:1. Rotations landing within
    15 degrees of the error hue are skipped while any other
    rotation works, so a CTA suggestion does not read as danger.
    Returns (hex, hue distance from avoid_hue, contrast) or None.
    """
    import colorsys
    hue, sat, light = hsl_of(hexv)
    sat = min(0.85, max(0.55, sat))
    for skip_error in (True, False):
        for rot in (60, -60, 90, -90, 120, -120, 150, -150, 180, 45, -45):
            cand_hue = (hue + rot) % 360
            if hue_distance(cand_hue, avoid_hue) < 41:
                continue
            if skip_error and hue_distance(cand_hue, 4) < 15:
                continue
            best = None
            for i in range(5, 96):
                r, g, b = colorsys.hls_to_rgb(cand_hue / 360, i / 100, sat)
                cand = "".join(f"{round(c * 255):02X}" for c in (r, g, b))
                ratio = contrast_ratio(cand, bg)
                if ratio >= 4.5 and (best is None
                                     or abs(i / 100 - light)
                                     < abs(best[0] - light)):
                    best = (i / 100, cand, ratio)
            if best is not None:
                return best[1], hue_distance(cand_hue, avoid_hue), best[2]
    return None


def system_arg_tokens(args):
    """Tokenise ``system`` arguments exactly as parse_args will in
    the child, so parent and child can never disagree about which
    tokens are flags and which are values: a value flag consumes
    the next token even when it looks like a flag (an output-dir
    literally named --tokens or --page, --lang --force), -- stops
    flag parsing, and duplicate, unknown or valueless flags are
    rejected here, before any directory or lock file is created.
    Returns (pages, rest, opts, pos, term_idx, tokens_idx): rest
    is args with the --page tokens removed, everything else
    verbatim; term_idx is the index of the real -- terminator in
    rest (not a "--" consumed as a value), and tokens_idx the
    rest indices of the real --tokens flag tokens, so stripping
    them for later chain children cannot eat a same-named value
    elsewhere. Raises ValueError with the refusal message."""
    pages = []
    rest = []
    opts = {}
    pos = []
    term_idx = None
    tokens_idx = set()
    value_flags = {"--project-name": "project", "-p": "project",
                   "--output-dir": "output", "-o": "output",
                   "--page": "page", "--tokens": "tokens",
                   "--variance": "variance", "--motion": "motion",
                   "--density": "density", "--lang": "lang",
                   "--brand": "brand"}
    bool_flags = {"--persist": "persist", "--force": "force"}
    i = 0
    while i < len(args):
        a = args[i]
        if term_idx is not None:
            pos.append(a)
            rest.append(a)
            i += 1
            continue
        if a == "--":
            term_idx = len(rest)
            rest.append(a)
            i += 1
            continue
        if a in ("--help", "-h") and len(args) == 1:
            rest.append(a)
            i += 1
            continue
        name, eq, val = a.partition("=")
        if name in value_flags:
            canon = value_flags[name]
            if canon != "page" and canon in opts:
                raise ValueError(f"duplicate flag {name}")
            if eq:
                toks = [a]
            elif i + 1 < len(args):
                val = args[i + 1]
                toks = [a, val]
                i += 1
            else:
                raise ValueError(f"flag {name} needs a value")
            if canon == "page":
                pages.append(val)
            else:
                opts[canon] = val
                if canon == "tokens":
                    tokens_idx.update(
                        range(len(rest), len(rest) + len(toks)))
                rest.extend(toks)
        elif name in bool_flags and not eq:
            canon = bool_flags[name]
            if canon in opts:
                raise ValueError(f"duplicate flag {name}")
            opts[canon] = True
            rest.append(a)
        elif re.fullmatch(r"-[a-zA-Z].+", a) and a[:2] in value_flags:
            canon = value_flags[a[:2]]
            if canon in opts:
                raise ValueError(f"duplicate flag {a[:2]}")
            opts[canon] = a[2:]
            rest.append(a)
        elif a.startswith("-") and a != "-":
            raise ValueError(f"flag not allowed through wrapper: {a}. "
                             "See design.py --help")
        else:
            pos.append(a)
            rest.append(a)
        i += 1
    return pages, rest, opts, pos, term_idx, tokens_idx


def open_lock(path):
    """Open a stable regular lock file. Never unlink it while waiters exist."""
    import stat
    if os.path.islink(path):
        raise OSError("lock path is a link")
    flags = os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    fh = os.fdopen(os.open(path, flags, 0o644), "r+b")
    try:
        st = os.fstat(fh.fileno())
        if not stat.S_ISREG(st.st_mode) or not os.path.samestat(st, os.lstat(path)):
            raise OSError("lock path is not a regular file or changed")
        return fh
    except BaseException:
        fh.close()
        raise


def try_lock(fh):
    try:
        if os.name == "nt":
            import msvcrt
            fh.seek(0)
            msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return True
    except OSError:
        return False


def incomplete_html(source):
    """Return a reason only for structural EOF failures, not a validity verdict.

    Feeding without close() preserves unfinished markup. Browsers silently
    drop partial tags and repair the DOM, hiding these failures from probes.
    """
    from html.parser import HTMLParser

    class SourceParser(HTMLParser):
        CDATA_CONTENT_ELEMENTS = ("script", "style", "textarea", "title", "iframe", "xmp")
        required = frozenset(("main", "form", "dialog", "template", "button", "select",
                              "section", "article", "table", "div", "svg", "canvas"))

        def __init__(self):
            super().__init__(convert_charrefs=False)
            self.depth = {}

        def handle_starttag(self, tag, attrs):
            if tag in self.required:
                self.depth[tag] = self.depth.get(tag, 0) + 1

        def handle_endtag(self, tag):
            if self.depth.get(tag):
                self.depth[tag] -= 1

    parser = SourceParser()
    try:
        parser.feed(source)
    except (AssertionError, ValueError):
        return "unreadable markup"
    if parser.cdata_elem:
        return f"unfinished <{parser.cdata_elem}> at end of file"
    if parser.rawdata.startswith("<") and len(parser.rawdata) > 1:
        return "unfinished tag, attribute or comment at end of file"
    for tag, count in parser.depth.items():
        if count:
            return f"unclosed <{tag}> at end of file"
    return None
