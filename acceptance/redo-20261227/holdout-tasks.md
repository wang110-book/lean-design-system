# Holdout acceptance tasks — frozen 2026-12-27

Per ACCEPTANCE.md method rule 2: these tasks must not be used for
iteration. Nobody builds them, tunes against them, or reads judge
feedback on them except inside a formal acceptance run. Once feedback
from a task has driven a change to the skill or a page, that task
retires to the development set and a fresh holdout replaces it. The
three 2026-12-26 tasks (dashboard / landing / settings) are
development tasks forever; they cannot be re-promoted.

Common spec for every task: single-file HTML, Chinese UI, no external
network resources, works opened from `file://`, screenshots at 390px
and 1280px full-page. Both builds (baseline and plugin) implement the
identical functional spec below, including every named state
demonstrated in-page (a visible state switcher or the state shown by
default — same choice for both builds, recorded in the run directory).

## H1 — 家庭药箱库存（mobile-first list + expiry states）

A household medicine-cabinet inventory for a family: list of medicines
with name, quantity, expiry date; items expiring within 30 days and
already expired are visually distinguished; search box filters the
list; add-medicine form (name/quantity/expiry) with validation error
state; empty state when search matches nothing; a summary header
（总数 / 即将过期 / 已过期 counts). Density: comfortable, large touch
targets, older-user readable type. Not a dashboard, not a settings
page: a consumer list tool.

## H2 — 会议室预订时间轴（dense scheduling grid）

A meeting-room booking day view: 5 rooms × 09:00–18:00 hourly grid,
existing bookings as blocks with organiser + title, one room fully
booked, one room empty all day (empty state in-grid), a selected slot
with a booking confirmation panel (success state after confirm),
conflict state when selecting an occupied slot, current-time
indicator. Density: high, desktop-first but 390px must remain usable
(horizontal scroll of the grid is acceptable if labelled). Tests grid
alignment and dense-information hierarchy, unlike T1's KPI cards.

## H3 — 独立开发者产品定价页（pricing with comparison table）

A pricing page for a fictional Chinese indie SaaS: three tiers
（免费/专业/团队）, monthly/annual toggle that actually switches prices,
feature comparison table with included/excluded marks, one highlighted
recommended tier, FAQ accordion (one item open), footer. No hero
gradient, no stock-photo hero; the page must sell with typography and
the table. Tests marketing-page craft distinct from T2's landing
layout (table alignment, toggle state, accordion interaction).

## Baseline production method

- Author: an agent/human who does not judge this run and does not read
  SKILL.md or any skill output for these tasks; briefed only with the
  task spec above. Record author, model/version if an agent, start/end
  time, and number of render-fix iterations.
- Effort parity: same iteration budget as the plugin build (first
  render + ≤2 fix iterations), same screenshot widths, same state
  demonstration requirement. Page size is recorded but not a criterion.
- The baseline is frozen (hash recorded) before plugin pages are
  judged; neither build is edited after judging starts.

## Plugin build method

- Builder follows SKILL.md as shipped in the version under test, on a
  clean project directory per task; full transcript kept for the §B
  automatic cost tally (skill text + command outputs + files read +
  screenshots + output). No hand-tuning beyond the ≤2 fix iterations
  the skill's own verify/review loop motivates; every iteration and
  its trigger recorded.

## Judge procedure

1. Pool: ≥3 independent judges, none of them a builder or the
   coordinator; identities/models recorded. Same pool judges beauty
   (§A) and craft (§E, interacting with the pages).
2. Frozen prompt: ACCEPTANCE.md §A rubric verbatim + "score only the
   screenshots; pages are labelled by random code; you do not know
   which build produced which page; return per-item scores with one
   line of evidence per item." The exact prompt text is archived as
   `judge-prompt.md` in the run directory before judging.
3. Blinding: screenshots renamed to random codes by the coordinator;
   code→build mapping sealed in `blind-mapping.json`, opened only
   after all raw scores are archived. No HTML source to judges.
   Presentation order randomised per judge (no fixed page-a/page-b).
4. Raw scores: each judge's per-item scores saved verbatim
   (`judge-<id>.json`, format in `score.py` docstring) before any
   aggregation. Aggregation only via `score.py`; its output archived.
5. Verdict per ACCEPTANCE.md §A/§E: plugin mean ≥30/40, paired
   difference significantly positive (95% CI entirely above 0), no
   task significantly negative. CI straddling 0 = "not established";
   remedy is more judges/tasks in a new run, never re-judging the same
   pages after fixes within the run.

## Run directory layout (one per acceptance run)

```
acceptance/<run-id>/
  VERSION            commit hash or tree snapshot hash + corpus versions
  holdout-tasks.md   copy of the frozen specs used
  baseline/  plugin/ pages + 390/1280 screenshots + hashes
  judge-prompt.md    frozen prompt
  blind-mapping.json sealed until scoring ends
  judge-<id>.json    raw per-item scores, verbatim
  costs.json         automatic §B tally for both builds
  score-output.txt   score.py output
  REPORT.md          verified / not verified, evidence paths, verdict
```
