"""Incremental GitHub stable-release updater for lean-design-system (stdlib only).

Mirrors the safety design of e2e-suite's plugin-update engine:
- Single stable channel backed by official GitHub release tags + update-manifest.json
- LF-normalized SHA-256 verification for text files, raw bytes for binaries
- Strict relative path & symlink escape rejection across all platforms
- Atomic replacement with full backup + reverse-order rollback on failure
- Preserves local user edits on removed files, MCP python paths, and user config
- Process-local HMAC one-time plan token (10-min TTL) + non-reentrant apply lock
"""
import base64
from datetime import datetime, timezone
import hashlib
import hmac
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import stat
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

OFFICIAL_REPO = "wang110-book/lean-design-system"
INSTALLED_MANIFEST = ".lean-design-system-installed-manifest.json"
TAGS_PER_PAGE = 100
MAX_TAG_PAGES = 3
NETWORK_TIMEOUT_S = 20
MAX_MANIFEST_BYTES = 2 * 1024 * 1024
MAX_FILE_BYTES = 16 * 1024 * 1024
PLAN_TTL_S = 600
MAX_PLANS = 100
MAX_CONSUMED = 200
MAX_PREVIEW_ITEMS = 60
CASE_INSENSITIVE_FS = os.name == "nt" or os.uname().sysname == "Darwin" if hasattr(os, "uname") else os.name == "nt"
BINARY_EXT = re.compile(
    r"\.(?:png|jpe?g|gif|ico|dll|exe|zip|gz|woff2?|ttf|eot|pdf|docx|xlsx|pptx|webp|avif|bmp|wasm|node|sqlite|db|mp4|mp3|tar|7z|pyc)$",
    re.I,
)
SEMVER_RE = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$")
TAG_RE = re.compile(r"^v(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$")
HEX64_RE = re.compile(r"^[0-9a-f]{64}$", re.I)

MODE_LABEL = "GitHub 正式版增量更新（逐文件 SHA-256 校验，失败自动回滚）"
HOST_DISPLAY = {
    "antigravity": "反重力（Antigravity）",
    "zcode": "ZCode",
    "codex": "Codex",
    "claude-code": "Claude Code",
    "standalone": "独立 MCP",
}
ZCODE_UI_SURFACES = [
    {
        "id": "settings",
        "title": {"zh-CN": "设计系统", "en-US": "Design System"},
        "icon": "palette",
        "server": "lean-ui",
        "resourceUri": "ui://lean-design-system/settings.html",
        "availability": "session",
    }
]
PLUGIN_LAYOUTS = ("antigravity", "zcode", "codex", "plugin")
NATIVE_MANIFEST_PATHS = (
    "plugin.json",
    ".antigravity-plugin/plugin.json",
    ".codex-plugin/plugin.json",
    ".zcode-plugin/plugin.json",
)

_PLAN_SECRET = os.urandom(32)
_PLANS = {}
_CONSUMED = []
_PLANS_LOCK = threading.Lock()
_APPLY_LOCK = threading.Lock()

_SHARED_CACHE = None


def _shared():
    global _SHARED_CACHE
    if _SHARED_CACHE is None:
        spec = importlib.util.spec_from_file_location(
            "_shared", str(Path(__file__).with_name("_shared.py"))
        )
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _SHARED_CACHE = mod
    return _SHARED_CACHE


def _default_repo():
    return (os.environ.get("LEAN_DESIGN_UPDATE_REPO") or OFFICIAL_REPO).strip() or OFFICIAL_REPO


def _norm_key(rel):
    return rel.lower() if CASE_INSENSITIVE_FS else rel


def _sha256(data):
    return hashlib.sha256(data).hexdigest()


def normalized_content(data, rel):
    """Align text hashes with LF line endings (.gitattributes); keep binaries raw."""
    if BINARY_EXT.search(rel) or b"\x00" in data:
        return data
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return data
    return text.replace("\r\n", "\n").encode("utf-8")


def compare_semver(a, b):
    ma = SEMVER_RE.match(a or "") if isinstance(a, str) else None
    mb = SEMVER_RE.match(b or "") if isinstance(b, str) else None
    if not ma or not mb:
        raise ValueError(f"invalid semver: {a!r} vs {b!r}")
    ta = tuple(int(x) for x in ma.groups())
    tb = tuple(int(x) for x in mb.groups())
    return (ta > tb) - (ta < tb)


def safe_rel(rel):
    if not isinstance(rel, str) or not rel:
        return None
    norm = rel.replace("\\", "/")
    if norm.startswith("/") or "\x00" in norm:
        return None
    # Reject Windows drive letters like C:/foo
    if len(norm) >= 2 and norm[1] == ":" and norm[0].isalpha():
        return None
    parts = norm.split("/")
    if any(not p or p in (".", "..") for p in parts):
        return None
    return norm


def _is_link(st):
    return stat.S_ISLNK(st.st_mode) or bool(getattr(st, "st_reparse_tag", 0))


