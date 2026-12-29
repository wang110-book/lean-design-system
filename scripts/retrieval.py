"""Small-catalog retrieval worker for the wrapper. No persistent index or models.

Use upstream for identities, redirects, calibrated lexical candidates and
formatting. Rank structured fields locally, without changing vendored code.
"""
from collections import Counter
from contextlib import redirect_stdout
import csv
import json
from math import log
from pathlib import Path
import re
import sys
import unicodedata
from functools import lru_cache


# Positive evidence only. Do not turn examples of mistakes into recommendations.
FIELDS = {
    "product": {"Product Type": 3, "Keywords": 2, "Key Considerations": .75,
                "Primary Style Recommendation": .35},
    "chart": {"Data Type": 3, "Best Chart Type": 2.5, "Keywords": 2,
              "When to Use": 1, "Secondary Options": .4},
    "ux": {"Issue": 3, "Description": 1.4, "Do": 1, "Category": .8, "Platform": .25},
    "style": {"Style Category": 3, "Aliases": 2, "Keywords": 1.5, "Best For": 1,
              "AI Prompt Keywords": .4},
    "color": {"Product Type": 3, "Notes": 1},
    "typography": {"Font Pairing Name": 3, "Heading Font": 2, "Body Font": 2,
                   "Mood/Style Keywords": 1.5, "Best For": 1},
    "landing": {"Pattern Name": 3, "Aliases": 2, "Keywords": 1.5,
                "Section Order": 1, "Conversion Optimization": .5},
}

BOILERPLATE = {
    "product": {"record", "table", "row", "entry", "system", "platform", "app",
                "tool", "web", "mobile", "software", "product", "page", "site",
                "online", "service"},
    "chart": {"chart", "graph", "data", "plot", "visual", "show", "display",
              "type", "accessible"},
    "ux": {"ux", "ui", "user", "web", "app", "page", "screen", "design",
           "interface", "guideline", "issue"},
}

UNIT_ALIASES = {
    "axes": "axis",
    "data point": "point",
    "data points": "point",
    "points": "point",
    **dict.fromkeys(("observation", "observations", "reading", "readings", "sample", "samples"), "point"),
    "kpis": "kpi",
    "bars": "bar",
    "cells": "cell",
    "nodes": "node",
    "levels": "level",
    "stages": "stage",
    "categories": "category",
    "series": "series",
    "items": "item",
    "pairs": "pair",
    "source target pairs": "pair",
}


def _stem(word):
    if len(word) <= 3 or not word.isascii() or not word.isalpha():
        return word
    w = word
    if len(w) > 4 and w.endswith("ies"):
        w = w[:-3] + "y"
    elif len(w) > 4 and w.endswith(("ches", "shes", "xes", "zes")):
        w = w[:-2]
    elif len(w) >= 4 and w.endswith("s") and not w.endswith(("ss", "us", "is", "os", "as")):
        w = w[:-1]
    if len(w) >= 8 and w.endswith("ation"):
        w = w[:-5]
    elif len(w) >= 8 and w.endswith("ating"):
        w = w[:-5]
    elif len(w) >= 7 and w.endswith("ated"):
        w = w[:-4]
    elif len(w) >= 7 and w.endswith("ate"):
        w = w[:-3]
    elif len(w) >= 7 and w.endswith(("ism", "ist")):
        w = w[:-3]
    elif len(w) >= 7 and w.endswith("ing"):
        base = w[:-3]
        if len(base) >= 4 and base[-1] == base[-2] and base[-1] not in "lsz":
            base = base[:-1]
        w = base
    elif len(w) >= 6 and w.endswith("ed") and not w.endswith("eed"):
        base = w[:-2]
        if len(base) >= 4 and base[-1] == base[-2] and base[-1] not in "lsz":
            base = base[:-1]
        w = base
    elif len(w) >= 8 and w.endswith("al") and not w.endswith(("ual", "ial")):
        w = w[:-2]
    if len(w) >= 6 and w.endswith("e") and not w.endswith(("ee", "ie", "ye")):
        w = w[:-1]
    return w


def _make_tokenizer(base):
    return lambda text: [_stem(t) for t in base(text)]


