"""Optional offline semantic retrieval & cross-encoder reranking helper.

Never imported by default ``python -I -S`` execution. Invoked only when the
user explicitly opts in via ``--semantic``, ``--rerank``, or
``DESIGN_SEMANTIC=1``. Models are loaded strictly from local cache with
``local_files_only=True`` so offline runs never hang or touch the network.
"""
import hashlib
import json
import math
import os
from pathlib import Path
import tempfile

BIENCODER_CANDIDATES = (
    "intfloat/multilingual-e5-small",
    "BAAI/bge-small-en-v1.5",
)
RERANKER_CANDIDATES = (
    "cross-encoder/ms-marco-MiniLM-L-6-v2",
)


def _load_shared():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "_shared", str(Path(__file__).with_name("_shared.py")))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _hf_hub_dir():
    env = os.environ.get("HF_HUB_CACHE") or os.environ.get("HUGGINGFACE_HUB_CACHE")
    if env:
        return Path(env)
    hf_home = os.environ.get("HF_HOME")
    if hf_home:
        return Path(hf_home) / "hub"
    return Path.home() / ".cache" / "huggingface" / "hub"


def _local_model_available(model_id):
    p = Path(model_id)
    if p.is_dir():
        return True
    if "/" not in model_id:
        return False
    repo_dir = _hf_hub_dir() / ("models--" + model_id.replace("/", "--")) / "snapshots"
    if not repo_dir.is_dir():
        return False
    try:
        return any(child.is_dir() for child in repo_dir.iterdir())
    except OSError:
        return False


def _pick_model(env_var, defaults):
    custom = os.environ.get(env_var, "").strip()
    candidates = ([custom] if custom else []) + list(defaults)
    for model_id in candidates:
        if _local_model_available(model_id):
            return model_id
    return None


def _row_text(row, fields):
    return " | ".join(f"{k}: {row.get(k, '').strip()}" for k in fields if (row.get(k) or "").strip())


def _is_multilingual(model_id):
    low = model_id.lower()
    return "multilingual" in low or "xlm" in low or "m3" in low


def _format_docs(texts, model_id):
    if "e5" in model_id.lower():
        return ["passage: " + t for t in texts]
    return texts


def _format_query(query, raw, model_id):
    low = model_id.lower()
    chosen = (raw or query) if _is_multilingual(model_id) else query
    if "e5" in low:
        return "query: " + chosen
    if "bge" in low:
        return "Represent this sentence for searching relevant passages: " + chosen
    return chosen


def semantic_rank(rows, fields, query, raw=None, domain=None, top_k=20):
    """Return ([(row_idx, cosine_score), ...], info_dict) using local cache only."""
    model_id = _pick_model("DESIGN_SEMANTIC_MODEL", BIENCODER_CANDIDATES)
    if not model_id:
        return [], {"available": False, "reason": "no local semantic embedding model found in HuggingFace cache"}
    try:
        import numpy as np
        from sentence_transformers import SentenceTransformer
    except ImportError:
        return [], {"available": False, "reason": "semantic extras not installed (sentence_transformers/numpy)"}

    texts = [_row_text(row, fields) for row in rows]
    if not texts:
        return [], {"available": True, "model": model_id, "cached": False}

    _shared = _load_shared()
    cache_dir = _shared.user_cache_dir() / "semantic-v1"
    digest = hashlib.sha256(
        (model_id + "\0" + str(domain or "") + "\0" + json.dumps(texts, ensure_ascii=False)).encode("utf-8")
    ).hexdigest()[:16]
    cache_path = cache_dir / f"{digest}.npy"

    try:
        model = SentenceTransformer(model_id, local_files_only=True)
    except Exception as exc:
        return [], {"available": False, "reason": f"failed to load local model {model_id}: {exc}"}

    q_text = _format_query(query, raw, model_id)
    q_emb = np.asarray(model.encode([q_text], normalize_embeddings=True, show_progress_bar=False), dtype=np.float32)[0]
    cached = False
    embs = None
    if cache_path.is_file():
        try:
            loaded = np.load(str(cache_path))
            if loaded.shape == (len(texts), q_emb.size) and np.isfinite(loaded).all():
                embs = loaded
                cached = True
        except Exception:
            embs = None

    if embs is None:
        passages = _format_docs(texts, model_id)
        embs = np.asarray(model.encode(passages, normalize_embeddings=True, show_progress_bar=False), dtype=np.float32)
        try:
            cache_dir.mkdir(parents=True, exist_ok=True)
            fd, tmp_name = tempfile.mkstemp(dir=str(cache_dir), prefix=".emb-", suffix=".npy")
            os.close(fd)
            try:
                np.save(tmp_name, embs)
                _shared.replace_with_retry(tmp_name, str(cache_path))
            except BaseException:
                try:
                    os.unlink(tmp_name)
                except OSError:
                    pass
                raise
        except OSError:
            pass

    sims = embs @ q_emb
    order = np.argsort(-sims)[:top_k]
    ranked = [(int(idx), float(sims[idx])) for idx in order]
    return ranked, {"available": True, "model": model_id, "cached": cached, "cache_path": str(cache_path)}


def _sigmoid(x):
    if x >= 0:
        z = math.exp(-min(x, 60.0))
        return 1.0 / (1.0 + z)
    z = math.exp(max(x, -60.0))
    return z / (1.0 + z)


def rerank_candidates(query, docs):
    """Score [(row_idx, text), ...] with a local CrossEncoder. Returns ({idx: score}, info)."""
    if not docs:
        return {}, {"available": False, "reason": "no candidates"}
    model_id = _pick_model("DESIGN_RERANK_MODEL", RERANKER_CANDIDATES)
    if not model_id:
        return {}, {"available": False, "reason": "no local cross-encoder model found in HuggingFace cache"}
    try:
        from sentence_transformers import CrossEncoder
    except ImportError:
        return {}, {"available": False, "reason": "semantic extras not installed (sentence_transformers)"}

    try:
        model = CrossEncoder(model_id, local_files_only=True)
        pairs = [(query, text) for _, text in docs]
        raw_scores = model.predict(pairs, show_progress_bar=False)
    except Exception as exc:
        return {}, {"available": False, "reason": f"cross-encoder failed for {model_id}: {exc}"}

    scored = {idx: _sigmoid(float(s)) for (idx, _), s in zip(docs, raw_scores)}
    return scored, {"available": True, "model": model_id}
