"""Local, opt-in recommendation feedback recorder (stdlib-only, offline).

Stores user-submitted ratings in ``<user_config_dir>/feedback.jsonl`` only when
explicitly invoked via ``design.py feedback record``. Never uploads anything.
"""
from collections import Counter
from contextlib import contextmanager
import os
import time
from datetime import datetime, timezone
import json
from pathlib import Path

MAX_RECORDS = 5000
LTR_THRESHOLD = 200


def _load_shared():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "_shared", str(Path(__file__).with_name("_shared.py")))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def feedback_path():
    return _load_shared().user_config_dir() / "feedback.jsonl"


def _read_lines(path):
    if not path.is_file():
        return []
    entries = []
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
                if isinstance(obj, dict):
                    entries.append(obj)
            except ValueError:
                continue
    return entries


@contextmanager
def _locked(path, shared, timeout=10):
    # Serialize the *whole* transaction on a sidecar. Atomic replacement
    # changes the data file identity, so locking the JSONL itself is unsafe.
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    try:
        os.chmod(path.parent, 0o700)
    except OSError:
        pass
    with shared.open_lock(path.with_suffix(".lock")) as handle:
        deadline = time.monotonic() + timeout
        while not shared.try_lock(handle):
            if time.monotonic() >= deadline:
                raise TimeoutError("feedback file is busy, retry")
            time.sleep(0.025)
        yield


def record_feedback(query, domain, picked, rating, *, route=None, note=None):
    """Validate and store one opt-in feedback entry in local feedback.jsonl."""
    shared = _load_shared()
    if rating not in ("good", "bad"):
        raise ValueError(f"rating must be 'good' or 'bad', got {rating!r}")
    if not isinstance(query, str) or not query.strip():
        raise ValueError("query must be a non-empty string")
    if not isinstance(picked, str) or not picked.strip():
        raise ValueError("picked must be a non-empty string")
    if domain not in shared.DOMAINS and domain != "system":
        raise ValueError(f"unknown domain {domain!r}; expected one of {shared.DOMAINS + ['system']}")

    record = {
        "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "query": shared.escape_text(query.strip(), cap=300),
        "domain": domain,
        "picked": shared.escape_text(picked.strip(), cap=300),
        "rating": rating,
    }
    if route:
        record["route"] = shared.escape_text(str(route).strip(), cap=64)
    if note:
        record["note"] = shared.escape_text(str(note).strip(), cap=300)

    path = feedback_path()
    with _locked(path, shared):
        entries = _read_lines(path)
        entries.append(record)
        payload = "".join(json.dumps(item, ensure_ascii=False) + "\n"
                          for item in entries[-MAX_RECORDS:])
        shared.atomic_write_text(path, payload)
    return record


def feedback_stats():
    """Summarize locally stored opt-in feedback records."""
    path = feedback_path()
    entries = _read_lines(path)
    ratings = Counter(item.get("rating") for item in entries)
    domains = Counter(item.get("domain") for item in entries)
    total = len(entries)
    return {
        "path": str(path),
        "total": total,
        "good": ratings.get("good", 0),
        "bad": ratings.get("bad", 0),
        "by_domain": dict(sorted(domains.items())),
        "ltr_ready": total >= LTR_THRESHOLD,
        "ltr_threshold": LTR_THRESHOLD,
    }


def clear_feedback():
    """Delete local feedback.jsonl if present. Returns True if removed."""
    path = feedback_path()
    with _locked(path, _load_shared()):
        if path.is_file():
            path.unlink()
            return True
        return False