def _norm_unit(text):
    u = _plain(text)
    if u in UNIT_ALIASES:
        return UNIT_ALIASES[u]
    words = u.split()
    return _stem(words[-1]) if words else ""


def field_scores(rows, fields, terms, tokenize, domain=None):
    """BM25F: length-normalize per field, saturate once, count df per document.

    Only keep statistics for the requested terms. Also return a title/keyword
    ranking, concise title signatures for MMR diversity, and matched evidence.
    """
    n = len(rows)
    lengths = Counter()
    freq = Counter()
    records = []
    labels, signatures, evidence = [], [], []
    title = next(iter(fields))
    boiler = BOILERPLATE.get(domain, set())
    for row in rows:
        matches = {}
        label = set()
        seen = set()
        sig = set()
        for key, weight in fields.items():
            words = tokenize(row.get(key) or "")
            if weight >= 2:
                label.update(words)
            if key == title:
                sig = {w for w in words if w not in boiler} or set(words)
            lengths[key] += len(words)
            counts = Counter(t for t in words if t in terms)
            if counts:
                matches[key] = (len(words), counts)
                seen.update(counts)
        freq.update(seen)
        evidence.append(seen)
        records.append(matches)
        labels.append(label)
        signatures.append(sig)
    idf = {t: log((n + 1) / (df + .5)) for t, df in freq.items()}
    full, focus = {}, {}
    for i, matches in enumerate(records):
        if not matches:
            continue
        tf = Counter()
        for key, (size, counts) in matches.items():
            factor = fields[key] / (.4 + .6 * size * n / max(lengths[key], 1))
            for term, count in counts.items():
                tf[term] += factor * count
        full[i] = sum(idf[t] * v * 2.2 / (1.2 + v) for t, v in tf.items())
        hits = [t for t in tf if t in labels[i]]
        if hits:
            focus[i] = sum(idf[t] for t in hits)
    return full, focus, labels, signatures, evidence


def ordered(scores):
    return sorted(scores, key=lambda i: (-scores[i], i))


def fuse(lists, depth=20):
    """Weighted reciprocal rank fusion; scores from different lanes need no scaling."""
    total = Counter()
    for weight, ranking in lists:
        for rank, i in enumerate(ranking[:depth], 1):
            total[i] += weight / (10 + rank)
    return total


def diversify(scores, signatures, limit, ref=None):
    """Preserve rank one. Penalize redundant alternatives, never reward weak hits."""
    pool = ordered(scores)
    if not pool:
        return []
    selected = [pool.pop(0)]
    denom = max(ref or scores[selected[0]], 1e-6)
    while pool and len(selected) < limit:
        def gain(i):
            rel = min(1.0, scores[i] / denom)
            overlap = 0.0
            if signatures[i]:
                overlap = max(
                    (len(signatures[i] & signatures[j]) /
                     max(1, min(len(signatures[i]), len(signatures[j])))
                     if signatures[j] else 0.0)
                    for j in selected
                )
            return rel, rel - .30 * overlap

        candidates = []
        for i in pool:
            rel, g = gain(i)
            if rel >= .22:
                candidates.append((g, i))
        if not candidates:
            break
        best_gain, pick = max(candidates, key=lambda item: (item[0], scores[item[1]], -item[1]))
        if best_gain < .15:
            break
        selected.append(pick)
        pool.remove(pick)
    return selected


def _plain(text):
    return " ".join(re.findall(r"\w+", text.casefold()))


# Match the same count vocabulary on both sides of the catalog contract.
# Multi-word nouns must precede their suffixes (e.g. source-target pairs).
_UNIT_RE = (r"(?:source[- ]target\s+pairs?|(?:data\s+)?points?|observations?|"
            r"readings?|samples?|categor(?:y|ies)|series|items?|pairs?|levels?|"
            r"stages?|axes|cells?|bars?|nodes?|kpis?)")
