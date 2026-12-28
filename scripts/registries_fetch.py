#!/usr/bin/env python3
"""Runtime shadcn registry directory with local cache.

The curated six libraries in references/registries.json stay the
licence-checked defaults. This module additionally fetches the official
shadcn registry directory (https://ui.shadcn.com/r/registries.json,
confirmed in the shadcn registry-index docs) so new namespaces are
discoverable without editing the curated file. Results are cached with
a timestamp; when the network is unavailable the cache is used, and
with no cache the curated list alone is returned. Nothing here writes
to references/registries.json.

Directory entries carry no licence information, so non-curated entries
are marked licence-unknown and must be checked before use. Curated
entries keep their licence/checked annotations verbatim.

Usage:
  python3 scripts/registries_fetch.py [--keyword TEXT] [--json]
      [--refresh] [--offline] [--ttl-days N] [--cache-file PATH]
"""
import argparse
import json
import math
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CURATED_FILE = ROOT / "references" / "registries.json"
DIRECTORY_URL = "https://ui.shadcn.com/r/registries.json"
DEFAULT_TTL_DAYS = 7
TIMEOUT_SECONDS = 10
MAX_BYTES = 8 * 1024 * 1024


def default_cache_file():
    if os.name == "nt" and os.environ.get("LOCALAPPDATA"):
        base = Path(os.environ["LOCALAPPDATA"])
    elif os.environ.get("XDG_CACHE_HOME"):
        base = Path(os.environ["XDG_CACHE_HOME"])
    else:
        base = Path.home() / ".cache"
    return base / "lean-design-system" / "registries-directory.json"


def load_curated(path=CURATED_FILE):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return data


def normalize_directory(payload):
    """Accept the directory list form, a wrapped object, or the legacy
    namespace -> url-template mapping. Returns a list of dicts with
    name/homepage/url/description; logo SVGs are dropped."""
    entries = []
    if isinstance(payload, dict) and payload and all(
            isinstance(v, str) for v in payload.values()):
        items = [{"name": k, "url": v} for k, v in payload.items()]
    elif isinstance(payload, dict):
        items = payload.get("registries") or payload.get("items") or []
    elif isinstance(payload, list):
        items = payload
    else:
        items = []
    if not isinstance(items, list):
        return []
    for item in items:
        if not isinstance(item, dict):
            continue
        name = str(item.get("name") or item.get("namespace") or "").strip()
        if not name.startswith("@"):
            continue
        entries.append({
            "name": name,
            "homepage": str(item.get("homepage") or item.get("site") or ""),
            "url": str(item.get("url") or ""),
            "description": str(item.get("description") or ""),
        })
    return entries


