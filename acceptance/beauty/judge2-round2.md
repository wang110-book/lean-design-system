# Blind Judge 2 — Round 2 (W, X, Y, Z)

Independent blind scoring per `ACCEPTANCE.md` section A. Only the coded
screenshots in `acceptance/beauty/blind2/` (390px + 1280px per code) were
viewed; no source files, mappings, or prior scores were consulted.
Each code is scored once across both widths, 0–5 per item, 40 total
(0 = broken, 3 = competent, 5 = polished professional).

## Scores

| Item | W | X | Y | Z |
|---|---|---|---|---|
| 1. Layout & spacing | 4 | 4 | 4 | 4 |
| 2. Alignment | 4 | 4 | 4 | 3 |
| 3. Hierarchy | 4 | 4 | 4 | 4 |
| 4. Colour | 4 | 3 | 4 | 3 |
| 5. Typography | 4 | 4 | 5 | 4 |
| 6. Consistency | 4 | 4 | 4 | 3 |
| 7. AI-slop markers (reverse) | 5 | 3 | 5 | 4 |
| 8. Fitness | 4 | 4 | 4 | 3 |
| **Total / 40** | **33** | **30** | **34** | **28** |

## Evidence

### W — 33/40 (tool-usage dashboard, dark sidebar)
1. Layout 4: KPI strip, filter row and ranking table breathe evenly at
   1280; deductions for the sidebar's large empty lower half and the void
   in the middle of the filter row (search pushed far right). At 390 the
   nav compresses to one tight row and 导出报告 sits alone on its own line.
2. Alignment 4: KPI cells, table columns, share bars and right-aligned
   失败 counts share clean edges at both widths; category pills float
   centre-column without a strong shared edge.
3. Hierarchy 4: title, then oversized KPI numerals, then bold tool names
   read in that order; but tool names, numerals and bars are all the same
   saturated navy, so table-level emphasis is flat.
4. Colour 4: coherent navy/blue system with semantic green/red/amber
   deltas and a 待停用 amber pill/bar; near-monochrome blue and pale
   borders slightly mute contrast separation.
5. Typography 4: limited scale, legible Chinese, strong numerals; sidebar
   footer and delta lines are small though readable.
6. Consistency 4: uniform radius/border language across strip, table,
   selects, inputs and pills; sidebar line icons vary slightly in style.
7. AI-slop 5: no gradient hero, emoji icons, glow or card wall — KPIs are
   one divided strip, content is specific (failure counts, 待停用 state).
8. Fitness 4: unmistakably a dashboard at the right density; 390 drops
   类别/失败 columns and keeps bars + percentages usable without overflow,
   though the five-item nav is squeezed.

### X — 30/40 (tool-usage dashboard, light cards)
1. Layout 4: even card gaps, filter bar and table spacing at 1280; content
   ends around three-quarter height leaving a large empty grey field, and
   the header row sits wider than the content column. 390 wraps cleanly.
2. Alignment 4: four KPI cards, table columns and bars align well; header
   title/export button edges do not line up with the card column below.
3. Hierarchy 4: black KPI numerals dominate, labels and deltas recede,
   tool names bold in the table; the table itself has no section title,
   so the second half has no clear entry point.
4. Colour 3: blue primary with green/red deltas is coherent, but label,
   placeholder and footer greys are low-contrast, and every category pill
   is the same lavender regardless of category.
5. Typography 4: readable sizes and a clear scale; small light-grey
   footer/delta text is the weak point.
6. Consistency 4: cards, inputs, selects, buttons, pills and bars share
   one radius/border treatment at both widths.
7. AI-slop 3: no gradient/emoji/glow, but the wall of four identical KPI
   cards, identical lavender pills and generic blue progress bars read as
   a stock dashboard template.
8. Fitness 4: correct dashboard density; 390 drops 成功率/平均耗时 and
   keeps category + share, filter controls wrap sensibly, no overflow.

### Y — 34/40 (settings, teal)
1. Layout 4: generous, even spacing; nav card and content column balance
   at 1280, fields stack cleanly at 390. Minor: the divider under the
   avatar row only spans the right portion, and at 390 the avatar hint
   wraps awkwardly （不超过 2 MB drops to a second line).
2. Alignment 4: two-column fields, nav/content tops and right-aligned
   toggles share edges; the partial avatar divider breaks the grid line.
3. Hierarchy 4: 设置 title, section titles, bold field labels and grey
   help text step down clearly; 账号 repeats as nav item and section
   title at similar weight.
4. Colour 4: calm teal system — mint active nav, teal avatar/toggles/
   outline button — with sufficient contrast throughout; slightly
   monochromatic but intentional for settings.
5. Typography 5: comfortable sizes, ~1.6 line height on bio/help text,
   limited scale, no orphaned tiny text at either width.
6. Consistency 4: inputs, textarea, cards and toggles share radius and
   border language; nav pill radius differs from cards but reads as a
   deliberate selected state.
7. AI-slop 5: none of the listed markers; copy is specific （字数计数，
   保存时间， 修改后需验证） rather than filler.
8. Fitness 4: low density suits settings; 390 converts nav to a tab row
   and stacks fields without overflow or squeeze beyond the avatar hint
   wrap noted above.

### Z — 28/40 (settings, blue/grey)
1. Layout 4: desktop spacing is even and roomy; at 390 the avatar row
   compresses badly — the circular avatar is squeezed into an oval and
   更换头像 wraps to two lines inside a tall button.
2. Alignment 3: 1280 grid, field pairs and right-aligned toggles/buttons
   align; the distorted mobile avatar and wrapped button break alignment
   of that row.
3. Hierarchy 4: title, section titles and bold row labels lead, help text
   recedes, active nav is clear; secondary text recedes a little too far.
4. Colour 3: blue/grey palette is coherent, but help text and hints are
   very light grey with weak contrast, and the lavender active pill plus
   saturated blue avatar/toggles feel generic.
5. Typography 4: sizes and bio line height are comfortable; small
   light-grey help lines are hard to read (contrast counted in item 4).
6. Consistency 3: desktop components are uniform, but the mobile avatar
   distortion means the same component does not hold its shape across
   widths.
7. AI-slop 4: no gradient, emoji or glow; generic blue settings template
   with identical section cards keeps it from a 5.
8. Fitness 3: desktop is a credible settings page, but mobile fitness is
   undermined by the squeezed avatar and wrapping button — usable, not
   polished, despite no horizontal overflow.

## Summary

Y (34) > W (33) > X (30) > Z (28). The two settings pages differ mainly
in mobile robustness and secondary-text contrast; the two dashboards
differ mainly in template genericness (X's identical KPI cards/pills)
versus W's more integrated strip-and-table composition.
