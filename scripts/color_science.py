"""Perceptual color science (OKLab / OKLCH) for brand-derived palettes.

Stdlib-only and side-effect free; loadable standalone or by file path under
``python -I``. Algorithms follow Material Color Utilities' tonal/harmonization
concepts implemented in Björn Ottosson's OKLab/OKLCH perceptual color space.
"""
import math
import re

_HEX_RE = re.compile(r"^#?([0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")

TONAL_STOPS = (
    ("50", 0.97, 0.16),
    ("100", 0.93, 0.28),
    ("200", 0.87, 0.45),
    ("300", 0.78, 0.68),
    ("400", 0.68, 0.88),
    ("500", 0.58, 1.00),
    ("600", 0.49, 0.96),
    ("700", 0.41, 0.88),
    ("800", 0.33, 0.76),
    ("900", 0.25, 0.62),
    ("950", 0.17, 0.46),
)


def normalize_hex(value):
    """Validate #RGB / RGB / #RRGGBB / RRGGBB and return uppercase #RRGGBB."""
    if not isinstance(value, str):
        raise ValueError(f"invalid hex colour: {value!r}")
    m = _HEX_RE.fullmatch(value.strip())
    if not m:
        raise ValueError(f"invalid hex colour: {value!r}")
    raw = m.group(1).upper()
    if len(raw) == 3:
        raw = "".join(ch * 2 for ch in raw)
    return "#" + raw


def hex_to_rgb(hex_str):
    h = normalize_hex(hex_str)
    return int(h[1:3], 16), int(h[3:5], 16), int(h[5:7], 16)


def rgb_to_hex(rgb):
    r, g, b = (max(0, min(255, round(c))) for c in rgb)
    return f"#{r:02X}{g:02X}{b:02X}"


def _srgb_to_linear(c):
    c /= 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _linear_to_srgb(c):
    if c <= 0.0031308:
        return 12.92 * c
    return 1.055 * (c ** (1.0 / 2.4)) - 0.055


def _cbrt(x):
    return math.copysign(abs(x) ** (1.0 / 3.0), x)


def _oklab_to_linear_rgb(L, a, b):
    l_ = L + 0.3963377774 * a + 0.2158037573 * b
    m_ = L - 0.1055613458 * a - 0.0638541728 * b
    s_ = L - 0.0894841775 * a - 1.2914855480 * b

    l = l_ * l_ * l_
    m = m_ * m_ * m_
    s = s_ * s_ * s_

    r = +4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s
    g = -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s
    b_out = -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s
    return r, g, b_out


def _in_gamut(r, g, b, eps=1e-6):
    return -eps <= r <= 1.0 + eps and -eps <= g <= 1.0 + eps and -eps <= b <= 1.0 + eps


def srgb_to_oklch(hex_str):
    """Convert hex sRGB to perceptual (L, C, H) where L in [0,1], H in [0,360)."""
    ri, gi, bi = hex_to_rgb(hex_str)
    r, g, b = _srgb_to_linear(ri), _srgb_to_linear(gi), _srgb_to_linear(bi)

    l = 0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b
    m = 0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b
    s = 0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b

    l_ = _cbrt(l)
    m_ = _cbrt(m)
    s_ = _cbrt(s)

    L = 0.2104542553 * l_ + 0.7936177850 * m_ - 0.0040720468 * s_
    a = 1.9779984951 * l_ - 2.4285922050 * m_ + 0.4505937099 * s_
    bb = 0.0259040371 * l_ + 0.7827717662 * m_ - 0.8086757660 * s_

    C = math.hypot(a, bb)
    H = math.degrees(math.atan2(bb, a)) % 360.0 if C > 1e-7 else 0.0
    return max(0.0, min(1.0, L)), max(0.0, C), H