def safe_join(root, rel):
    norm = safe_rel(rel)
    if not norm:
        raise ValueError(f"unsafe-path: {rel}")
    base = Path(os.path.abspath(root))
    abs_path = Path(os.path.abspath(os.path.join(base, *norm.split("/"))))
    try:
        abs_path.relative_to(base)
    except ValueError as exc:
        raise ValueError(f"path-outside-root: {rel}") from exc
    real_base = os.path.realpath(base)
    check_base = _norm_key(real_base)
    cur = base
    for part in norm.split("/"):
        cur = cur / part
        try:
            st = os.lstat(cur)
        except FileNotFoundError:
            break
        if _is_link(st):
            real_cur = os.path.realpath(cur)
            check_cur = _norm_key(real_cur)
            if check_cur != check_base and not check_cur.startswith(check_base + os.sep):
                raise ValueError(f"symlink-outside-root: {rel}")
    return abs_path


def _read_json(path, fallback=None):
    try:
        return json.loads(Path(path).read_bytes().decode("utf-8"))
    except (OSError, ValueError, UnicodeDecodeError):
        return fallback


def default_install_root():
    """Resolve plugin root when nested under skills/lean-design-system/."""
    skill_root = Path(__file__).resolve().parents[1]
    if skill_root.name == "lean-design-system" and skill_root.parent.name == "skills":
        outer = skill_root.parent.parent
        if any((outer / m).is_file() for m in NATIVE_MANIFEST_PATHS):
            return outer
    return skill_root


def _has_source_git(root):
    root = Path(root)
    if (root / ".git").exists():
        return True
    if root.name == "lean-design-system" and root.parent.name == "skills":
        if (root.parent.parent / ".git").exists():
            return True
    return False


def detect_plugin_layout(plugin_root, host_hint=None):
    root = Path(plugin_root)
    if _has_source_git(root):
        return "source"
    saved = _read_json(root / INSTALLED_MANIFEST)
    if isinstance(saved, dict) and saved.get("layout") in (*PLUGIN_LAYOUTS, "skill"):
        return saved["layout"]
    if host_hint in ("antigravity", "zcode", "codex"):
        manifest_map = {
            "antigravity": ("plugin.json", ".antigravity-plugin/plugin.json"),
            "zcode": (".zcode-plugin/plugin.json",),
            "codex": (".codex-plugin/plugin.json",),
        }
        if any((root / m).is_file() for m in manifest_map[host_hint]):
            return host_hint
    has_any_native = any((root / m).is_file() for m in NATIVE_MANIFEST_PATHS)
    if has_any_native:
        return "plugin"
    if (root / "SKILL.md").is_file() and (root / "scripts" / "design.py").is_file():
        return "skill"
    return "unknown"


def _read_shared_version(path):
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError:
        return None
    m = re.search(r'^VERSION\s*=\s*["\'](\d+\.\d+\.\d+)["\']', text, re.M)
    return m.group(1) if m else None


def read_installed_version(plugin_root, layout=None):
    root = Path(plugin_root)
    if layout is None:
        layout = detect_plugin_layout(root)
    if layout in ("antigravity", "zcode", "codex", "plugin"):
        candidates = {
            "antigravity": ("plugin.json", ".antigravity-plugin/plugin.json"),
            "zcode": (".zcode-plugin/plugin.json", "plugin.json"),
            "codex": (".codex-plugin/plugin.json", "plugin.json"),
            "plugin": NATIVE_MANIFEST_PATHS,
        }[layout]
        for rel in candidates:
            obj = _read_json(root / rel)
            if isinstance(obj, dict) and isinstance(obj.get("version"), str) and SEMVER_RE.match(obj["version"]):
                return obj["version"]
    for rel in ("scripts/_shared.py", "skills/lean-design-system/scripts/_shared.py"):
        ver = _read_shared_version(root / rel)
        if ver:
            return ver
    return "0.0.0"


def map_target(layout, source_rel):
    if layout == "skill":
        if source_rel == "assets/logo.svg":
            return None
        return source_rel
    if layout in PLUGIN_LAYOUTS:
        if source_rel == "assets/logo.svg":
            return "assets/logo.svg"
        return f"skills/lean-design-system/{source_rel}"
    return None


def validate_manifest(raw):
    if not isinstance(raw, dict) or raw.get("schemaVersion") != 1:
        return None
    version = raw.get("version")
    if not isinstance(version, str) or not SEMVER_RE.match(version):
        return None
    raw_files = raw.get("files")
    if not isinstance(raw_files, dict) or not raw_files:
        return None
    files = {}
    for rel, meta in raw_files.items():
        norm = safe_rel(rel)
        if not norm or not isinstance(meta, dict):
            return None
        sha = meta.get("sha256")
        size = meta.get("size")
        if not isinstance(sha, str) or not HEX64_RE.match(sha):
            return None
        if not isinstance(size, int) or isinstance(size, bool) or size < 0:
            return None
        files[norm] = {"sha256": sha.lower(), "size": size}
    manifest_root = raw.get("root", "")
    if manifest_root != "":
        if not isinstance(manifest_root, str) or safe_rel(manifest_root) is None:
            return None
        manifest_root = safe_rel(manifest_root)
    return {
        "schemaVersion": 1,
        "root": manifest_root,
        "version": version,
        "tag": f"v{version}",
        "generatedAt": raw.get("generatedAt") if isinstance(raw.get("generatedAt"), str) else None,
        "notes": raw.get("notes")[:2000] if isinstance(raw.get("notes"), str) else "",
        "files": files,
    }


