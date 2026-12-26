# Blind Judge 2 — Beauty Scores

Method: scored only the 390px and 1280px screenshots for codes M, N, P, Q, R, S, T, U in `blind/`, per ACCEPTANCE.md section A (8 items, 0–5 each, 40 total; 3 = competent, 5 = polished professional). Source/mapping not consulted; no prior scores referenced. Item order: 布局间距 / 对齐 / 层级 / 配色 / 字体 / 一致性 / AI味(反向) / 适配.

## Summary

| Code | 布局 | 对齐 | 层级 | 配色 | 字体 | 一致性 | AI味反向 | 适配 | Total /40 |
|---|---|---|---|---|---|---|---|---|---|
| M | 4 | 3 | 4 | 4 | 4 | 4 | 4 | 4 | **31** |
| N | 4 | 3 | 4 | 5 | 4 | 4 | 5 | 4 | **33** |
| P | 4 | 5 | 5 | 4 | 5 | 4 | 5 | 5 | **37** |
| Q | 4 | 3 | 4 | 4 | 4 | 4 | 4 | 4 | **31** |
| R | 4 | 4 | 3 | 2 | 3 | 3 | 4 | 3 | **26** |
| S | 4 | 4 | 5 | 4 | 4 | 4 | 4 | 4 | **33** |
| T | 4 | 4 | 4 | 3 | 4 | 4 | 3 | 4 | **30** |
| U | 4 | 4 | 4 | 4 | 4 | 3 | 3 | 4 | **30** |

## Per-code evidence

### M — 31 (settings, blue/grey)
- 布局 4: Desktop sidebar + card column with even gutters; mobile stacks cleanly. Docked for the cramped avatar row at 390px.
- 对齐 3: Desktop grid is tidy, but at 390px the avatar is squeezed into a vertical oval and “更换头像” wraps to two lines — visible near-miss defects.
- 层级 4: Page title, section titles, bold row labels vs grey descriptions read in clear steps.
- 配色 4: Single blue accent on white/grey, coherent; grey helper text is on the light side.
- 字体 4: Readable sizes, comfortable Chinese line height, restrained scale.
- 一致性 4: Inputs, outline buttons, toggles and card radius share one language.
- AI味反向 4: No gradient/emoji/glow; only mild generic-template feel from blue-on-white cards.
- 适配 4: Unmistakably a settings page; mobile usable despite the avatar/button squeeze.

### N — 33 (settings, deep teal)
- 布局 4: Same sound sidebar/card structure, generous section padding, helper text and character count placed well.
- 对齐 3: Desktop edges line up, but a divider under the avatar row starts mid-card, and at 390px “更换头像” wraps awkwardly.
- 层级 4: Bold labels, muted descriptions, account meta line under the title; primary vs secondary clear.
- 配色 5: Deep teal used with intent (avatar, active tab, toggles, button text) on a near-white green-grey ground; contrast holds throughout.
- 字体 4: Label/helper/input sizes distinct and readable; line height suits Chinese.
- 一致性 4: One radius/border/toggle language across sections.
- AI味反向 5: Restrained, specific copy, no gradient, emoji, glow or card-wall.
- 适配 4: Settings-appropriate density; mobile stacks well apart from the button wrap.

### P — 37 (landing, green)
- 布局 4: Left-aligned hero against a real note card on desktop, numbered feature rows below; ample but not empty whitespace.
- 对齐 5: Shared left edge for headline, copy, CTA and section titles; card internals and feature columns line up at both widths.
- 层级 5: Eyebrow → large two-line headline → subcopy → CTA is obvious at a glance; secondary note recedes.
- 配色 4: Green primary with pale green tags is coherent; docked because the nav CTA is navy while the hero CTA is green — two competing darks.
- 字体 5: Strong headline scale, comfortable Chinese line height, small meta text still legible.
- 一致性 4: Buttons/tags/card share radius language; the navy-vs-green CTA split is the one inconsistency.
- AI味反向 5: No gradient hero, emoji icons or glow; editorial numbered list and a concrete product artefact instead of filler.
- 适配 5: Reads as a product landing page; mobile drops nav items, stacks hero then card with no squeeze.

