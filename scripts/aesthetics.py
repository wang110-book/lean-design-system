"""Computational visual aesthetics & anti-slop advisories (non-blocking).

Combines fast Pillow-based visual metrics inspired by Aalto Interface Metrics
(AIM) with DOM-level anti-slop critique inspired by Impeccable. Every output
is advisory only and must never flip hard compliance exit status.
"""
from collections import Counter
import colorsys


def _lum(rgb):
    r, g, b = rgb
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def analyze_image(image):
    """Compute fast, deterministic AIM-style visual metrics on an RGB Pillow Image."""
    from PIL import Image, ImageFilter

    rgb = image if image.mode == "RGB" else image.convert("RGB")
    if rgb.width > 480:
        height = max(1, round(rgb.height * 480 / rgb.width))
        sample = rgb.resize((480, height), Image.Resampling.BILINEAR)
    else:
        sample = rgb
    w, h = sample.size
    total = max(1, w * h)

    # Edge density: fraction of high-gradient pixels after a 3x3 edge kernel.
    edges = sample.convert("L").filter(ImageFilter.FIND_EDGES)
    edge_data = edges.tobytes()
    edge_count = sum(1 for v in edge_data if v > 28)
    edge_density = round(edge_count / total, 3)

    # Dominant background bucket via 4-bit quantization.
    pixels = sample.tobytes()
    buckets = Counter()
    for i in range(0, len(pixels), 3):
        buckets[(pixels[i] >> 4, pixels[i + 1] >> 4, pixels[i + 2] >> 4)] += 1
    dom_bucket = buckets.most_common(1)[0][0]
    bg_rgb = tuple((c << 4) + 8 for c in dom_bucket)
    bg_lum = _lum(bg_rgb)

    whitespace_count = 0
    hue_bins = [0] * 12
    chromatic_count = 0
    weight_sum = 0.0
    wx_sum = 0.0
    wy_sum = 0.0

    for y in range(h):
        row_offset = y * w * 3
        for x in range(w):
            idx = row_offset + x * 3
            r, g, b = pixels[idx], pixels[idx + 1], pixels[idx + 2]
            if max(abs(r - bg_rgb[0]), abs(g - bg_rgb[1]), abs(b - bg_rgb[2])) <= 12:
                whitespace_count += 1
            hh, ss, vv = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
            if ss > 0.22 and 0.12 < vv < 0.96:
                chromatic_count += 1
                hue_bins[min(11, int(hh * 12))] += 1
            dev = abs(_lum((r, g, b)) - bg_lum)
            if dev > 8.0:
                weight_sum += dev
                wx_sum += dev * x
                wy_sum += dev * y

    whitespace_ratio = round(whitespace_count / total, 3)
    chromatic_hues = sum(1 for c in hue_bins if c / total >= 0.015)
    accent_share = round(chromatic_count / total, 3)

    if weight_sum > 0:
        cx = (wx_sum / weight_sum) / max(1, w - 1) if w > 1 else 0.5
        cy = (wy_sum / weight_sum) / max(1, h - 1) if h > 1 else 0.5
        balance_x = round(abs(cx - 0.5), 3)
        balance_y = round(cy, 3)
    else:
        balance_x = 0.0
        balance_y = 0.5

    return {
        "edge_density": edge_density,
        "whitespace_ratio": whitespace_ratio,
        "chromatic_hues": chromatic_hues,
        "accent_share": accent_share,
        "balance_x": balance_x,
        "balance_y": balance_y,
    }


