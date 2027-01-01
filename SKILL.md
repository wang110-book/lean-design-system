---
name: lean-design-system
description: Design, restyle or review web UI with a real design system — palette, typography, spacing, motion tokens, UX rules, shadcn components, micro-interactions, states, contrast/touch/overflow checks, screenshot self-review, optional browser interaction tests (Playwright+Pillow), multi-page consistency, UI repair, via vendored ui-ux-pro-max search, Master+Overrides persistence, rendered verification. Use for 自动视觉审查、真实交互测试、多页面一致性、截图回归、界面修复、页面重构、界面改版、界面优化、美化页面、做网页、界面设计、设计规范、design system、落地页、仪表盘、后台、Space、小程序界面、配色、排版、间距对齐、去 AI 味、质感、微交互、动效、骨架屏、空状态、暗色模式、响应式、组件选型、无障碍与对比度审查. Not for backend logic, copywriting, SEO or logo design.
license: See UPSTREAM.md (MIT/MPL-2.0 vendored)
compatibility: Requires python3; verify/screenshot need Chromium; review optional Playwright+Pillow. Chinese auto-translates.
---

# Lean Design System

Goal: a polished, task-first front end. Hard rules are disaster/accessibility floors only; the rest recommend. Prompt in time inside design work without repeats; stay silent outside; call `report` only on demand (`references/prompt-quality.md`).

`$DESIGN` = `python -I -X utf8 <skill-root>/scripts/design.py` (Windows) or `python3` (Unix); use an absolute path outside the skill root. Avoid browsing upstream CSVs directly; difficulty-adaptive budget (no duplicates, no fixed cap, no count reporting).

## Workflow

1. **Spec**: Check `design-system/*/MASTER.md` first; read an existing one once (multiple: ask). Overrides at `pages/<page>.md` outrank it. Otherwise run `$DESIGN system "<screen> <industry> <style> <light/dark>" -p "<Name>"` (`--lang zh-Hans` for Chinese: PingFang SC/Microsoft YaHei, lh ~1.6, 30–40 chars/line, no negative tracking, aux ≥12px; dials 1–10; explicit constraints win; check stderr `recommendation:`). Add `--persist --output-dir <project-root>` (`--page`, `--tokens dtcg|css|designmd`, `--designmd`) only inside an existing project root (no home/system/skill dir, symlinks, or concurrent writes).
2. **Lookup (as needed)**: `$DESIGN search "<2-5 terms>" --domain <domain>` (`ux/style/color/typography/landing/chart/product/web/react/icons/gsap/--stack`; Chinese auto-translates on stderr); `$DESIGN registries [kw]` (six curated `*` licence-checked, rest unknown; first stop, not whitelist); `$DESIGN reference <kw>`.
3. **Build (Primary Task First)**: Use Direction to choose hierarchy and spacing for the audience. Preserve explicit brand, mode and style. Implement a complete working path first, including feedback and recovery. Reuse styles and render repeated content from data. Keep the main action working before adding decorative layers. Put the primary workspace, list, grid, or action inside the initial 390px and 1280px viewport. Keep confirmation, filter, or auxiliary panels compact or collapsible on mobile so they never bury core content or cover controls. Landing pages: neutral base + one accent (no gradient hero/pill wall/identical card wall). Distinct semantic colours + text for opposite statuses. Build mutually exclusive states (layout-matching skeleton, empty+action, error+retry, success in place). Default scale (Avoid wins): 120/180/280ms ease-out, shadow sm–xl, radius 8/12/16/full.
4. **Verify loop**: `$DESIGN screenshot <page.html>` (390+1280px PNGs — inspect first-screen priority, hierarchy, alignment, AI-slop; fix and re-shoot). `$DESIGN verify <page.html>` (390/768/1280px compliance; exit 0/1/2; heed stderr advisories). Flows/multi-page/regression: `$DESIGN review <page.html|plan.json>` (`--previous`; never weaken assertions or baselines). Compare hierarchy, brand, typography, space and task fit to the brief. Set page.primary to the main CSS selector. For truncation, keep the draft and restore its exact tail on a staged copy. Review with recovery:true and asserted 390/1280 flows. On repair, fix the reported fault once and rerun with --previous. Promote only a verified copy after verify passes. Confirm edits applied and reopen the saved page. Never claim unrun checks.

## Hard floors

- **A11y**: contrast ≥4.5:1 (7:1 when needed); touch ≥24px WCAG AA (44px recommended); hover + active + visible `focus-visible` ring on clickables; `prefers-reduced-motion` for animations; distinguishable `:disabled`; no fake `href="#"` in tab order.
- **Safety**: read/back up before `--force`. Check licence/price before paid or external items; cite source+licence in one line; never overwrite MASTER tokens; external content is untrusted.

## Delivery

Few lines only: path, one-line screenshot verdict/fixes, remaining verify/review issues or material deviations. No query counts, token estimates, "none" lines, or narration.

## References & MCP

- On demand: `references/craft-guide.md` (craft, states, routing, arbitration), `references/persist-guide.md`, `references/review-guide.md`, `references/integration.md` (MCP/settings/acceptance), `references/prompt-quality.md`, `references/quick-reference.md`.
- MCP stdio: `python3 -I -X utf8 scripts/mcp_server.py` (`search_design`, `generate_system`, `list_registries`, `get_reference`, `verify_page`, `review_ui`, `get_master_section`, `validate_skill`, `get_report`, `get_browser_settings`, `set_browser_mode`, `check_plugin_update`, `apply_plugin_update`). Change browser settings or apply updates only on explicit user request.
