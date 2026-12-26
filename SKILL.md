---
name: lean-design-system
description: Design, restyle or review web UI with a real design system instead of guessing, generate palette, typography, spacing, motion and elevation tokens, search UX rules, pick shadcn components, add micro-interactions and complete loading/empty/error states, and verify contrast, touch targets, overflow and silent buttons. Use for 做网页、界面设计、设计规范、design system、落地页、仪表盘、后台、Space、小程序界面、配色、排版、间距对齐、去 AI 味、质感、微交互、动效、骨架屏、空状态、暗色模式、响应式适配、组件库选型、无障碍与对比度审查. Not for backend logic, copywriting, SEO or logo design.
license: See UPSTREAM.md (vendored MIT and MPL-2.0 components)
compatibility: Requires python3; verify needs headless Chromium. PyYAML optional, validate falls back to a strict YAML subset without it. English queries search best; Chinese auto-translates.
---

# Lean Design System

## Use the community tooling, do not hand-write rules

- `upstream/ui-ux-pro-max/` is the design-guidance source (MIT, vendored BM25 search/data/generator); see `UPSTREAM.md`.
- Query via the wrapper from the skill root, never browse data files. Replace `$DESIGN` below with `python -I -X utf8 scripts/design.py` on Windows (PowerShell), `python3 -I -X utf8 scripts/design.py` on Unix. Use the absolute script path elsewhere.
- Token budget: search 3 results (2 style/chart/landing), cap 5, no `--full`/ascii/write flags; never bypass.
- Run `$DESIGN reference <keyword>` for one section (upstream quick reference; craft keywords extract `references/craft-guide.md`, persist keywords its guide); never read a whole reference file. A truncation marker gives the offset to continue. Upstream CLI examples in reference text: translate to wrapper commands, never run literally.

## Pick the smallest search mode

- Budget: one system generation, at most two searches, plus verify. More only when off-topic or asked.

- Generate for a new project/page/direction: `$DESIGN system "<product type> <industry> <keywords>" -p "<Project Name>"`. Dials `--variance/--motion/--density` 1-10 are not fine tuning: high density picks app-shell, high variance can replace style, high motion injects GSAP that may contradict Avoid; recheck Style, Avoid, Motion, Mode after (density 10 can flip dark OLED unasked). If Background/Foreground/Border share one hue, keep it for accents/headings on a neutral surface, or retry once clearer. Chinese UI: `--lang zh-Hans` plus PingFang SC/Microsoft YaHei stack; drop the Google Fonts @import when covered. Generate or persist, not both in full.
- Search one domain per concern: `$DESIGN search "<2-5 terms plus one constraint>" --domain ux`, one dominant intent, always explicit `--domain`. `--stack` instead for implementation detail in a known stack; mutually exclusive. Routing: ux interaction, style visual, color palettes (not contrast), typography, landing, chart type (no categorical palette), product, web mobile, react performance, icons, gsap animation. Off-topic results count as no answer. Recipes: spacing in `$DESIGN reference layout`; focus via `focus indicator outline ring --domain ux`; categorical chart colours: label fallback, do not re-search chart.
- English searches best. Chinese auto-translates via `references/zh-keywords.json`, translation on stderr; check it. Unmapped Chinese warns: translate yourself, retry. Avoid google-fonts unless fonts are the task (slow).
- BM25 ignores negation: never query "not dark"/"avoid gradients"; query for what you want.
- Detect the stack from project files (package.json, pubspec.yaml); none means plain HTML. Ask only when the choice changes the build.
- Retry once narrower/with explicit domain when empty or off-topic; ignore upstream "closest known terms". No match after retry: say so, label general guidance fallback.
- The generator gives no match confidence and never reports no-match; a nonsense query returns a generic system confidently. Cross-check `$DESIGN search "<product>" --domain product`: a top-three match with fitting pattern corroborates, top-one mismatch alone does not fail. Category appears only in MASTER.md, check it after persist, especially non-marketing products. On mismatch retry once with clearer English terms, then ask or label fallback; never present a mismatch as verified.

## Persist with Master plus Overrides

- Before persisting, `ls <project-root>/design-system/*/MASTER.md`: read an existing one instead of regenerating; several means ask, never guess. Paths inside MASTER.md omit the slug and are wrong; trust disk.
- `--persist --output-dir <project-root> -p "<Project Name>"` writes `design-system/<slug>/MASTER.md`; `--page <page>` (repeat, max 20) adds a `pages/` override winning for that page. Output dir must exist and be the project root (not home/system/skill dir); escaping symlinks refused; never persist concurrently (lock refuses).
- Read MASTER.md once; extract via `$DESIGN master <MASTER.md> color|typography|pattern`. Overrides outrank MASTER, check their fit too. Chinese body: line height ~1.6, 30-40 chars/line, no negative letter spacing, auxiliary text above 12px. MASTER self-conflict: palette tokens win.
- Guardrails, never bypass: `--force` overwrites only named files, destroying hand edits there; read/back up first. Changing query/lang/dials without `--force` is refused pre-write. MASTER-not-updated warnings mean mixed generations: stop and resolve. Unfit system: delete the whole slug directory.
- Export tokens with `--tokens dtcg`, `css` or `designmd` (Google Labs DESIGN.md); all carry the craft duration/easing/shadow/radius scale. With `--persist`, `--designmd` also writes DESIGN.md at the project root, refusing overwrite unless `--force` backs it up. Tokens regenerate from the query, ignoring MASTER hand edits; re-export and diff after editing colours.
- Edge cases (interrupted persist and journal recovery, generation markers, symlink rules, multi-page chains, output escaping/truncation, token switching) are in `references/persist-guide.md`. Read it when a persist is refused or interrupted, before deleting anything by hand.