### Q — 31 (settings, blue/grey)
- Visually identical to M at both widths, so scored identically: 布局 4 / 对齐 3 / 层级 4 / 配色 4 / 字体 4 / 一致性 4 / AI味反向 4 / 适配 4.
- Evidence: same oval-squeezed avatar and wrapped “更换头像” at 390px; same tidy desktop sidebar/card grid, blue accent, clear label/description hierarchy, generic-but-clean template feel.

### R — 26 (settings, mint/teal wash)
- 布局 4: Structure and spacing are sound; the missing avatar row leaves an odd gap and stray divider lines.
- 对齐 4: Edges and columns line up at both widths; no squeeze defects.
- 层级 3: Nearly all text is the same teal, so labels, values and descriptions separate weakly.
- 配色 2: Saturated mint page background plus teal body text everywhere — monochrome and muddy, body contrast suffers.
- 字体 3: Sizes are fine but teal-on-white/mint body text reads washed out.
- 一致性 3: Uniform, but uniformly tinted; dividers appear without a clear system.
- AI味反向 4: No gradient/emoji/glow; the all-over tint is a palette error, not slop markers.
- 适配 3: Recognisable settings page and mobile fits, but readability at both widths is compromised.

### S — 33 (dashboard, navy sidebar)
- 布局 4: Desktop sidebar + KPI strip + filter row + ranking table is well proportioned; mobile filter row is crowded.
- 对齐 4: Table columns, bars and percentages align; mobile top nav is clipped at the right edge (“运…” cut off).
- 层级 5: Large KPI numerals, section title, then table — primary numbers obvious instantly.
- 配色 4: Navy/blue system with green/red deltas and one purposeful orange warning; slightly heavy blue saturation.
- 字体 4: KPI/table/meta scale is clear and readable.
- 一致性 4: Pills, bars, inputs and buttons share one language across widths.
- AI味反向 4: Generic blue dashboard, but no gradient, emoji or glow stacking; content is specific.
- 适配 4: Unmistakably a data dashboard with matching density; docked for mobile nav clipping and crowded filters.

### T — 30 (dashboard, light grey/blue cards)
- 布局 4: Four KPI cards, filter bar, table; mobile 2×2 KPIs and a sensibly reduced table.
- 对齐 4: Card and column edges align; mobile table columns are tight but fit without overflow.
- 层级 4: KPI numerals lead, table follows; header is plain but clear.
- 配色 3: Blue/grey is coherent yet generic; every category pill is the same lavender regardless of category.
- 字体 4: Readable scale, tabular numbers align well.
- 一致性 4: Cards, pills, bars and buttons are uniform.
- AI味反向 3: Wall of identical KPI cards + pill-and-bar table is the stock AI-dashboard template, though executed cleanly with no gradient/emoji.
- 适配 4: Dashboard density fits the task and mobile works; no navigation context at either width.

### U — 30 (landing, cream/amber)
- 布局 4: Centred hero with generous spacing; desktop note card is wide with empty right side, mobile nav is crowded.
- 对齐 4: Centred axis is consistent; card internals left-align cleanly.
- 层级 4: Headline → subcopy → CTA reads clearly; grey subcopy is a touch light.
- 配色 4: Warm cream ground, amber accent and near-black CTA form a coherent palette.
- 字体 4: Headline scale and Chinese line height are comfortable; platform line is small and pale.
- 一致性 3: Oversized pill radius on every button and a large-radius floating card dominate the language.
- AI味反向 3: Centred hero + pill CTA + soft-shadow floating card is the generic SaaS template; saved from lower by no gradient/emoji and specific copy.
- 适配 4: Clearly a landing page; mobile stacks fine but keeps full nav + CTA squeezed into the header.
