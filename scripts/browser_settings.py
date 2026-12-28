"""Small per-user browser preference. Reading never starts a server."""
import os
from pathlib import Path
import stat


def _load_shared():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "_shared", str(Path(__file__).with_name("_shared.py")))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_shared = _load_shared()
MODES = ("serial", "parallel")


def preference_path():
    # Windows: %APPDATA%\lean-design-system (roaming profile), not the
    # POSIX ~/.config layout that OneDrive redirection can break.
    return _shared.user_config_dir() / "browser-mode"


def _legacy_path():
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
        # Pre-APPDATA Windows installs kept the file under ~/.config;
        # honour it until the next save migrates to preference_path().
        legacy = _legacy_path()
        if os.name == "nt" and Path(path) != legacy and legacy.exists():
            return preference(legacy)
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
        _shared.replace_with_retry(name, path)
    finally:
        Path(name).unlink(missing_ok=True)