def evaluate_view(dom_aesthetic, image_metrics, width):
    """Turn DOM + image metrics into non-blocking anti-slop and AIM advisories."""
    dom = dom_aesthetic or {}
    img = image_metrics or {}
    advisories = []

    def add(rule, target, actual, expected, fix):
        advisories.append({
            "rule": rule,
            "target": target,
            "actual": actual,
            "expected": expected,
            "fix": fix,
        })

    nested = dom.get("nestedCards") or []
    if nested:
        add(
            "anti-slop:nested-cards",
            nested[0],
            f"{len(nested)} nested card(s)",
            "flat grouping inside a single card layer",
            "Replace nested bordered/shadowed cards with spacing, subtle dividers, or surface tint shifts.",
        )

    gradients = dom.get("purpleBlueGradient") or []
    if gradients:
        add(
            "anti-slop:purple-blue-gradient",
            gradients[0],
            f"{len(gradients)} gradient surface(s)",
            "domain-appropriate solid or subtle brand surface",
            "Replace generic purple-blue gradients with neutral surfaces and a deliberate brand accent.",
        )

    icon_badges = int(dom.get("iconBadgeHeadings") or 0)
    if icon_badges >= 3:
        add(
            "anti-slop:icon-badge-headings",
            "headings",
            icon_badges,
            "<3 headings topped by colored icon boxes",
            "Drop repetitive rounded icon badges above every heading; use typographic scale and whitespace instead.",
        )

    gray_tinted = dom.get("grayOnTinted") or []
    if gray_tinted:
        add(
            "anti-slop:gray-on-tinted",
            gray_tinted[0],
            f"{len(gray_tinted)} element(s)",
            "hue-tinted ink on colored surfaces",
            "Tint secondary text toward the container hue or use a higher-contrast neutral ink.",
        )

    elem_count = int(dom.get("elementCount") or 0)
    h1_size = dom.get("h1Size")
    body_size = dom.get("bodySize")
    if h1_size and body_size and elem_count >= 6:
        ratio = h1_size / max(float(body_size), 1.0)
        if ratio < 1.35:
            add(
                "hierarchy:weak-heading-scale",
                "h1",
                round(ratio, 2),
                ">=1.35x body font size",
                "Strengthen the H1-to-body size ratio (typically 1.6x–2.5x) so primary hierarchy reads at a glance.",
            )

    primary_ctas = dom.get("primaryCtas") or []
    if len(primary_ctas) >= 3:
        add(
            "hierarchy:competing-ctas",
            primary_ctas[0].get("target", "button"),
            len(primary_ctas),
            "1–2 primary CTAs above the fold",
            "Demote secondary actions to outline, ghost, or text links so one primary CTA leads the viewport.",
        )

    repeated = int(dom.get("repeatedCards") or 0)
    if repeated >= 6:
        add(
            "structure:repetitive-cards",
            "card grid",
            repeated,
            "<6 identical sibling cards without grouping",
            "Break uniform card walls with section grouping, featured sizing, or compact table/list rows.",
        )

    distinct_sizes = int(dom.get("distinctFontSizes") or 0)
    if distinct_sizes >= 9:
        add(
            "typography:size-fragmentation",
            "document",
            distinct_sizes,
            "<=8 distinct font sizes",
            "Consolidate ad-hoc sizes onto a tight typographic scale (e.g. 12/14/16/20/24/32/40px).",
        )

    edge_density = float(img.get("edge_density", 0.0))
    whitespace = float(img.get("whitespace_ratio", 1.0))
    if elem_count >= 10 and edge_density > 0.26 and whitespace < 0.18:
        add(
            "aim:high-clutter",
            "viewport",
            f"edge={edge_density}, whitespace={whitespace}",
            "edge<=0.26 or whitespace>=0.18 (context-dependent)",
            "Check whether borders and filled boxes crowd the screen; dense monitoring views may keep higher density intentionally.",
        )

    chromatic_hues = int(img.get("chromatic_hues", 0))
    if elem_count >= 6 and chromatic_hues >= 5:
        add(
            "aim:competing-hues",
            "palette",
            chromatic_hues,
            "<=4 prominent chromatic hue bands",
            "Consolidate accents to 1–2 brand hues plus neutral surfaces (reserve extra hues for semantic data series).",
        )

    balance_x = float(img.get("balance_x", 0.0))
    if width >= 1024 and elem_count >= 8 and balance_x > 0.18:
        add(
            "aim:off-balance",
            "viewport",
            balance_x,
            "<=0.18 horizontal center-of-mass offset",
            "Review visual weight distribution across left/right columns on wide viewports.",
        )

    metrics = {
        **img,
        "element_count": elem_count,
        "primary_cta_count": len(primary_ctas),
        "repeated_cards": repeated,
        "icon_badge_headings": icon_badges,
        "distinct_font_sizes": distinct_sizes,
        "font_family_count": len(dom.get("fontFamilies") or []),
    }
    if h1_size and body_size:
        metrics["heading_ratio"] = round(float(h1_size) / max(float(body_size), 1.0), 2)
    return {"metrics": metrics, "advisories": advisories}


def assess_direction(result, dom, primary, tokens):
    """Separate measured evidence from questions that require visual judgement."""
    m = result["metrics"]
    task = dom.get("task") or {}
    state = task.get("state", "unmeasured")
    if primary and state != "visible":
        result["advisories"].append(dict(
            rule="task:first-screen", target=primary, actual=state,
            expected="one visible main target inside the initial viewport",
            fix="Check the selector, sticky overlays and space above the primary task."))
    palette = {tokens[k] for k in ("--color-primary", "--color-accent", "--color-cta") if k in tokens}
    fill = task.get("fill")
    match = "unmeasured"
    if palette and fill and fill.startswith("rgb("):
        match = "matches" if fill in palette else "different"
        if match == "different":
            result["advisories"].append(dict(
                rule="brand:action-fill", target=primary, actual=fill, expected=sorted(palette),
                fix="Check the rendered action against the brief. Confirm intentional variants."))
    result["dimensions"] = {
        "hierarchy": {"headingRatio": m.get("heading_ratio"), "prominentActions": m["primary_cta_count"]},
        "brand": {"actionFill": fill, "tokenComparison": match, "hueBands": m.get("chromatic_hues")},
        "typography": {"sizes": m["distinct_font_sizes"], "families": m["font_family_count"]},
        "spacing": {"backgroundShare": m.get("whitespace_ratio"), "edges": m.get("edge_density")},
        "task": {"selector": primary, "state": state, "box": task.get("box")},
    }


def summarize_report(views):
    """Aggregate view metrics and deduplicate advisories by (page, rule, target)."""
    seen = set()
    advisories = []
    metric_list = []
    for view in views:
        a = view.get("aesthetics") or {}
        if a.get("metrics"):
            metric_list.append(a["metrics"])
        for adv in a.get("advisories") or []:
            key = (view.get("page"), adv["rule"], adv["target"])
            if key in seen:
                continue
            seen.add(key)
            advisories.append({
                "page": view.get("page"),
                "width": view.get("width"),
                "image": view.get("image"),
                **adv,
            })

    summary = {}
    if metric_list:
        n = len(metric_list)
        summary = {
            "avg_whitespace_ratio": round(sum(m.get("whitespace_ratio", 0.0) for m in metric_list) / n, 3),
            "avg_edge_density": round(sum(m.get("edge_density", 0.0) for m in metric_list) / n, 3),
            "max_chromatic_hues": max(int(m.get("chromatic_hues", 0)) for m in metric_list),
            "max_balance_x": round(max(float(m.get("balance_x", 0.0)) for m in metric_list), 3),
        }
    return {"summary": summary, "advisories": advisories}