_ZH_UNITS = {
    "数据点": "point", "观测点": "point", "采样点": "point", "样本点": "point",
    "类别": "category", "分类": "category", "系列": "series", "曲线": "series",
    "时间序列": "series", "节点": "node", "层级": "level", "层": "level",
    "阶段": "stage", "单元格": "cell", "样本": "point",
}
_COMPARISONS = {
    "<=": r"<=|≤|(?:no|not) more than|at most|up to|不超过|不多于|不大于|至多|最多",
    ">=": r">=|≥|(?:no|not) (?:fewer|less) than|at least|不少于|不低于|至少|最少",
    ">": r">|more than|over|above|超过|大于|多于",
    "<": r"<|fewer than|less than|under|below|小于|少于|低于",
}
_COMPARE = re.compile(r"(?<![a-z])(?:" + "|".join(
    f"(?P<op{i}>{pattern})" for i, pattern in enumerate(_COMPARISONS.values())
) + r")\s*$")
# Bounded modifiers must not jump over a conjunction, a different count,
# a clause boundary or an already recognized unit.
_COUNT = re.compile(
    rf"(?<![a-z0-9.])(?P<n>\d{{1,9}})\s*"
    rf"(?:(?:(?!(?:and|or|of|with|per|for|to|{_UNIT_RE})\b)[a-z]+(?:-[a-z]+)*\s+){{0,3}}"
    rf"(?P<en>{_UNIT_RE})\b|[个条组类对]?(?:(?![和及或])[\u4e00-\u9fff]){{0,7}}?"
    rf"(?P<zh>{'|'.join(_ZH_UNITS)}))")
_REVERSED_COUNT = re.compile(rf"\b({_UNIT_RE})\s*([<>])\s*(\d+)")


def _query_quantities(text):
    low = " ".join(unicodedata.normalize("NFKC", text).casefold().split())
    found = []
    for m in _COUNT.finditer(low):
        comp = _COMPARE.search(low[max(0, m.start()-32):m.start()])
        op = tuple(_COMPARISONS)[comp.lastindex-1] if comp else "="
        unit = _ZH_UNITS[m["zh"]] if m["zh"] else _norm_unit(m["en"])
        found.append((op, int(m["n"]), unit))
    return found


@lru_cache(maxsize=128)
def _numeric_constraints(not_use):
    constraints = []
    for clause in not_use.split(";"):
        text = clause.split("(")[0].casefold()
        constraints.extend(c for c in _query_quantities(text) if c[0] != "=")
        constraints.extend((op, int(n), _norm_unit(unit))
                           for unit, op, n in _REVERSED_COUNT.findall(text))
    return tuple(constraints)


def _excluded_count(query, exclusion):
    # Reject only when the whole integer range requested falls inside
    # an excluded range. An upper bound is not an exact observation.
    op, n, unit = query
    cmp, limit, catalog_unit = exclusion
    if unit != catalog_unit:
        return False
    lower = n + (op == ">") if op in (">", ">=", "=") else None
    upper = n - (op == "<") if op in ("<", "<=", "=") else None
    if cmp in (">", ">="):
        return lower is not None and lower >= limit + (cmp == ">")
    return upper is not None and upper <= limit - (cmp == "<")


def _interval_layout(text, raw):
    """Distinguish durations on lanes from timestamps sampled at intervals."""
    if re.search(r"\b(?:gantt|timetable|overlapping (?:tasks?|intervals?|events?|schedules?|shifts?)|"
                 r"(?:task|event|shift|resource)\s+(?:duration|intervals?|timetable|schedule))\b", text):
        return True
    if re.search(r"\bstart\b.{0,60}\b(?:end|finish)\b.{0,30}\b(?:time|times|lanes)\b", text):
        return True
    if re.search(r"甘特|并行.{0,10}时段|开始.{0,12}结束时间|重叠.{0,8}时段", raw):
        return True
    if not re.search(r"\btime intervals?\b", text):
        return False
    return bool(re.search(r"\b(?:lanes?|overlap\w*|durations?|concurrent|parallel)\b", text)
                or not re.search(r"\b(?:sampl\w*|trend|readings?|observations?|frequency|"
                                 r"measure\w*|line chart|time series|over time)\b", text))


