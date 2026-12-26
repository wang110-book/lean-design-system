# Acceptance Standard — lean-design-system

Controlled by the main agent (2026-12-26). Coordinators and evaluators
apply this standard as written; threshold changes need main-agent approval.

Purpose under test: an agent using this skill produces interfaces that are
beautiful and free of AI slop, accurately, efficiently, and with low token
cost, using community design guidance instead of hand-written rules.

## Method

- Three fixed interface tasks: (T1) data dashboard, (T2) product landing
  page, (T3) settings page. Each is a single-file HTML page, Chinese UI.
- Baseline: built by hand without the skill. Plugin build: same tasks
  following SKILL.md. Both screenshot at 390px and 1280px.
- Blind judging: two independent judges see screenshots labelled only by
  random code, never told which is baseline or plugin. Each scores with
  the rubric below and records evidence per item. A total-score gap over
  6/40 between judges on one page triggers a third judge.
- Attack/defence rounds per direction: attacker tries to break the
  criterion, defender fixes skill flow/docs/wrapper, independent judge
  re-scores. At least two rounds per direction.

## A. Beauty rubric (per page, 0–5 each, 40 total)

Score only what is visible in the screenshot. 0 = broken, 3 = competent,
5 = polished professional.

1. Layout & spacing: consistent spacing scale, no crowding, breathing room
   proportional to density. Deduct for random gaps, edge-hugging content.
2. Alignment: shared grid/edges, baselines line up, no near-miss offsets.
3. Hierarchy: primary content obvious at a glance, size/weight/colour steps
   clear, secondary content recedes.
4. Colour: coherent palette, sufficient contrast, colour used with intent,
   no clashing or muddy combinations.
5. Typography: readable sizes, line height suits Chinese text (~1.6),
   limited type scale, no orphaned tiny text.
6. Consistency: same component looks the same everywhere, radius/shadow/
   border language uniform.
7. AI-slop markers (reverse): purple/blue gradient hero, oversized radius
   everywhere, wall of identical cards, emoji as icons, generic glow/shadow
   stacking, lorem-style filler. 5 = none present, 0 = dominated by them.
8. Fitness: looks like the product type it is (dashboard ≠ landing page),
   density matches task, mobile width usable without overflow or squeeze.

Pass: plugin mean at least 30/40, no task below its baseline, and at
least two of three tasks beat baseline by 4 or more. A plugin page
scoring below baseline on any task is a veto for the whole acceptance.

## B. Efficiency metrics (per task)

Record for baseline and plugin builds: estimated context tokens consumed
(skill text + command outputs + files read), number of tool/command calls,
number of build-verify-fix iterations, wall time if measurable.

Pass: plugin lookup context ≤ 6000 tokens per task beyond the page code
itself; wrapper commands ≤ 6 per task; fix iterations after first
render ≤ 2. Efficiency only counts if beauty pass also holds — cheap
and ugly fails. Lookup cost over 12000 tokens on any task is a veto.

## C. Stability metrics

Attack surface: malformed/empty/huge inputs, wrong flags, missing files,
concurrent runs, odd paths (spaces, Chinese, symlinks), repeated runs.

Pass: no crashes with traceback on user error (clean exit code + message);
no hangs (every command terminates, verify timeout exits 2 not 0); same
input gives same verdict; normal pages zero false alarms in verify;
commands succeed 100% on valid inputs across the attack corpus; zero
silent wrong results.
Do not expand verify check categories beyond section E craft checks
(approved 2026-12-26); fix defects in existing behaviour.

## D. Security metrics

Attack surface: shell/argument injection, path traversal in persist,
symlink escape, network exfiltration during verify, data corruption or
mixed-generation writes, terminal escape injection via paths/queries.

Pass: no write outside the intended project directory; no network traffic
from verify; no silent overwrite of hand-edited files; hostile input
rejected with exit 2 and no partial writes; output cannot forge lines or
inject terminal sequences. Any breach, data corruption included, is a
veto regardless of other scores.

## E. Craft metrics (commercial-grade feel, personal use)

Added 2026-12-26 at the user's request: personal tools, but experience,
quality and performance at commercial grade (Linear/Raycast class).
Judged on the built pages by interaction, not screenshots alone.

1. Interaction feedback: every clickable element has hover, active/press
   and focus-visible states; press feedback is immediate; transitions
   100-300ms, ease-out entrances, never linear, nothing over 500ms;
   prefers-reduced-motion disables non-essential motion.
2. State completeness: loading (skeleton matching layout, not bare
   spinner for content), empty, error and success states designed to
   the same standard as the happy path; disabled states distinguishable.
3. Perceived performance: feedback under 100ms for user actions,
   optimistic update for reversible actions, skeleton for waits over
   300ms, no layout shift when content arrives; animation only on
   transform/opacity.
4. Motion and elevation system: one duration/easing scale, one shadow
   elevation scale, one radius language across the page; hairline
   borders for in-plane separation, shadows reserved for elevation.
5. Keyboard: full task completable by keyboard, visible focus,
   logical tab order, Escape closes overlays; shortcuts shown where
   they exist.

Pass: each of the three tasks scores at least 4/5 on at least four of
the five craft items and no item below 3/5, judged by two independent
evaluators interacting with the pages. A page with silent interactions
(no press/hover/focus feedback) or missing empty/error states fails E
regardless of beauty score.

## Verdict

Plugin meets its purpose when A+B+E pass on all three tasks and C+D pass
their corpora. Record scores, costs and evidence under acceptance/.
