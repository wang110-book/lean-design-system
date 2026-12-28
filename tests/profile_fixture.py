"""Keep CLI, MCP and review subprocesses inside a disposable user profile."""
import os
from pathlib import Path
import tempfile
import unittest
from contextlib import contextmanager


def profile(home):
    home = Path(home)
    return dict(HOME=str(home), USERPROFILE=str(home),
                APPDATA=str(home / "AppData/Roaming"),
                LOCALAPPDATA=str(home / "AppData/Local"),
                XDG_CACHE_HOME=str(home / ".cache"),
                XDG_CONFIG_HOME=str(home / ".config"))


def setUpModule():
    # Resolve read-only dependencies before redirecting profile locations.
    directory = tempfile.TemporaryDirectory()
    unittest.addModuleCleanup(directory.cleanup)
    env = profile(directory.name)
    cache = Path.home() / ".cache"
    local = Path(os.environ.get("LOCALAPPDATA", cache)) if os.name == "nt" else cache
    if "PLAYWRIGHT_BROWSERS_PATH" not in os.environ:
        env["PLAYWRIGHT_BROWSERS_PATH"] = str(local / "ms-playwright")
    if not os.environ.get("DESIGN_REVIEW_PYTHON"):
        for base in (local, cache):
            runtime = base / "lean-design-system/review-v1"
            worker = runtime / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
            if worker.is_file():
                env["DESIGN_REVIEW_PYTHON"] = str(worker)
                break
    env["DESIGN_REGISTRIES_OFFLINE"] = "1"
    env.update(DESIGN_REGISTRIES_CACHE=None, DESIGN_SERIAL=None)
    redirect = environment(**env)
    redirect.__enter__()
    unittest.addModuleCleanup(redirect.__exit__, None, None, None)


@contextmanager
def environment(**updates):
    # patch.dict clears *all* variables on exit, losing empty values on Windows.
    original = {k: os.environ.get(k) for k in updates}

    def apply(values):
        for key, value in values.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value

    try:
        apply(updates)
        yield
    finally:
        apply(original)