# Data requirements apply to *every* alternative, including semantic hits.
# A count or the word "chart" alone does not imply a distribution, spatial
# coordinates, a forecast, etc. Only use the row's structural category.
_DATA_EVIDENCE = {
    "Distribution / Statistical": r"box plot|boxplot|whisker|quartile|median|distribution|percentile|outlier|箱线|分布|分位",
    "Correlation / Distribution": r"scatter|correlat|bubble|two (?:numeric )?variables|x [a-z ]?y|散点|相关性|气泡",
    "3D Spatial Data": r"\b3d\b|three dimensional|surface plot|xyz|三维|曲面",
    "Time-Series Forecast": r"forecast|predict|confidence (?:band|interval)|uncertaint|projection|预测|置信",
    "Real-Time Streaming": r"real time|live (?:data|feed|metric)|streaming|continuous feed|实时|数据流",
    "Anomaly Detection": r"anomal|outlier|spike|unusual|highlight|异常|离群",
    "Geographic Data": r"geograph|choropleth|region|map\b|countr|territor|boundar|地理|地图|区域",
    "Hierarchical / Nested Data": r"hierarch|nested|tree ?map|parent.child|层级|树图|嵌套",
    "Hierarchical Proportional": r"hierarch|nested|sunburst|parent.child|层级|旭日|嵌套",
    "Relationship / Connection Data": r"network|relationship|connected|connections|nodes?|edges?|网络|节点|关系",
    "Multi-Variable Comparison": r"radar|spider|multivar|multiple (?:variables|dimensions|metrics)|axes|雷达|多维",
    "Stock / Trading OHLC": r"ohlc|candlestick|trading|stock price|k线|蜡烛图",
    "Cumulative Changes": r"cumulative|waterfall|additive|running total|contributions?|increment|累计|瀑布",
    "Sentiment / Emotion": r"sentiment|emotion|word cloud|情感|情绪|词云",
    "Process Mining": r"process mining|process map|event log|rework|流程挖掘|事件日志",
    "Root Cause Analysis": r"causal|root cause|decomposition|归因|根因|分解树",
    "Funnel / Flow": r"funnel|conversion|sequential|drop.off|attrition|stages|漏斗|转化|流失",
    "Flow / Process Data": r"sankey|flow|source|destination|transition|流向|流量|桑基",
    "Heatmap / Intensity": r"heat ?map|intensity|matrix|density|grid|热力|矩阵|密度",
    "Performance vs Target": r"target|goal|gauge|benchmark|quota|目标|仪表|达成",
    "Performance vs Target (Compact)": r"target|goal|bullet|benchmark|quota|目标|子弹图",
    "Trend Over Time": r"trend|over time|time series|line chart|chronolog|timeline|historical|趋势|折线|时间序列",
    "Compare Categories": r"categor|compar|rank|groups?|bar chart|column chart|对比|比较|分类|类别|柱状|条形",
    "Part-to-Whole": r"proportion|percentage|parts? (?:to|of)|share|slices?|pie chart|donut|占比|饼图|比例",
    "Proportional / Percentage": r"proportion|percentage|parts? (?:to|of)|share|waffle|占比|百分比|比例",
}


def _positive_evidence(text):
    # Excluded structures cannot justify a fallback chart. Limit the scope
    # to a noun or a coordinated list, preserving the rest of the request.
    return re.sub(r"\b(?:no|without|excluding|not)\s+(?!(?:more|less|fewer)\s+than\b)"
                  r"(?:an?\s+)?[a-z-]+(?:\s+(?:or|and|nor)\s+[a-z-]+)*\b",
                  " ", text.casefold())