def oklch_to_srgb(L, C, H):
    """Convert OKLCH to #RRGGBB, binary-searching chroma down to fit sRGB gamut."""
    L = max(0.0, min(1.0, float(L)))
    C = max(0.0, float(C))
    rad = math.radians(float(H) % 360.0)
    ca, sa = math.cos(rad), math.sin(rad)

    r, g, b = _oklab_to_linear_rgb(L, C * ca, C * sa)
    if not _in_gamut(r, g, b):
        lo, hi = 0.0, C
        best = _oklab_to_linear_rgb(L, 0.0, 0.0)
        for _ in range(20):
            mid = (lo + hi) * 0.5
            cand = _oklab_to_linear_rgb(L, mid * ca, mid * sa)
            if _in_gamut(*cand):
                best = cand
                lo = mid
            else:
                hi = mid
        r, g, b = best

    sr = _linear_to_srgb(max(0.0, min(1.0, r))) * 255.0
    sg = _linear_to_srgb(max(0.0, min(1.0, g))) * 255.0
    sb = _linear_to_srgb(max(0.0, min(1.0, b))) * 255.0
    return rgb_to_hex((sr, sg, sb))


def relative_luminance(hex_str):
    r, g, b = hex_to_rgb(hex_str)
    return (
        0.2126 * _srgb_to_linear(r)
        + 0.7152 * _srgb_to_linear(g)
        + 0.0722 * _srgb_to_linear(b)
    )