def _build_targets(layout, manifest):
    targets = {}
    for source_rel, meta in manifest["files"].items():
        target = map_target(layout, source_rel)
        if target:
            targets[source_rel] = {"target": target, "meta": meta}
    return targets


def _file_digest(path):
    p = Path(path)
    if not p.is_file():
        return None
    return _sha256(p.read_bytes())


def _measure_installed_bytes(plugin_root):
    total = 0
    root = Path(plugin_root)
    skip = {".git", "__pycache__", ".pytest_cache", "node_modules"}
    try:
        for dp, dn, fn in os.walk(root):
            dn[:] = [d for d in dn if d not in skip]
            for name in fn:
                p = Path(dp) / name
                try:
                    st = os.lstat(p)
                except OSError:
                    continue
                if _is_link(st) or not stat.S_ISREG(st.st_mode):
                    continue
                total += st.st_size
    except OSError:
        return 0
    return total


def _build_manifest_bump_writes(plugin_root, layout, new_version):
    """Prepare version bumps for native plugin manifests without touching MCP configs."""
    if layout not in PLUGIN_LAYOUTS:
        return []
    bumps = []
    root = Path(plugin_root)
    for rel in NATIVE_MANIFEST_PATHS:
        abs_path = safe_join(root, rel)
        if not abs_path.is_file():
            continue
        obj = _read_json(abs_path)
        if not isinstance(obj, dict):
            continue
        updated = dict(obj)
        changed = False
        if updated.get("version") != new_version:
            updated["version"] = new_version
            changed = True
        if rel == ".zcode-plugin/plugin.json" and "ui" not in updated:
            updated["ui"] = {"surfaces": ZCODE_UI_SURFACES}
            changed = True
        if changed:
            data = (json.dumps(updated, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
            bumps.append((rel, data))
    return bumps


def plan_update(plugin_root, layout, manifest):
    root = Path(plugin_root)
    targets = _build_targets(layout, manifest)
    target_paths = {entry["target"] for entry in targets.values()}
    target_keys = {_norm_key(p) for p in target_paths}
    added, updated, deleted, kept_local = [], [], [], []
    unchanged = 0
    for source_rel, entry in targets.items():
        target = entry["target"]
        meta = entry["meta"]
        abs_path = safe_join(root, target)
        if not abs_path.exists():
            added.append({"path": target, "source": source_rel, "sha256": meta["sha256"], "size": meta["size"]})
            continue
        raw = abs_path.read_bytes()
        norm = normalized_content(raw, target)
        if _sha256(norm) == meta["sha256"] and len(norm) == meta["size"]:
            unchanged += 1
        else:
            updated.append({"path": target, "source": source_rel, "sha256": meta["sha256"], "size": meta["size"]})
    # Include root README.md mirror when present in native plugin layouts
    if layout in PLUGIN_LAYOUTS and "README.md" in manifest["files"] and (root / "README.md").is_file():
        readme_meta = manifest["files"]["README.md"]
        raw = (root / "README.md").read_bytes()
        norm = normalized_content(raw, "README.md")
        if _sha256(norm) != readme_meta["sha256"] or len(norm) != readme_meta["size"]:
            updated.append({
                "path": "README.md",
                "source": "README.md",
                "sha256": readme_meta["sha256"],
                "size": readme_meta["size"],
            })
            target_paths.add("README.md")
            target_keys.add(_norm_key("README.md"))

    old = _read_json(root / INSTALLED_MANIFEST)
    renamed_keys = set()
    if isinstance(old, dict) and isinstance(old.get("files"), dict):
        old_layout = old.get("layout")
        if old_layout in (None, layout) or (old_layout in PLUGIN_LAYOUTS and layout in PLUGIN_LAYOUTS):
            for old_path, old_meta in old["files"].items():
                rel = safe_rel(old_path)
                if not rel or rel in target_paths:
                    continue
                abs_path = safe_join(root, rel)
                if not abs_path.exists():
                    continue
                is_case_rename = CASE_INSENSITIVE_FS and _norm_key(rel) in target_keys
                if is_case_rename:
                    renamed_keys.add(_norm_key(rel))
                expected_hash = (
                    old_meta.get("sha256").lower()
                    if isinstance(old_meta, dict) and isinstance(old_meta.get("sha256"), str) and old_meta.get("sha256")
                    else None
                )
                current_hash = _sha256(normalized_content(abs_path.read_bytes(), rel))
                if is_case_rename or expected_hash is None or current_hash == expected_hash:
                    deleted.append({"path": rel, "sha256": current_hash, "caseRename": is_case_rename})
                else:
                    kept_local.append({"path": rel, "reason": "modified-locally"})

    if renamed_keys:
        existing_paths = {x["path"] for x in added} | {x["path"] for x in updated}
        for source_rel, entry in targets.items():
            target = entry["target"]
            meta = entry["meta"]
            if _norm_key(target) in renamed_keys and target not in existing_paths:
                updated.append({"path": target, "source": source_rel, "sha256": meta["sha256"], "size": meta["size"]})
                unchanged = max(0, unchanged - 1)

    total_bytes = sum(int(x.get("size") or 0) for x in (*added, *updated))
    return {
        "added": added,
        "updated": updated,
        "deleted": deleted,
        "keptLocal": kept_local,
        "unchanged": unchanged,
        "totalBytes": total_bytes,
    }


def plan_hash(plugin_root, layout, diff, source_files):
    root = Path(plugin_root)
    actions = {}
    for kind in ("added", "updated", "deleted", "keptLocal"):
        actions[kind] = [
            [item, _file_digest(safe_join(root, item["path"]))]
            for item in diff[kind]
        ]
    manifest_digests = [
        [rel, _file_digest(safe_join(root, rel))]
        for rel in NATIVE_MANIFEST_PATHS
        if layout in PLUGIN_LAYOUTS
    ]
    payload = [
        layout,
        source_files,
        actions,
        _file_digest(root / INSTALLED_MANIFEST),
        manifest_digests,
    ]
    return _sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8"))


class _FetchError(Exception):
    def __init__(self, msg, status=0):
        super().__init__(msg)
        self.status = status


def _default_fetch(url, headers=None, timeout=NETWORK_TIMEOUT_S):
    req = urllib.request.Request(url, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read(MAX_FILE_BYTES + 1)
            if len(raw) > MAX_FILE_BYTES:
                raise _FetchError("下载文件超过大小上限", status=0)
            hdrs = {k.lower(): v for k, v in resp.headers.items()}
            return {"ok": 200 <= resp.status < 300, "status": resp.status, "headers": hdrs, "body": raw}
    except urllib.error.HTTPError as exc:
        return {"ok": False, "status": exc.code, "headers": {}, "body": b""}
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise _FetchError(str(exc), status=0) from exc


def _format_network_error(err, kind="check"):
    status = getattr(err, "status", 0)
    if status == 404:
        if kind == "manifest":
            return "该正式版本尚未附带 update-manifest.json 增量清单，请前往 GitHub Releases 手动下载更新包。"
        return "未找到 GitHub 仓库或正式发布标签，请稍后重试。"
    if status == 403:
        return "GitHub API 请求频率受限（HTTP 403），请稍后再试或检查网络代理。"
    if status:
        return f"请求 GitHub 失败（HTTP {status}），请稍后重试。"
    text = str(err or "")
    if "timed out" in text.lower() or "timeout" in text.lower():
        return "连接 GitHub 超时，请检查网络或代理设置后重试。"
    return f"无法连接 GitHub（{text[:120] or '网络错误'}），请检查网络或代理设置后重试。"


def _fetch_bytes(url, fetch_fn=None):
    fn = fetch_fn or _default_fetch
    headers = {"User-Agent": "lean-design-system-updater", "Accept": "*/*"}
    res = fn(url, headers=headers, timeout=NETWORK_TIMEOUT_S)
    if not res or not res.get("ok"):
        status = (res or {}).get("status", 0)
        raise _FetchError(f"http-{status or 'error'}", status=status)
    body = res.get("body", b"")
    if isinstance(body, str):
        body = body.encode("utf-8")
    return body, res.get("headers") or {}


def fetch_latest_tag(repo=None, fetch_fn=None):
    repo = repo or _default_repo()
    next_url = f"https://api.github.com/repos/{repo}/tags?per_page={TAGS_PER_PAGE}"
    seen = []
    fn = fetch_fn or _default_fetch
    headers = {
        "User-Agent": "lean-design-system-updater",
        "Accept": "application/json, text/plain, */*",
    }
    for _ in range(MAX_TAG_PAGES):
        if not next_url:
            break
        res = fn(next_url, headers=headers, timeout=NETWORK_TIMEOUT_S)
        if not res or not res.get("ok"):
            status = (res or {}).get("status", 0)
            raise _FetchError(f"http-{status or 'error'}", status=status)
        body = res.get("body", b"")
        arr = json.loads(body.decode("utf-8") if isinstance(body, (bytes, bytearray)) else body)
        if not isinstance(arr, list):
            break
        for item in arr:
            name = str((item or {}).get("name") or "")
            if TAG_RE.match(name):
                seen.append(name)
        hdrs = {k.lower(): v for k, v in (res.get("headers") or {}).items()}
        link = hdrs.get("link") or ""
        m = re.search(r'<([^>]+)>;\s*rel="next"', link, re.I)
        next_url = m.group(1) if (len(arr) >= TAGS_PER_PAGE and m) else None
    seen.sort(key=lambda t: tuple(int(x) for x in t[1:].split(".")), reverse=True)
    return seen[0] if seen else None


def fetch_manifest(repo, tag, fetch_fn=None):
    url = f"https://raw.githubusercontent.com/{repo}/{tag}/update-manifest.json"
    body, _ = _fetch_bytes(url, fetch_fn=fetch_fn)
    if len(body) > MAX_MANIFEST_BYTES:
        return None
    raw = json.loads(body.decode("utf-8"))
    return validate_manifest(raw)


def _raw_file_url(repo, tag, manifest_root, source_rel):
    parts = []
    if manifest_root:
        parts.extend(urllib.parse.quote(p, safe="") for p in manifest_root.split("/"))
    parts.extend(urllib.parse.quote(p, safe="") for p in source_rel.split("/"))
    return f"https://raw.githubusercontent.com/{repo}/{tag}/" + "/".join(parts)


def check_for_plugin_update(plugin_root=None, fetch_fn=None, repo=None, host_hint=None):
    root = Path(plugin_root) if plugin_root is not None else default_install_root()
    repo = repo or _default_repo()
    layout = detect_plugin_layout(root, host_hint=host_hint)
    current_version = read_installed_version(root, layout)
    installed_bytes = _measure_installed_bytes(root)
    repo_url = f"https://github.com/{repo}"
    if layout == "source":
        return {
            "ok": True,
            "updatable": False,
            "reason": "source-repo",
            "layout": layout,
            "currentVersion": current_version,
            "installedBytes": installed_bytes,
            "hasUpdate": False,
            "repoUrl": repo_url,
        }
    if layout == "unknown":
        return {
            "ok": False,
            "reason": "unknown-layout",
            "error": "无法识别当前插件安装布局，无法执行原地更新。",
            "layout": layout,
            "currentVersion": current_version,
            "repoUrl": repo_url,
        }
    try:
        latest_tag = fetch_latest_tag(repo=repo, fetch_fn=fetch_fn)
    except (ValueError, _FetchError) as exc:
        return {
            "ok": False,
            "reason": "network-error",
            "error": _format_network_error(exc, "tags"),
            "layout": layout,
            "currentVersion": current_version,
            "repoUrl": repo_url,
        }
    if not latest_tag:
        return {
            "ok": False,
            "reason": "no-release-tags",
            "error": "GitHub 仓库尚无正式发布标签。",
            "layout": layout,
            "currentVersion": current_version,
            "repoUrl": repo_url,
        }
    latest_version = latest_tag[1:]
    tag_url = f"{repo_url}/tree/{latest_tag}"
    if compare_semver(latest_version, current_version) <= 0:
        return {
            "ok": True,
            "updatable": True,
            "layout": layout,
            "currentVersion": current_version,
            "installedBytes": installed_bytes,
            "latestVersion": latest_version,
            "latestTag": latest_tag,
            "hasUpdate": False,
            "repoUrl": repo_url,
            "tagUrl": tag_url,
        }
    try:
        manifest = fetch_manifest(repo, latest_tag, fetch_fn=fetch_fn)
    except (ValueError, UnicodeDecodeError, _FetchError) as exc:
        status = getattr(exc, "status", 0)
        return {
            "ok": False,
            "reason": "manifest-missing" if status == 404 else "network-error",
            "error": _format_network_error(exc, "manifest"),
            "layout": layout,
            "currentVersion": current_version,
            "latestVersion": latest_version,
            "latestTag": latest_tag,
            "repoUrl": repo_url,
            "tagUrl": tag_url,
        }
    if not manifest:
        return {
            "ok": False,
            "reason": "invalid-manifest",
            "error": "远端更新清单格式无效或包含非法路径。",
            "layout": layout,
            "currentVersion": current_version,
            "latestVersion": latest_version,
            "latestTag": latest_tag,
            "repoUrl": repo_url,
            "tagUrl": tag_url,
        }
    if compare_semver(manifest["version"], latest_version) != 0:
        return {
            "ok": False,
            "reason": "invalid-manifest",
            "error": "远端更新清单版本与标签不一致。",
            "layout": layout,
            "currentVersion": current_version,
            "latestVersion": latest_version,
            "latestTag": latest_tag,
            "repoUrl": repo_url,
            "tagUrl": tag_url,
        }
    diff = plan_update(root, layout, manifest)
    return {
        "ok": True,
        "updatable": True,
        "layout": layout,
        "currentVersion": current_version,
        "installedBytes": installed_bytes,
        "latestVersion": latest_version,
        "latestTag": latest_tag,
        "hasUpdate": True,
        "notes": manifest["notes"],
        "generatedAt": manifest["generatedAt"],
        "diff": diff,
        "totalBytes": diff["totalBytes"],
        "planHash": plan_hash(root, layout, diff, manifest["files"]),
        "repoUrl": repo_url,
        "tagUrl": tag_url,
    }


def _atomic_write_bytes(abs_path, data):
    target = Path(abs_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=str(target.parent), prefix=".lds-upd-")
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        _shared().replace_with_retry(tmp_name, str(target))
    finally:
        if os.path.exists(tmp_name):
            try:
                os.unlink(tmp_name)
            except OSError:
                pass


def install_files(plugin_root, diff, writes, installed_manifest_obj, _write_fn=None):
    """Apply file deletions, writes, and manifest update transactionally with rollback."""
    root = Path(plugin_root)
    backup_dir = Path(tempfile.mkdtemp(prefix="lean-design-update-"))
    writer = _write_fn or _atomic_write_bytes
    saved = []
    keep_backup = False

    def _replace(rel, data):
        abs_path = safe_join(root, rel)
        before = _file_digest(abs_path)
        dst = backup_dir / Path(*rel.split("/"))
        if before is not None:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(abs_path, dst)
            if _file_digest(dst) != before:
                raise RuntimeError(f"备份不一致：{rel}")
        after = None if data is None else _sha256(data)
        if data is None:
            abs_path.unlink()
        else:
            writer(abs_path, data)
        saved.append((rel, abs_path, dst, before, after))
        if _file_digest(abs_path) != after:
            raise RuntimeError(f"写入校验失败：{rel}")

    try:
        for item in diff["deleted"]:
            _replace(item["path"], None)
        for rel, data in writes:
            _replace(rel, data)
        manifest_bytes = (json.dumps(installed_manifest_obj, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
        _replace(INSTALLED_MANIFEST, manifest_bytes)
        return {
            "ok": True,
            "applied": True,
            "added": len(diff["added"]),
            "updated": len(diff["updated"]),
            "deleted": len(diff["deleted"]),
            "keptLocal": len(diff["keptLocal"]),
            "restartRequired": True,
        }
    except Exception as exc:
        rollback_errors = []
        for rel, abs_path, dst, before, after in reversed(saved):
            try:
                if _file_digest(abs_path) != after:
                    raise RuntimeError("目标文件已另行修改")
                if before is None:
                    if abs_path.exists():
                        abs_path.unlink()
                else:
                    _atomic_write_bytes(abs_path, dst.read_bytes())
                if _file_digest(abs_path) != before:
                    raise RuntimeError("还原校验失败")
            except Exception as rb_exc:
                rollback_errors.append({"path": rel, "error": str(rb_exc)})
        keep_backup = bool(rollback_errors)
        msg = str(exc) + (f"。部分文件未还原，备份位于 {backup_dir}" if keep_backup else "")
        res = {
            "ok": False,
            "reason": "apply-failed",
            "rolledBack": not keep_backup,
            "error": msg,
        }
        if keep_backup:
            res["backupDir"] = str(backup_dir)
            res["rollbackErrors"] = rollback_errors
        return res
    finally:
        if not keep_backup:
            shutil.rmtree(backup_dir, ignore_errors=True)


def _stale_plan():
    return {
        "ok": False,
        "reason": "plan-stale",
        "error": "安装目录在预览后发生变更，请重新检查更新。",
    }


def apply_plugin_update(
    plugin_root=None,
    tag=None,
    expected_plan_hash=None,
    fetch_fn=None,
    repo=None,
    host_hint=None,
    _write_fn=None,
):
    root = Path(plugin_root) if plugin_root is not None else default_install_root()
    repo = repo or _default_repo()
    layout = detect_plugin_layout(root, host_hint=host_hint)
    current_version = read_installed_version(root, layout)
    if layout in ("source", "unknown"):
        return {
            "ok": False,
            "reason": "source-repo" if layout == "source" else "unknown-layout",
            "error": "当前正从源码仓库运行，请通过 Git 拉取更新。" if layout == "source" else "无法识别当前插件安装布局。",
            "layout": layout,
            "currentVersion": current_version,
        }
    if not isinstance(tag, str) or not TAG_RE.match(tag):
        return {
            "ok": False,
            "reason": "invalid-tag",
            "error": "无效的版本标签。",
            "layout": layout,
            "currentVersion": current_version,
        }
    if not _APPLY_LOCK.acquire(blocking=False):
        return {
            "ok": False,
            "reason": "busy",
            "error": "已有更新任务正在执行，请稍候。",
            "layout": layout,
            "currentVersion": current_version,
        }
    try:
        try:
            manifest = fetch_manifest(repo, tag, fetch_fn=fetch_fn)
        except (ValueError, UnicodeDecodeError, _FetchError) as exc:
            status = getattr(exc, "status", 0)
            return {
                "ok": False,
                "reason": "manifest-missing" if status == 404 else "network-error",
                "error": _format_network_error(exc, "manifest"),
                "layout": layout,
                "currentVersion": current_version,
            }
        if not manifest:
            return {
                "ok": False,
                "reason": "invalid-manifest",
                "error": "远端更新清单格式无效或包含非法路径。",
                "layout": layout,
                "currentVersion": current_version,
            }
        if compare_semver(manifest["version"], current_version) <= 0:
            return {
                "ok": False,
                "reason": "not-newer",
                "error": "目标版本不高于当前已安装版本。",
                "layout": layout,
                "currentVersion": current_version,
                "latestVersion": manifest["version"],
            }
        diff = plan_update(root, layout, manifest)
        preview = plan_hash(root, layout, diff, manifest["files"])
        if expected_plan_hash and preview != expected_plan_hash:
            return _stale_plan()

        manifest_bumps = _build_manifest_bump_writes(root, layout, manifest["version"])
        changes = len(diff["added"]) + len(diff["updated"]) + len(diff["deleted"]) + len(manifest_bumps)
        if not changes:
            return {
                "ok": True,
                "applied": False,
                "reason": "up-to-date",
                "layout": layout,
                "currentVersion": current_version,
                "latestVersion": manifest["version"],
                "version": manifest["version"],
                "added": 0,
                "updated": 0,
                "deleted": 0,
                "keptLocal": len(diff["keptLocal"]),
                "totalBytes": 0,
                "restartRequired": False,
            }
        try:
            writes = []
            for item in (*diff["added"], *diff["updated"]):
                url = _raw_file_url(repo, tag, manifest["root"], item["source"])
                raw, _ = _fetch_bytes(url, fetch_fn=fetch_fn)
                data = normalized_content(raw, item["path"])
                if _sha256(data) != item["sha256"]:
                    raise RuntimeError(f"文件 SHA-256 校验不匹配：{item['path']}")
                writes.append((item["path"], data))
            writes.extend(manifest_bumps)
            if plan_hash(root, layout, plan_update(root, layout, manifest), manifest["files"]) != preview:
                return _stale_plan()
            files_record = {}
            for source_rel, entry in _build_targets(layout, manifest).items():
                files_record[entry["target"]] = {
                    "source": source_rel,
                    "sha256": entry["meta"]["sha256"],
                    "size": entry["meta"]["size"],
                }
            if layout in PLUGIN_LAYOUTS and "README.md" in manifest["files"] and (root / "README.md").is_file():
                rm = manifest["files"]["README.md"]
                files_record["README.md"] = {"source": "README.md", "sha256": rm["sha256"], "size": rm["size"]}
            installed_obj = {
                "schemaVersion": 1,
                "version": manifest["version"],
                "tag": tag,
                "layout": layout,
                "updatedAt": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
                "files": files_record,
            }
            outcome = install_files(root, diff, writes, installed_obj, _write_fn=_write_fn)
            return {
                "layout": layout,
                "currentVersion": current_version,
                "latestVersion": manifest["version"],
                "version": manifest["version"],
                "tag": tag,
                "totalBytes": diff["totalBytes"],
                **outcome,
            }
        except Exception as exc:
            return {
                "ok": False,
                "reason": "apply-failed",
                "error": str(exc),
                "rolledBack": True,
                "layout": layout,
                "currentVersion": current_version,
            }
    finally:
        _APPLY_LOCK.release()


# --- HMAC one-time plan token service ---

def _sign_token(payload_b64):
    return hmac.new(_PLAN_SECRET, payload_b64.encode("ascii"), hashlib.sha256).hexdigest()[:32]


def _sweep_plans(now):
    expired = [tok for tok, rec in _PLANS.items() if not rec or rec["exp"] < now]
    for tok in expired:
        _PLANS.pop(tok, None)
    while len(_PLANS) >= MAX_PLANS:
        oldest = next(iter(_PLANS), None)
        if oldest is None:
            break
        _PLANS.pop(oldest, None)


def issue_token(plan_record, ttl_s=PLAN_TTL_S):
    now = time.time()
    with _PLANS_LOCK:
        _sweep_plans(now)
        payload = json.dumps({"n": os.urandom(8).hex(), "exp": now + ttl_s}, separators=(",", ":")).encode("ascii")
        b64 = base64.urlsafe_b64encode(payload).rstrip(b"=").decode("ascii")
        token = f"{b64}.{_sign_token(b64)}"
        _PLANS[token] = {**plan_record, "exp": now + ttl_s}
        return token


def consume_token(token):
    if not isinstance(token, str) or "." not in token:
        raise ValueError("无效的更新计划凭据")
    parts = token.split(".")
    if len(parts) != 2 or not parts[0] or not parts[1]:
        raise ValueError("无效的更新计划凭据")
    with _PLANS_LOCK:
        if token in _CONSUMED:
            raise ValueError("该更新计划已执行过，请重新检查更新")
        expected = _sign_token(parts[0])
        if not hmac.compare_digest(expected.encode("utf-8"), parts[1].encode("utf-8")):
            raise ValueError("更新计划凭据签名无效")
        rec = _PLANS.pop(token, None)
        if not rec or rec["exp"] < time.time():
            raise ValueError("更新计划已过期（10 分钟有效），请重新检查更新")
        _CONSUMED.append(token)
        if len(_CONSUMED) > MAX_CONSUMED:
            del _CONSUMED[: len(_CONSUMED) - MAX_CONSUMED]
        return rec


def prepare_plugin_update(plugin_root=None, host_info=None, fetch_fn=None, repo=None):
    effective_root = Path(plugin_root) if plugin_root is not None else default_install_root()
    host_hint = (host_info or {}).get("host") if isinstance(host_info, dict) else None
    checked_at = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    layout = detect_plugin_layout(effective_root, host_hint=host_hint)
    if layout == "unknown":
        return {
            "ok": False,
            "status": "check-failed",
            "channel": "stable",
            "mode": "incremental",
            "layout": layout,
            "checkedAt": checked_at,
            "message": "无法识别当前插件安装布局，无法执行原地更新。",
        }
    check = check_for_plugin_update(
        plugin_root=effective_root, fetch_fn=fetch_fn, repo=repo, host_hint=host_hint
    )
    if not check.get("ok"):
        return {
            "ok": False,
            "status": "check-failed",
            "channel": "stable",
            "mode": "incremental",
            "layout": layout,
            "currentVersion": check.get("currentVersion"),
            "latestVersion": check.get("latestVersion"),
            "latestTag": check.get("latestTag"),
            "repoUrl": check.get("repoUrl"),
            "tagUrl": check.get("tagUrl"),
            "checkedAt": checked_at,
            "message": check.get("error") or check.get("reason") or "检查更新失败，请稍后重试。",
        }
    if check.get("updatable") is False and check.get("reason") == "source-repo":
        return {
            "ok": True,
            "status": "up-to-date",
            "updatable": False,
            "reason": "source-repo",
            "layout": layout,
            "channel": "stable",
            "mode": "incremental",
            "modeLabel": MODE_LABEL,
            "currentVersion": check["currentVersion"],
            "installedBytes": check.get("installedBytes", 0),
            "counts": {"added": 0, "updated": 0, "deleted": 0, "keptLocal": 0, "totalBytes": 0},
            "filePreview": [],
            "planToken": None,
            "restartPolicy": "host-restart",
            "repoUrl": check.get("repoUrl"),
            "checkedAt": checked_at,
            "message": "当前正从源码仓库目录运行，请直接通过 Git 拉取更新。",
        }
    token = None
    if check.get("hasUpdate"):
        token = issue_token({
            "pluginRoot": str(effective_root),
            "tag": check["latestTag"],
            "expectedPlanHash": check["planHash"],
            "fetchFn": fetch_fn,
            "repo": repo,
            "hostHint": host_hint,
        })
    diff = check.get("diff") or {}
    counts = {
        "added": len(diff.get("added", ())),
        "updated": len(diff.get("updated", ())),
        "deleted": len(diff.get("deleted", ())),
        "keptLocal": len(diff.get("keptLocal", ())),
        "totalBytes": diff.get("totalBytes", 0),
    }
    preview = []
    for marker, key in (("+", "added"), ("~", "updated"), ("-", "deleted")):
        for item in diff.get(key, ()):
            preview.append({"type": marker, "path": item["path"], "size": item.get("size", 0)})
    return {
        "ok": True,
        "status": "update-available" if check.get("hasUpdate") else "up-to-date",
        "updatable": True,
        "layout": layout,
        "channel": "stable",
        "mode": "incremental",
        "modeLabel": MODE_LABEL,
        "currentVersion": check["currentVersion"],
        "installedBytes": check.get("installedBytes", 0),
        "latestVersion": check.get("latestVersion"),
        "latestTag": check.get("latestTag"),
        "generatedAt": check.get("generatedAt"),
        "notes": check.get("notes") or "",
        "counts": counts,
        "filePreview": preview[:MAX_PREVIEW_ITEMS],
        "planToken": token,
        "restartPolicy": "host-restart",
        "repoUrl": check.get("repoUrl"),
        "tagUrl": check.get("tagUrl"),
        "checkedAt": checked_at,
    }


def apply_prepared_update(token, host_info=None):
    try:
        rec = consume_token(token)
    except ValueError as exc:
        return {
            "ok": False,
            "reason": "invalid-token",
            "channel": "stable",
            "mode": "incremental",
            "message": str(exc),
        }
    result = apply_plugin_update(
        plugin_root=rec["pluginRoot"],
        tag=rec["tag"],
        expected_plan_hash=rec["expectedPlanHash"],
        fetch_fn=rec.get("fetchFn"),
        repo=rec.get("repo"),
        host_hint=rec.get("hostHint"),
    )
    if not result.get("ok"):
        return {
            **result,
            "channel": "stable",
            "mode": "incremental",
            "message": result.get("error") or result.get("reason") or "更新失败，请重新检查更新后再试。",
        }
    host_key = (host_info or {}).get("host") if isinstance(host_info, dict) else rec.get("hostHint")
    host_name = HOST_DISPLAY.get(host_key, "宿主平台")
    applied = result.get("applied") is not False
    return {
        "ok": True,
        "applied": applied,
        "channel": "stable",
        "mode": "incremental",
        "layout": result.get("layout"),
        "currentVersion": result.get("currentVersion"),
        "version": result.get("version") or result.get("latestVersion"),
        "latestVersion": result.get("latestVersion"),
        "counts": {
            "added": result.get("added", 0),
            "updated": result.get("updated", 0),
            "deleted": result.get("deleted", 0),
            "keptLocal": result.get("keptLocal", 0),
            "totalBytes": result.get("totalBytes", 0),
        },
        "restartPolicy": "host-restart" if result.get("restartRequired") else "panel-refresh-only",
        "hostName": host_name,
        "message": (
            f"代码文件已更新。个人设置与项目 MASTER.md 已完整保留；请重启 {host_name} 以加载新版后端服务。"
            if result.get("restartRequired")
            else "当前代码已是最新，无需重启。"
        ),
    }