def _veto(query, row, raw=None):
    """Match explicit numeric and contextual exclusions conservatively."""
    not_use_raw = row.get("When NOT to Use", "")
    not_use = not_use_raw.casefold()
    source = (raw or query).casefold()
    kind = row.get("Data Type", "")
    required = _DATA_EVIDENCE.get(kind)
    evidence = _plain(_positive_evidence(source) + " " + _positive_evidence(query))
    if required and not re.search(required, evidence) and _plain(kind) not in evidence:
        return True

    constraints = _numeric_constraints(not_use_raw)
    if constraints and any(_excluded_count(q, c) for q in _query_quantities(source)
                           for c in constraints):
        return True

    no_time = bool(re.search(
        r"\b(?:no|without|non[- ]?)\s*(?:a\s+)?time(?:\s+(?:dimension|axis|series))?\b|\bnon[- ]?temporal\b",
        source,
    ))
    has_time = (not no_time) and bool(re.search(
        r"\b(?:over time|time[- ]?series|time axis|time dimension|historical trend)\b",
        source,
    ))
    if (no_time or re.search("无时间维度|没有时间轴", source)) and (
            "no time dimension" in not_use or kind in ("Time-Series Forecast", "Real-Time Streaming", "Anomaly Detection")):
        return True
    if has_time and "data has time dimension" in not_use:
        return True
    if re.search(r"\b(?:proportions?|proportional|percentages?|part[- ]?to[- ]?whole|share of)\b|占比|百分比", evidence):
        if "showing proportions" in not_use:
            return True
    if re.search(r"\b(?:precise|exact)\s+(?:values?|numbers?|comparison|readings?|counts?)\b", source):
        if any(p in not_use for p in ("precise values", "exact values", "precise comparison", "precise connection counts")):
            return True
    if re.search(r"\bmobile[- ]?(?:first|primary|only)\b", source) and "mobile" in not_use:
        return True
    if re.search(r"\b(?:accessibility[- ]?(?:first|required)|screen[- ]?reader|colorblind)\b", source):
        if any(p in not_use for p in ("accessibility-first", "accessibility-required", "screen-reader", "colorblind")):
            return True
    if re.search(r"\bcategorical\s+variables?\b", source) and "variables are categorical" in not_use:
        return True
    if re.search(r"\b(?:loops?|cyclic)\b", source) and "form loops" in not_use:
        return True
    if re.search(r"\b(?:non[- ]?additive|not additive)\b", source) and "not additive" in not_use:
        return True

    for clause in not_use_raw.split(";"):
        if re.search(r"[<>]", clause):
            continue  # _plain would discard the sign and conflate equality.
        exclusion = _plain(clause.split("(")[0])
        exclusion = re.sub(r"\s+exists$", "", exclusion)
        if len(exclusion.split()) >= 2 and f" {exclusion} " in f" {query} ":
            return True
    return False


def _chart_query(query):
    # A negative time or count constraint should not retrieve charts via 'time' or unit nouns.
    query = re.sub(
        r"\b(?:no|without|non[- ]?)\s*(?:a\s+)?time(?:\s+(?:dimension|axis|series))?(?:\s+exists)?\b",
        " ",
        query,
    )
    query = re.sub(r"\bnon[- ]?temporal\b", " ", query)
    return re.sub(
        rf"\b(?:more|fewer|less)\s+than\s+\d+\s+{_UNIT_RE}\b",
        " ",
        query,
    )


def _style_allowed(row, positive, negative):
    if row.get("Style ID") in negative:
        return False
    if "gradient" in negative:
        ident = (row.get("Style ID", "") + " " + row.get("Style Category", "")).casefold()
        if "gradient" in ident or "aurora" in ident:
            return False
    for mode, opposite in (("light", "dark"), ("dark", "light")):
        if (mode in positive or opposite in negative) and row.get(mode.title() + " Mode ✓") == "not-recommended":
            return False
    return True


def _purpose(rows, raw, tokenize):
    """A known task is independent evidence, including on low lexical coverage."""
    import recommend
    positive, _, _ = recommend._intent(raw)
    route = recommend.task(positive)
    # Only workflow seeds that actually describe the product type qualify.
    # A generic default like 'productivity tool' is never industry evidence.
    if route not in ("schedule", "booking", "chat", "docs", "checkout", "commerce"):
        return {}
    intent = set(tokenize(recommend.WORKFLOWS[route][0])) - {"app", "tool", "system"}
    if not intent:
        return {}
    return {i: 1 for i, row in enumerate(rows)
            if intent <= set(tokenize(row.get("Product Type", "")))}