def contrast_ratio(hex_a, hex_b):
    """WCAG 2.1 contrast ratio between two hex colours."""
    la = relative_luminance(hex_a)
    lb = relative_luminance(hex_b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def hue_delta(source_hue, target_hue):
    """Signed shortest angular difference from source_hue to target_hue in (-180, 180]."""
    d = (target_hue - source_hue + 180.0) % 360.0 - 180.0
    return 180.0 if d == -180.0 else d


def hue_distance(hue_a, hue_b):
    return abs(hue_delta(hue_a, hue_b))


def tonal_palette(seed_hex, chroma_scale=1.0):
    """Generate a monotonically decreasing perceptual tonal scale (50..950)."""
    _, base_c, hue = srgb_to_oklch(seed_hex)
    effective_c = base_c * float(chroma_scale)
    return {
        stop: oklch_to_srgb(light, effective_c * envelope, hue)
        for stop, light, envelope in TONAL_STOPS
    }


def harmonize(source_hex, target_hex, factor=0.35, max_shift=15.0):
    """Rotate source hue subtly toward target hue in OKLCH, preserving L and C."""
    L, C, h_src = srgb_to_oklch(source_hex)
    _, _, h_tgt = srgb_to_oklch(target_hex)
    delta = hue_delta(h_src, h_tgt)
    shift = math.copysign(min(abs(delta) * factor, max_shift), delta)
    return oklch_to_srgb(L, C, (h_src + shift) % 360.0)


def _search_lightness(L0, C, H, bg_hex, min_ratio, direction):
    """Binary-search OKLCH lightness in direction (-1 darker, +1 lighter)."""
    limit = 0.0 if direction < 0 else 1.0
    end_hex = oklch_to_srgb(limit, C, H)
    if contrast_ratio(end_hex, bg_hex) < min_ratio:
        return None
    lo, hi = (limit, L0) if direction < 0 else (L0, limit)
    best = end_hex
    best_L = limit
    for _ in range(22):
        mid = (lo + hi) * 0.5
        cand = oklch_to_srgb(mid, C, H)
        if contrast_ratio(cand, bg_hex) >= min_ratio:
            best = cand
            best_L = mid
            if direction < 0:
                lo = mid
            else:
                hi = mid
        else:
            if direction < 0:
                hi = mid
            else:
                lo = mid
    return best, abs(best_L - L0)


def ensure_contrast(fg_hex, bg_hex, min_ratio=4.5, prefer_dark=None):
    """Adjust fg_hex lightness in OKLCH until contrast_ratio(fg, bg) >= min_ratio."""
    fg = normalize_hex(fg_hex)
    bg = normalize_hex(bg_hex)
    if contrast_ratio(fg, bg) >= min_ratio:
        return fg

    L0, C0, H = srgb_to_oklch(fg)
    directions = (-1, 1) if prefer_dark is True else (1, -1) if prefer_dark is False else (-1, 1)

    for c_scale in (1.0, 0.75, 0.5, 0.25, 0.0):
        C = C0 * c_scale
        hits = []
        for d in directions:
            res = _search_lightness(L0, C, H, bg, min_ratio, d)
            if res is not None:
                hits.append((d, res[0], res[1]))
        if not hits:
            continue
        if prefer_dark is not None:
            for d, hexv, _ in hits:
                if (d < 0) == prefer_dark:
                    return hexv
        return min(hits, key=lambda item: item[2])[1]

    return "#111111" if contrast_ratio("#111111", bg) >= contrast_ratio("#FFFFFF", bg) else "#FFFFFF"


def best_on_color(surface_hex, brand_hue=None):
    """Pick dark brand-tinted ink or white text with highest WCAG contrast."""
    surface = normalize_hex(surface_hex)
    dark_ink = oklch_to_srgb(0.14, 0.01 if brand_hue is not None else 0.0, brand_hue or 0.0)
    white = "#FFFFFF"
    c_dark = contrast_ratio(dark_ink, surface)
    c_white = contrast_ratio(white, surface)
    if c_white >= c_dark:
        return white if c_white >= 4.5 else ensure_contrast(white, surface, 4.5, prefer_dark=False)
    return dark_ink if c_dark >= 4.5 else ensure_contrast(dark_ink, surface, 4.5, prefer_dark=True)


def _ensure_multi_contrast(fg_hex, backgrounds, min_ratio, prefer_dark):
    """Adjust fg_hex until it satisfies min_ratio against every surface in backgrounds."""
    L0, C0, H = srgb_to_oklch(fg_hex)
    cur = normalize_hex(fg_hex)
    if all(contrast_ratio(cur, bg) >= min_ratio for bg in backgrounds):
        return cur
    direction = -1 if prefer_dark else 1
    for step in range(1, 101):
        cand_L = max(0.0, min(1.0, L0 + direction * step * 0.01))
        cand = oklch_to_srgb(cand_L, C0, H)
        if all(contrast_ratio(cand, bg) >= min_ratio for bg in backgrounds):
            return cand
    return ensure_contrast(cur, backgrounds[0], min_ratio=min_ratio, prefer_dark=prefer_dark)


def derive_brand_palette(brand_hex, mode="light"):
    """Derive a complete, WCAG-verified palette + states + tonal ramp from a brand hex."""
    seed = normalize_hex(brand_hex)
    mode = "dark" if str(mode).lower() == "dark" else "light"
    is_dark = mode == "dark"
    L0, C0, H0 = srgb_to_oklch(seed)
    tonal = tonal_palette(seed)

    # Neutral surfaces tinted lightly by brand hue for cohesive visual identity.
    c_neutral = min(0.012, C0 * 0.12)
    if is_dark:
        background = oklch_to_srgb(0.145, c_neutral, H0)
        card = oklch_to_srgb(0.195, c_neutral, H0)
        muted = oklch_to_srgb(0.235, c_neutral, H0)
        foreground = _ensure_multi_contrast(oklch_to_srgb(0.94, c_neutral * 0.5, H0), (background, card), 7.0, False)
        muted_foreground = _ensure_multi_contrast(oklch_to_srgb(0.72, c_neutral, H0), (background, card, muted), 4.5, False)
        border = _ensure_multi_contrast(oklch_to_srgb(0.36, c_neutral * 1.2, H0), (background, card), 1.35, False)
        primary_base = oklch_to_srgb(max(0.62, min(0.78, L0)), max(0.08, C0) if C0 > 0.02 else C0, H0)
        destructive_base = harmonize("#F87171", seed, factor=0.30, max_shift=10.0)
        surface_hover = oklch_to_srgb(0.24, c_neutral * 1.2, H0)
        state_delta = 0.06
    else:
        background = oklch_to_srgb(0.985, c_neutral * 0.7, H0)
        card = "#FFFFFF"
        muted = oklch_to_srgb(0.945, c_neutral, H0)
        foreground = _ensure_multi_contrast(oklch_to_srgb(0.18, c_neutral * 0.8, H0), (background, card), 7.0, True)
        muted_foreground = _ensure_multi_contrast(oklch_to_srgb(0.45, c_neutral, H0), (background, card, muted), 4.5, True)
        border = _ensure_multi_contrast(oklch_to_srgb(0.83, c_neutral * 1.2, H0), (background, card), 1.35, True)
        primary_base = oklch_to_srgb(max(0.36, min(0.56, L0)), max(0.08, C0) if C0 > 0.02 else C0, H0)
        destructive_base = harmonize("#DC2626", seed, factor=0.30, max_shift=10.0)
        surface_hover = oklch_to_srgb(0.955, c_neutral, H0)
        state_delta = -0.06

    # Guarantee primary & secondary contrast >= 4.5 against BOTH background and card.
    primary = _ensure_multi_contrast(primary_base, (background, card), 4.5, prefer_dark=not is_dark)
    on_primary = best_on_color(primary, H0)

    sec_hue = (H0 + 30.0) % 360.0
    sec_c = min(0.11, max(0.03, C0 * 0.55)) if C0 > 0.02 else 0.03
    sec_l = 0.72 if is_dark else 0.44
    secondary = _ensure_multi_contrast(oklch_to_srgb(sec_l, sec_c, sec_hue), (background, card), 4.5, prefer_dark=not is_dark)
    on_secondary = best_on_color(secondary, H0)

    # Split-complementary accent avoiding both brand hue and destructive red (~27 deg in OKLCH).
    _, _, red_hue = srgb_to_oklch("#DC2626")
    accent_hue = (H0 + 150.0) % 360.0
    for rot in (150.0, -150.0, 120.0, -120.0, 60.0, -60.0, 180.0):
        cand_h = (H0 + rot) % 360.0
        if hue_distance(cand_h, H0) >= 45.0 and hue_distance(cand_h, red_hue) >= 28.0:
            accent_hue = cand_h
            break
    accent_c = max(0.12, min(0.20, C0 if C0 >= 0.06 else 0.14))
    accent_l = 0.70 if is_dark else 0.48
    accent = _ensure_multi_contrast(oklch_to_srgb(accent_l, accent_c, accent_hue), (background, card), 4.5, prefer_dark=not is_dark)
    on_accent = best_on_color(accent, H0)

    destructive = _ensure_multi_contrast(destructive_base, (background, card), 4.5, prefer_dark=not is_dark)
    on_destructive = best_on_color(destructive, H0)

    ring = _ensure_multi_contrast(primary, (background, card), 3.0, prefer_dark=not is_dark)

    pL, pC, pH = srgb_to_oklch(primary)
    aL, aC, aH = srgb_to_oklch(accent)
    states = {
        "primary_hover": oklch_to_srgb(pL + state_delta, pC, pH),
        "primary_active": oklch_to_srgb(pL + state_delta * 1.8, pC, pH),
        "accent_hover": oklch_to_srgb(aL + state_delta, aC, aH),
        "surface_hover": surface_hover,
    }

    return {
        "primary": primary,
        "on_primary": on_primary,
        "secondary": secondary,
        "on_secondary": on_secondary,
        "accent": accent,
        "on_accent": on_accent,
        "background": background,
        "foreground": foreground,
        "card": card,
        "card_foreground": foreground,
        "muted": muted,
        "muted_foreground": muted_foreground,
        "border": border,
        "destructive": destructive,
        "on_destructive": on_destructive,
        "ring": ring,
        "cta": accent,
        "on_cta": on_accent,
        "text": foreground,
        "notes": f"Brand-derived OKLCH {mode} palette from {seed} (harmonized semantic tokens & WCAG verified)",
        "states": states,
        "tonal": tonal,
    }
