# Landing rerun verdict 2026-12-26

Plugin guardrails added first: system dual-primary warning (saturated
Primary + saturated Accent in distant hues), SKILL.md landing bullet
(neutral base, one accent, no gradient hero/pill walls/card walls),
craft-guide "Landing colour discipline" section routed via
`reference landing`. SKILL.md 11,988 bytes.

A beauty (two blind judges, means): T1 plugin 34.25 vs baseline 30.25
(+4.0), T2 new landing 31.5 vs 29.25 (+2.25), T3 33.25 vs 28.0
(+5.25). Plugin mean 33.0 >= 30, none below baseline, two tasks beat
baseline by >=4. A PASSES strict standard. Both judges flagged the
new landing's mobile header wrapping; desktop colour/hierarchy/AI-slop
scores 4-4.5.

E craft T2 (two evaluators, means): interaction 4.0, states 3.25,
perceived performance 4.0, motion/elevation 4.0, keyboard 3.75.
No item below 3, but only three items >=4 (need four). E FAILS
strictly for T2. Judge 1 applied stricter-than-guide criteria
(skeleton/empty on a landing page, paint-animation deduction);
judge 2 by the guide gave 4/4/5/4/4. Not re-judged or cherry-picked.
Real defects both noted: disabled button has no visual style,
preview fake links pollute tab order, mobile header wraps.

B efficiency fresh T2 build: lookup ~1,500 tokens (1 system + 1
landing search), wrapper commands 5 (system, search, verify x3
pages), fix iterations 2 (touch targets, heading order). Pass.

Verify: three plugin pages exit 0, zero false reds (warnings only).
Regression: CLI search/system/registries/reference/validate, MCP
initialize+tools/list, Chinese query translation, DESIGN.md export
all pass.

Overall: A+B pass, E narrowly fails on T2 this round; T1/T3 E from
craft-rerun unchanged. Plugin does not yet meet full A+B+E verdict.