def rank(core, query, domain, limit, raw=None, *, semantic=False, rerank=False):
    # Query the unmodified upstream API first. Exact aliases and redirects
    # must retain their original semantics, including empty exact hex matches.
    original = core.search(query, domain, 20, diagnostics=True)
    diag = original.pop("diagnostics", {})
    domain = original.get("domain")
    positive, negative = set(), set()
    if domain == "style":
        import recommend
        positive, negative = recommend.features(raw or query)
        negative = recommend.expand_exclusions(negative)

    def finish(items):
        if domain == "style":
            items = [row for row in items if _style_allowed(row, positive, negative)]
        original.update(results=items[:limit], count=min(limit, len(items)))
        if original["count"]:
            original.pop("suggestions", None)
        return original

    excluded_identity = (domain == "style" and diag.get("reason") == "exact-identity"
                         and any(not _style_allowed(row, positive, negative)
                                 for row in original.get("results", [])))
    if ("error" in original or domain not in FIELDS or not excluded_identity and
            diag.get("reason") not in ("matched", "low-confidence")):
        return finish(original.get("results", []))
    cfg = core.CSV_CONFIG[domain]
    rows = core._load_csv(core.DATA_DIR / cfg["file"])
    if domain == "style":
        rows = [row for row in rows if row.get("Status", "active") == "active"
                and _style_allowed(row, positive, negative)]
    fields = FIELDS[domain]
    title = next(iter(fields))
    normalized = _plain(query)
    filtered = (diag.get("search_query") or query).casefold()
    stripped = False
    if domain == "style" and negative:
        import recommend
        vocab = recommend.vocabulary()
        for key in sorted(negative):
            pattern = vocab.get(key)
            if pattern:
                updated = pattern.sub(" ", filtered)
                if updated != filtered:
                    stripped = True
                    filtered = updated
    if domain == "chart":
        filtered = _chart_query(filtered)
        # Do not substitute a trend line for an unsupported interval layout.
        if _interval_layout(normalized, raw or query):
            rows = [
                r for r in rows
                if re.search(
                    r"\b(?:gantt|timetable|overlapping|interval bar)\b",
                    " ".join(r.get(k, "") for k in ("Data Type", "Best Chart Type", "Keywords")),
                    re.I,
                )
            ]
    tokenizer = _make_tokenizer(core.BM25().tokenize)
    terms = set(tokenizer(filtered))
    if not terms or not rows:
        return finish([])
    full, focus, labels, signatures, evidence = field_scores(rows, fields, terms, tokenizer, domain=domain)
    lanes = [(1., ordered(full)), (.7, ordered(focus))]
    # Legacy search includes negative fields for charts and polluted style lanes. Never mix them back in.
    if domain != "chart" and not stripped:
        keys = list(dict.fromkeys(r.get(title) for r in original["results"]))
        positions = {row.get(title): i for i, row in enumerate(rows)}
        lanes.append((.45, [positions[k] for k in keys if k in positions]))
    purpose = _purpose(rows, raw or query, tokenizer) if domain == "product" else {}
    if purpose:
        lanes.append((1., ordered(purpose)))
    sem_scores = {}
    sem_mod = None
    if semantic or rerank:
        import semantic as sem_mod
        sem_hits, sem_info = sem_mod.semantic_rank(rows, fields, filtered, raw=raw or query, domain=domain, top_k=20)
        # Only count actual model output. A lexical fallback can produce
        # the same winner, and an embedding cache says nothing about reranking.
        stages = original["semantic_stages"] = {}
        if sem_info.get("available") and sem_hits:
            stages["embedding"] = len(sem_hits)
        if sem_hits and sem_hits[0][1] >= 0.48:
            floor = max(0.45, sem_hits[0][1] - 0.16)
            sem_top = [idx for idx, s in sem_hits if s >= floor]
            sem_scores = dict(sem_hits)
            if sem_top:
                lanes.append((0.85, sem_top))
        elif not sem_info.get("available"):
            original["semantic_note"] = sem_info.get("reason", "semantic retrieval unavailable")
    scores = fuse(lanes)
    best_field = max(full.values(), default=0)
    boiler = BOILERPLATE.get(domain, set())
    non_boiler_query = bool(terms - boiler)
    for i in list(scores):
        row = rows[i]
        identity = _plain(row.get(title, ""))
        direct = bool(identity and identity == normalized)
        hits = terms & labels[i]
        sem_strong = sem_scores.get(i, 0.0) >= 0.62
        weak = diag.get("abstained") and len(hits) < 2 and not sem_strong
        if boiler and evidence[i] <= boiler and non_boiler_query and not sem_strong:
            weak = True
        if domain == "chart" and full.get(i, 0) < 0.8 and not sem_strong:
            weak = True
        if ((weak or (not full.get(i) and not sem_strong)) and not direct and i not in purpose
                or domain == "chart" and _veto(normalized, row, raw=raw or query)):
            del scores[i]
            continue
        # Rank fusion discards score gaps. Restore a bounded relevance signal
        # before MMR so a single incidental match cannot dominate alternatives.
        strength = full.get(i, 0) / max(best_field, .001)
        if sem_strong and strength < sem_scores[i]:
            strength = min(1.0, sem_scores[i])
        scores[i] *= .35 + .65 * strength
    if not scores:
        return finish([])
    base_best = max(scores.values(), default=1.0)
    direct_ids = set()
    for i in list(scores):
        row = rows[i]
        identity = _plain(row.get(title, ""))
        direct = bool(identity and identity == normalized)
        if direct:
            direct_ids.add(i)
            scores[i] += base_best * 0.80
        elif i in purpose:
            scores[i] += base_best * 0.45
        elif identity and f" {identity} " in f" {normalized} ":
            scores[i] *= 1.20
        elif domain in ("style", "landing"):
            for alias in row.get("Aliases", "").split("|"):
                alias_terms = set(tokenizer(alias.split("(")[0]))
                if alias_terms and alias_terms <= terms:
                    scores[i] += base_best * 0.25
                    break
    if rerank and len(scores) > 1 and sem_mod is not None:
        top_ids = ordered(scores)[:10]
        docs = [(i, sem_mod._row_text(rows[i], fields)) for i in top_ids]
        ce_scores, ce_info = sem_mod.rerank_candidates(filtered, docs)
        if ce_scores:
            stages["rerank"] = len(ce_scores)
            s_max = max(scores[i] for i in top_ids) or 1.0
            for i in top_ids:
                if i in direct_ids or i not in ce_scores:
                    continue
                stage1_norm = scores[i] / s_max
                scores[i] = (0.55 * stage1_norm + 0.45 * ce_scores[i]) * s_max
        elif not ce_info.get("available"):
            original["semantic_note"] = ce_info.get("reason", "cross-encoder unavailable")
    winners = diversify(scores, signatures, limit, ref=base_best)
    return finish([{k: rows[i][k] for k in cfg["output_cols"] if k in rows[i]}
                   for i in winners])