def fetch_directory(url=DIRECTORY_URL, timeout=TIMEOUT_SECONDS):
    request = urllib.request.Request(
        url, headers={"User-Agent": "lean-design-system/registries_fetch",
                      "Accept": "application/json"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        body = response.read(MAX_BYTES + 1)
    if len(body) > MAX_BYTES:
        raise ValueError("registry directory response too large")
    entries = normalize_directory(json.loads(body.decode("utf-8")))
    if not entries:
        raise ValueError("registry directory contained no usable entries")
    return entries


def read_cache(cache_file):
    try:
        data = json.loads(Path(cache_file).read_text(encoding="utf-8"))
        if not isinstance(data, dict) or not isinstance(data.get("entries"), list):
            return None
        entries = normalize_directory(data["entries"])
        fetched_at = data["fetched_at"]
        if (type(fetched_at) not in (int, float) or not math.isfinite(fetched_at)
                or fetched_at < 0 or len(entries) != len(data["entries"])):
            return None
    except (OSError, ValueError, KeyError, TypeError, OverflowError):
        return None
    if not entries:
        return None
    return {"fetched_at": fetched_at, "source": data.get("source", ""),
            "entries": entries}


def write_cache(cache_file, entries, source=DIRECTORY_URL):
    cache_file = Path(cache_file)
    cache_file.parent.mkdir(parents=True, exist_ok=True)
    payload = {"fetched_at": time.time(), "source": source,
               "entries": entries}
    tmp = cache_file.with_name(cache_file.name + ".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False) + "\n",
                   encoding="utf-8")
    os.replace(tmp, cache_file)


def load_directory(cache_file=None, ttl_days=DEFAULT_TTL_DAYS,
                   refresh=False, offline=False, timeout=TIMEOUT_SECONDS,
                   url=DIRECTORY_URL, quiet=False):
    """Return (entries, status). status is one of: fresh (fetched now),
    cache (within TTL), stale-cache (network failed, old cache used),
    curated-only (no cache and network unavailable/disabled)."""
    cache_file = Path(cache_file) if cache_file else default_cache_file()
    cached = read_cache(cache_file)
    if cached and not refresh:
        age = time.time() - cached["fetched_at"]
        if age <= ttl_days * 86400:
            return cached["entries"], "cache"
    if offline:
        if cached:
            return cached["entries"], "stale-cache"
        return [], "curated-only"
    try:
        entries = fetch_directory(url=url, timeout=timeout)
    except (OSError, ValueError, urllib.error.URLError) as exc:
        if not quiet:
            print(f"warning: registry directory unavailable ({exc}); "
                  f"using {'cached copy' if cached else 'curated list only'}",
                  file=sys.stderr)
        if cached:
            return cached["entries"], "stale-cache"
        return [], "curated-only"
    try:
        write_cache(cache_file, entries, source=url)
    except OSError as exc:
        if not quiet:
            print(f"warning: could not write registry cache ({exc})",
                  file=sys.stderr)
    return entries, "fresh"


def merged_registries(curated=None, directory_entries=()):
    """Curated entries first (annotations preserved), then directory-only
    namespaces marked licence-unknown. @shadcn is the CLI built-in and
    is not expected in the directory index."""
    if curated is None:
        curated = load_curated()
    checked = curated.get("checked", "")
    by_name = {e["name"]: e for e in directory_entries}
    merged = []
    seen = set()
    for entry in curated.get("registries", []):
        item = dict(entry)
        item["curated"] = True
        item["checked"] = checked
        seen.add(item.get("namespace"))
        directory = by_name.get(item.get("namespace"))
        if directory:
            item["directory_url"] = directory["url"]
            item["directory_homepage"] = directory["homepage"]
            item["directory_description"] = directory["description"]
        merged.append(item)
    for entry in directory_entries:
        if entry["name"] in seen:
            continue
        merged.append({
            "name": entry["name"],
            "namespace": entry["name"],
            "use": entry["description"],
            "licence": "unknown, check before use",
            "install": f"npx shadcn@latest add {entry['name']}/<name>",
            "site": entry["homepage"],
            "directory_url": entry["url"],
            "curated": False,
        })
    return merged


def filter_keyword(entries, keyword):
    if not keyword:
        return entries
    needle = keyword.lower()
    out = []
    for entry in entries:
        haystack = " ".join(
            [str(entry.get(k, "")) for k in
             ("name", "namespace", "use", "licence", "site",
              "directory_description", "directory_homepage")]
            + [str(a) for a in entry.get("aliases", [])]).lower()
        if needle in haystack:
            out.append(entry)
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--keyword", default=None)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--refresh", action="store_true",
                        help="ignore cache TTL and refetch")
    parser.add_argument("--offline", action="store_true",
                        help="never touch the network; cache or curated only")
    parser.add_argument("--ttl-days", type=float, default=DEFAULT_TTL_DAYS)
    parser.add_argument("--cache-file", default=None)
    parser.add_argument("--timeout", type=float, default=TIMEOUT_SECONDS)
    args = parser.parse_args(argv)

    entries, status = load_directory(
        cache_file=args.cache_file, ttl_days=args.ttl_days,
        refresh=args.refresh, offline=args.offline, timeout=args.timeout)
    merged = filter_keyword(merged_registries(directory_entries=entries),
                             args.keyword)
    if args.json:
        print(json.dumps({"source": DIRECTORY_URL, "status": status,
                          "count": len(merged), "registries": merged},
                         ensure_ascii=False, indent=2))
        return 0
    print(f"registry directory: {status}, {len(merged)} entries "
          f"(curated first, licence-checked; rest licence-unknown)")
    for entry in merged:
        mark = "*" if entry.get("curated") else " "
        print(f"{mark} {entry['namespace']:<24} {entry.get('use', '')} "
              f"[{entry.get('licence', '')}]")
    return 0


if __name__ == "__main__":
    sys.exit(main())
