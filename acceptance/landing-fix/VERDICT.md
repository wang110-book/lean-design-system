# Landing fix verdict 2026-12-26

Three defects fixed, guardrails landed in the plugin first: craft-guide "Header,
disabled, decorative previews" section; SKILL.md craft bullet
(11,893 bytes); verify craft smoke now flags disabled-with-no-style
(computed-style differential on controls the page actually disables,
found via markup or id assignment) and fake-link clusters
(href="#" 3+ in one container in tab order; lone fake link warns).
Pre-fix T2 flagged all three classes; T1/T3 zero false reds.

Page fixes (t2-landing.html only): mobile header one row
(nowrap logo/login/CTA, tighter gaps, 44px login target kept),
.btn:disabled visible style, preview sidebar and footer fake links
became spans, logo points at #top. Verify three pages exit 0.

A beauty T2 re-judged blind (two new judges, page-a plugin /
page-b baseline): plugin 35.0 and 35.0, baseline 24.0 and 25.5.
T2 mean 35.0 vs 24.75 (+10.25). With T1 +4.0 and T3 +5.25 from
landing-rerun, plugin mean 34.2, none below baseline, three tasks
beat baseline by >=4. A PASSES.

E craft T2 (means): interaction 4.0, states 4.75, perceived
performance 4.25, motion/elevation 4.75, keyboard 4.0. All five
>=4 (need four, none below 3). E PASSES for T2; T1/T3 E from
craft-rerun unchanged (all items >=4).

B efficiency from landing-rerun fresh build stands (~1,500 lookup
tokens, 5 wrapper commands, 2 fix iterations).

Regression: validate, Chinese search translation, reference craft,
registries, system warnings, DESIGN.md export, MCP
initialize+tools/list all pass.

Overall: A+B+E pass on all three tasks, C+D from prior rounds
unchanged. Plugin meets its purpose under ACCEPTANCE.md.