def main():
    # Isolated stdlib worker, with only our package and its vendored modules.
    here = Path(__file__).resolve().parent
    sys.path[:0] = [str(here), str(here.parent / "upstream/ui-ux-pro-max/scripts")]
    import core
    from search import format_output
    args = json.load(sys.stdin)
    positional = (core, args["query"], args.get("domain"), args["limit"], args.get("raw"))
    if args.get("semantic") or args.get("rerank"):
        # Some third-party imports print diagnostics even on a caught ImportError.
        # stdout is the caller's data channel. Discard partial model rankings
        # after an exception, including malformed vectors and cache mismatch.
        try:
            with redirect_stdout(sys.stderr):
                result = rank(*positional, semantic=True, rerank=bool(args.get("rerank")))
        except Exception as exc:
            result = rank(*positional)
            result["semantic_note"] = f"semantic worker failed ({type(exc).__name__}), using lexical search"
    else:
        result = rank(*positional)
    sem_note = result.get("semantic_note")
    if sem_note:
        print(f"semantic note: {sem_note}", file=sys.stderr)
    if "error" in result:
        print(result["error"], file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2) if args["json"] else format_output(result))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, csv.Error) as exc:
        print(f"Search unavailable: {exc}", file=sys.stderr)
        sys.exit(2)
