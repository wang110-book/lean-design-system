# Blind Judge 1 — Round 2 (W / X / Y / Z)

Method: screenshots only (`blind2/{W,X,Y,Z}-{390,1280}.png`), sources not
inspected. Scored per ACCEPTANCE.md §A, 8 items × 0–5 (0 broken, 3 competent,
5 polished professional), 40 total per page. Both widths considered together.

## Scores

| # | Item | W | X | Y | Z |
|---|------|---|---|---|---|
| 1 | Layout & spacing | 4 | 4 | 4 | 3 |
| 2 | Alignment | 4 | 3 | 4 | 4 |
| 3 | Hierarchy | 5 | 4 | 4 | 4 |
| 4 | Colour | 4 | 4 | 5 | 4 |
| 5 | Typography | 4 | 4 | 4 | 4 |
| 6 | Consistency | 5 | 4 | 5 | 3 |
| 7 | AI-slop markers (reverse) | 5 | 4 | 5 | 4 |
| 8 | Fitness | 5 | 4 | 4 | 3 |
|   | **Total /40** | **36** | **31** | **35** | **29** |

## Evidence

### W — 36/40 (dashboard)
1. Layout 4: KPI strip, filter row and ranking table share one content column
   with even gaps at 1280; docked for the sidebar's empty lower half and the
   lone 导出报告 button row at 390.
2. Alignment 4: KPI dividers, table columns （工具/类别/调用次数/占比/失败） and
   bar starts all line up; search group sits far right with a large mid-row
   void at 1280.
3. Hierarchy 5: title → four large navy KPI numbers → ranking table reads in
   one glance; deltas and pills recede correctly.
4. Colour 4: deep-navy sidebar + blue bars + green/red/amber deltas are
   coherent and semantic （待停用 amber pill and bar); sidebar footer text is
   pale on navy, borderline contrast.
5. Typography 4: clear size steps, tabular-feeling numerals, readable table;
   delta/helper text is small.
6. Consistency 5: one radius/border language across strip, selects, pills,
   bars; line icons in nav, no mixed styles. Mobile keeps the same language.
7. Slop 5: no gradient hero, emoji icons, glow or filler; KPI block is an
   integrated divided strip, not a wall of identical floating cards.
8. Fitness 5: unmistakably a dashboard at dashboard density; at 390 the nav
   becomes a top bar, KPIs go 2×2, and the table drops 类别/失败 instead of
   squeezing — no overflow.

### X — 31/40 (dashboard)
1. Layout 4: even card gaps and a tidy filter bar at both widths; page ends
   around 70% of the 1280 viewport leaving a large dead band below.
2. Alignment 3: header title/export hug the viewport edges while cards,
   table and footer are inset further — left edges visibly disagree; table
   internals themselves align well.
3. Hierarchy 4: KPI numbers dominate, table is scannable; six table columns
   （含成功率/平均耗时） flatten the ranking story a little.
4. Colour 4: blue/grey with green/red deltas is coherent; KPI labels and the
   footer note are light grey, low contrast on white/grey.
5. Typography 4: readable scale and numerals; small muted labels as above.
6. Consistency 4: uniform radius, pills, bars and buttons throughout.
7. Slop 4: no gradient/emoji/glow, but four identical floating KPI cards,
   lavender category pills and generic blue bars are the standard template
   look.
8. Fitness 4: correct dashboard density; 390 reflows to 2×2 KPIs, wrapped
   filters and a reduced table without overflow, though the 占比 bar column
   gets narrow.

### Y — 35/40 (settings)
1. Layout 4: centred column, left nav + stacked section cards, calm spacing
   suited to settings; nav card ends early leaving empty space beneath at
   1280, and the bio textarea is mostly empty.
2. Alignment 4: form fields, labels and toggles share clean edges; the
   divider under the avatar row spans only part of the card width, a
   near-miss against the full-width divider below.
3. Hierarchy 4: 设置 title, account context line, section headings and bold
   field labels step down clearly; helper text recedes.
4. Colour 5: distinctive deep-teal accent carried through avatar, selected
   nav, toggles and outline button; contrast is comfortable everywhere.
5. Typography 4: generous line height for Chinese, limited scale, character
   count and hints legible; avatar hint wraps awkwardly at 390
   （不支持超过 2 MB split across lines).
6. Consistency 5: same card, input, button and toggle language at both
   widths; avatar stays circular on mobile.
7. Slop 5: no gradient, emoji, glow or filler copy; content is specific
   （上次保存时间， 字数计数）.
8. Fitness 4: reads as settings, not a landing page; 390 nav becomes a pill
   row and fields stack to one column with no squeeze beyond the avatar hint
   wrap.

### Z — 29/40 (settings)
1. Layout 3: desktop nav + cards are well spaced, but at 390 the avatar row
   is cramped and 更换头像 wraps onto two lines inside its button.
2. Alignment 4: desktop grid, two-column fields and toggle rows align
   cleanly; mobile button wrap breaks the row rhythm.
3. Hierarchy 4: title, section headings, bold labels and muted descriptions
   step down well, including 两步验证/登录密码 rows.
4. Colour 4: blue/grey palette is coherent with clear on/off toggle states;
   helper/description text is pale grey, low contrast.
5. Typography 4: readable sizes and line height; small muted descriptions
   as above.
6. Consistency 3: desktop components are uniform, but at 390 the circular
   avatar is squashed into a vertical ellipse — a visible rendering defect
   no other element shares.
7. Slop 4: no gradient/emoji/glow/filler, but generic blue-on-white cards
   and pills are template-standard.
8. Fitness 3: correct settings type and density on desktop; mobile remains
   usable and overflow-free, docked for the distorted avatar and wrapped
   button.

## Summary

W (36) > Y (35) > X (31) > Z (29). W and Y have a distinct, consistently
applied identity and clean mobile reflow; X is competent but generic with a
header/content edge mismatch; Z matches Y's structure on desktop but loses
points to the squashed mobile avatar and wrapped button.
