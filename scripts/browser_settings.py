"""Small per-user browser preference. Reading the preference never starts a server."""
import os
from pathlib import Path
import stat

MODES = ("serial", "parallel")


def preference_path():
    return Path.home() / ".config" / "lean-design-system" / "browser-mode"


def preference(path):
    """Return the selected mode and whether a broken setting needs repair."""
    try:
        if not stat.S_ISREG(path.lstat().st_mode):
            return "serial", True
        with path.open("rb") as stream:
            value = stream.read(32)
        if len(value) < 32 and value.strip() in (b"serial", b"parallel"):
            return value.strip().decode("ascii"), False
    except FileNotFoundError:
        # Preserve old automation until this user saves a preference.
        return ("parallel" if os.environ.get("DESIGN_SERIAL") == "0" else "serial"), False
    except OSError:
        pass
    return "serial", True


def allow_parallel():
    return (os.cpu_count() or 1) >= 4 and preference(preference_path())[0] == "parallel"


def save(path, mode):
    import tempfile
    if mode not in MODES:
        raise ValueError("Unexpected browser mode")
    if path.is_symlink():
        raise OSError("Unexpected settings link")
    if path.is_file() and preference(path) == (mode, False):
        return
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write((mode + "\n").encode("ascii"))
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)