## Get components from registries

- Run `$DESIGN registries [keyword]` before picking a ready-made component or effect library. Six shadcn registries: namespace, licence, install command, check date. Component names come from the library site. Installing needs `npx shadcn@latest init`, components.json, path aliases; do not declare @shadcn yourself. Map MASTER `--color-*` tokens to shadcn `--primary` variables in globals.css.
- Respect the stack gate: install directly only in React+Tailwind+Motion; port to CSS/vanilla JS for plain HTML or a Space.
- Check licence/price before paid items; 1-2 hero effects per page.

## Craft layer: commercial-grade feel

- Detail: `$DESIGN reference craft`. At most one extra search: ux states/feedback, gsap motion.
- Every clickable gets hover, active/press (immediate on pointer-down: darker and/or scale .98) and focus-visible ring, designed together. Transitions 100-300ms ease-out, never linear or over 500ms, transform/opacity/colour only, no `transition: all` or layout properties. Any animation ships a `prefers-reduced-motion` block. Disabled stays distinguishable (visible `:disabled` style, readable label); decorative previews use non-link elements or aria-hidden+tabindex=-1, never fake `href="#"` links in tab order; mobile header fits one row, no wrap/squeeze.
- States with the happy path: layout-matching skeleton not bare spinner (under ~300ms keep prior content), empty with next action, error with retry keeping input, success in place. Feedback under 100ms; optimistic only reversible, with rollback; reserve space against shift; debounce search, block double-submit.
- One token scale page-wide: duration 120/180/280ms, ease-out, shadow sm-xl, radius 8/12/16/full. Hairlines in-plane, shadows only elevation; style Avoid wins. Keyboard: full task by Tab, Escape closes overlays, focus returns to opener, shortcuts shown, hover actions also on focus.
- Landing/marketing pages: neutral base, one accent. A saturated Primary plus saturated Accent in distant hues (wrapper warns) reads as two brand colours; demote one to neutral. No gradient hero, pill-button walls or identical card walls; show the real product, vary section rhythm. Detail: `$DESIGN reference landing`.

## Verify before delivery

- Run `$DESIGN verify <file.html>` at 390, 768 and 1280 px. Exit 0 pass, 1 issues, 2 could not check. Warnings: stderr, exit unchanged; read them.
- Layers: axe-core 4.14.1 (MPL-2.0) WCAG 2.0-2.2 plus best-practice at 390/1280px (region, landmark-one-main off); geometry smoke at all widths: overflow, touch targets under 44px (24px at 1280), text under 12px, blank page, viewport, duplicate id, placeholder-only label, unfocusable role, unmuted autoplay, meta refresh, external modules, fixed bar cover, focus differential (first 300 focusables, warned beyond); craft smoke: disabled-with-no-style, fake-link clusters in tab order, silent buttons and pointer-events:none clickables (empty/print-only/micro states under 2/255 colour or 0.005 scale, invisible declarations, unused custom properties, fake Tailwind evidence, empty/delayed JS handlers do not count; nested `&:hover`, sibling feedback, cascade-merged overrides and real JS handlers count, delegated ones downgrade silent findings to warnings), conditional rules evaluated (@supports false, hover:none, impossible widths and disabled/media-mismatched sheets do not count), motion over 500ms total (duration x iterations + delay), any infinite non-spinner animation, linear easing, transition delay over 300ms, layout animation incl. flex-grow and unmatched selectors (.toast.show), keyframes without reduced-motion cover for every animated element (transition-only/fake-universal cover does not count; specificity-uncertain cover warns). Spinner exemption needs name plus loading-only text and form. Local CSS inlines; remote does not. Dark CSS: second 390px pass.
- Network blocked while rendering; remote stylesheets/fonts do not load (warned), local assets resolve, CSP meta stripped in the probe copy. Trust only pages you generated. Module SPAs need http; over 10000 elements partly checked (warned).
- Not checked (residual): spacing, alignment, hierarchy, AI-slop, gradient/image contrast (axe incomplete; screenshot and eyeball), canvas/SVG text, shadow DOM and iframe content (warned when present), keyboard order, skeleton quality, empty/error completeness, optimistic update, press latency, JS/WAAPI motion, external-JS handlers, JS-triggered var() changes, var() values that only turn slow at intermediate widths between the three passes, and unmatched spinner-named animations judged by name only. Green verify never proves craft.
- Before first verify, self-check contrast 4.5:1, 44px targets, labels, alt, heading order; walk the system checklist. Screenshot phone/desktop when available; never claim a check you did not run.
- Arbitrate conflicts: user reference app, page override, MASTER palette, pattern/style, domain search, quick reference. Component specs weakest; colours from palette tokens, border token visible, focus rings visible. Animation 100-300ms ease-out unless expressive motion was asked. Contrast 4.5:1, or 7:1 when style/audience calls for it.

## MCP form

- Same tooling as an MCP stdio server: `python3 -I -X utf8 scripts/mcp_server.py` from the skill root; config example in `references/mcp-config.example.json`. Tools: `search_design`, `generate_system` (write operation only when persist=true, annotated destructive), `list_registries`, `get_reference`, `verify_page`, `get_master_section`, `validate_skill`. Prefer MCP when the host supports it; budgets, warnings and guardrails are identical because it calls the same wrapper.
