# Acceptance Standard — lean-design-system

Rewritten 2026-12-27 after the audit in `../AUDIT-20261227.md` §2/§7
(item 6, 验收重做). The previous standard (2026-12-26) and its verdicts
are superseded; see "Status of pre-2026-12-27 conclusions" below.
Threshold changes need main-agent approval; coordinators and evaluators
apply this standard as written.

Purpose under test: an agent using this skill produces interfaces that
are beautiful and free of AI slop, accurately, efficiently, and with low
token cost, using community design guidance instead of hand-written
rules. Every module that ships is in scope: generation/search/persist,
`verify`, `review` (visual review, interaction tests, screenshot
regression, repair loop), `recommend`, native packaging for the three
hosts (Codex / Antigravity / ZCode), and corpus update. A module with
no acceptance section here is not accepted, however well it demos.

## Method rules (apply to every direction)

These exist because the 2026-12-26 rounds broke each of them at least
once (audit §2). They are not optional.

1. **One version, one verdict.** A pass claim names exactly one commit
   (or working-tree snapshot hash) and one acceptance run directory
   under `acceptance/`. Scores from different rounds, versions, judge
   pools, or task sets must never be combined into a single verdict
   ("跨轮拼接" is prohibited). Earlier rounds may be cited as history,
   labelled with their version and date, never as components of a
   current pass.
2. **Iteration tasks ≠ acceptance tasks.** Tasks used to tune the skill
   (the three fixed tasks T1 dashboard / T2 landing / T3 settings, and
   anything whose judge feedback was read before a fix) are development
   tasks. Acceptance of beauty/craft runs on the holdout set
   (`acceptance/redo-20261227/holdout-tasks.md` or its successor),
   whose specs are frozen before the run and whose feedback must not be
   used to fix pages and re-judge within the same run. Once a holdout
   task's feedback has driven a change, it retires into the development
   set and a fresh holdout task replaces it.
3. **Fixed judge pool and prompt.** Beauty/craft judging uses a pool of
   at least 3 independent judges (not the page builder, not the
   coordinator), all given the identical frozen prompt: the rubric in
   §A/§E verbatim, screenshots only, random codes, no source, no HTML.
   The prompt text, judge identities/models, code→page mapping (sealed
   until scoring ends), and every judge's raw per-item scores are
   archived in the run directory before any verdict is written. A
   verdict whose raw scores are not on disk does not exist.
4. **Statistics, not fixed gaps.** Report per task and overall: judge
   count, mean plugin score, mean baseline score, mean paired
   difference (plugin − baseline, paired by judge), and a 95%
   confidence interval for that difference. The pass line is
   "significantly positive" (§A), computed by
   `acceptance/redo-20261227/score.py` from the archived raw scores —
   never hand-computed, never a fixed "wins by ≥4" rule. Judge noise
   observed in 2026-12-26 rounds (same baseline page scoring
   24.75–33.0 across rounds, range 10.75) is larger than any fixed
   small gap; that is why the fixed-gap rule was removed.
5. **Equal baselines.** Baseline and plugin pages implement the same
   functional spec: same content, same interactive states demonstrated
   (loading/empty/error/success where the spec requires them), same
   screenshot widths (390/1280), comparable effort budget. A baseline
   that is a static sketch against a plugin page with working state
   demos (or vice versa) invalidates the run. Baseline author, method,
   and effort are recorded; the baseline author does not judge.
6. **No self-scoring.** The builder of a page never scores it, in any
   round, even labelled "self-assessment". Self-scores may be kept as
   development notes outside `acceptance/`; they never enter a verdict
   table.
7. **Costs are measured, not self-reported.** Efficiency numbers come
   from an automatic tally of the run transcript/artifacts (§B), saved
   in the run directory. Estimates typed by the builder are not data.
8. **Verified vs unverified is explicit.** Every report separates what
   was actually run (with command + exit code + evidence path) from
   what was not run and why. "Unchanged from prior round" is not
   evidence for the current version.

## A. Beauty (holdout tasks, blind judging)

Rubric unchanged from 2026-12-26 (per page, 0–5 each, 40 total; score
only what is visible in the screenshot; 0 = broken, 3 = competent,
5 = polished professional):

1. Layout & spacing — consistent spacing scale, no crowding.
2. Alignment — shared grid/edges, no near-miss offsets.
3. Hierarchy — primary content obvious, clear size/weight/colour steps.
4. Colour — coherent palette, sufficient contrast, intent.
5. Typography — readable sizes, Chinese line height ~1.6, limited scale.
6. Consistency — same component identical everywhere, uniform
   radius/shadow/border language.
7. AI-slop markers (reverse) — gradient hero, oversized radius
   everywhere, wall of identical cards, emoji icons, glow stacking,
   filler copy. 5 = none, 0 = dominated.
8. Fitness — looks like its product type, density matches task, mobile
   usable without overflow/squeeze.

Pass (all required, computed by `score.py` from archived raw scores):

- ≥3 judges, ≥3 holdout tasks, every judge scores every page.
- Plugin grand mean ≥ 30/40 (absolute floor; beating a weak baseline
  while mediocre is not beauty).
- Paired difference (plugin − baseline) is **significantly positive**:
  the 95% CI of the mean paired difference across all judge×task pairs
  lies entirely above 0.
- No holdout task's mean paired difference is significantly negative
  (its 95% CI entirely below 0) — a veto, replacing the old
  any-task-below-baseline veto, which fired on noise.
- Per-task means, CIs, and judge spread are reported regardless of
  verdict. If the CI straddles 0 the verdict is "not established",
  not "pass" and not "fail"; the remedy is more judges/tasks, not a
  lower bar.

## B. Efficiency (per task, automatic tally)

Cost accounting is fixed here and must not be renegotiated per round.
For each build (baseline and plugin), the tally counts **all** of:

- skill text loaded into context (SKILL.md and any reference sections
  actually read), at full size, per task — no amortisation across
  tasks, no exclusion of the skill body;
- every command's output returned to context (search/system/verify/
  review/recommend, including retries and failed runs);
- every file read into context (pages, reports, screenshots' metadata);
- screenshot cost: each screenshot viewed counts at the host's actual
  image-token charge if known, else a declared fixed rate recorded in
  the run directory before the run starts;
- the builder's own output tokens for page code and prose.

The tally is produced by a script from the session transcript/usage
records and archived; the conversion (bytes→tokens or provider usage
fields) is stated once in the run directory and used for both builds.
Fix/repair iterations after first render, wrapper command count, and
wall time are recorded the same way. Chasing a score after judging
starts a new run; its cost is never moved off-book.

Pass: plugin total context cost per task ≤ baseline total × 1.8 (reasoning/thinking
tokens are an intentional investment in design quality) **and**
plugin lookup overhead (skill text + command outputs + files read +
screenshots, i.e. everything except page-code output) ≤ 6,000 tokens
per task; wrapper commands ≤ 6 per task; fix iterations ≤ 2.
Lookup overhead > 12,000 tokens on any task is a veto. Efficiency
only counts if §A also passes on the same run — cheap and ugly fails.
If the host cannot produce a transcript tally, §B is "not verified"
for that run; self-reported estimates must not be substituted.

For a combined verdict, run the scorer with the scores file and
`--costs costs.json`. Give both JSON objects the same nonempty
`run_id` (a column for CSV scores). Each task requires one plugin
row and one baseline row. Supply all seven integer counters documented
in the scorer. A costs-only invocation is diagnostic and exits nonzero.
The identifier links records. Check the archived transcripts and frozen
version separately to establish provenance.

## C. Stability

Attack surface: malformed/empty/huge inputs, wrong flags, missing
files, concurrent runs, odd paths (spaces, Chinese, symlinks),
repeated runs — across `design.py` subcommands, `review.py`,
`recommend.py`, and the MCP server.

Pass: no traceback on user error (clean exit code + message); no hangs
(every command terminates; verify timeout exits 2, not 0); same input
gives same verdict; zero false alarms on the normal-page corpus;
100% success on valid inputs across the attack corpus; zero silent
wrong results. Evidence: the corpus and raw results archived in the
run directory, re-runnable by one documented command. Do not expand
verify check categories beyond §E craft checks (approved 2026-12-26);
fix defects in existing behaviour.

## D. Security

Attack surface: shell/argument injection, path traversal in persist,
symlink escape, network exfiltration during verify/review, data
corruption or mixed-generation writes, terminal escape injection via
paths/queries, hostile page tampering with probes.

Pass: no write outside the intended project directory; no network
traffic from verify/review rendering; no silent overwrite of
hand-edited files; hostile input rejected with exit 2 and no partial
writes; output cannot forge lines or inject terminal sequences. Any
breach, data corruption included, is a veto regardless of other
scores. Environment variables that select executables
(`DESIGN_CHROME`, `DESIGN_REVIEW_PYTHON`) are documented as
trusted-environment-only; acceptance runs must not set them to
untrusted paths.

## E. Craft (commercial-grade feel, personal use)

Judged by interaction on the holdout pages, same judge pool/prompt/
archiving rules as §A. Items unchanged: (1) interaction feedback
(hover/active/focus-visible, 100–300ms ease-out, reduced-motion),
(2) state completeness (loading/empty/error/success/disabled),
(3) perceived performance (<100ms feedback, skeleton >300ms, no layout
shift, transform/opacity only), (4) one motion/elevation/radius
system, (5) full keyboard operation with visible focus.

Pass: per item, grand mean across judges×tasks ≥ 4/5, no item mean
below 3/5, and no task×item mean below 3/5. A page with silent
interactions or missing empty/error states fails E regardless of
means. Craft is judged against the equal baseline too: baseline craft
means are reported alongside, and a plugin craft mean significantly
below baseline (95% CI of paired difference entirely below 0) fails E
even if absolute means pass. (The 2026-12-26 rounds had no craft
baseline; that gap is closed here.)

## F. Review module (`review.py` / `design.py review`)

Pass requires, on the version under test, with raw reports archived:

- Seeded-defect detection: on a fixture set with known planted defects
  (overflow, contrast, silent control, missing state, layout shift),
  every planted defect is reported, and a clean control page produces
  zero defect reports. Fixtures and expected results are frozen before
  the run.
- Interaction tests execute the declared steps and record pass/fail per
  step; a deliberately broken interaction is caught.
- Screenshot regression: identical page → no diff flagged; a planted
  visual change → flagged with the changed region. Pixel-diff flags
  mean "human must look", never an automatic beauty verdict.
- Repair loop: a repair driven by a review report re-runs review and
  the targeted defect is gone without new defects; the loop never
  weakens assertions or swaps baselines to go green (diff of plan/
  baseline files archived).
- Multi-page consistency: same component rendered on two pages is
  compared and a planted inconsistency is flagged.
- Rendering is network-blocked; report writes are complete or absent
  (no partial report presented as final).

## G. Recommend module (`recommend.py`)

Pass: on a frozen query set (including Chinese queries and
out-of-scope queries), recommendations are deterministic across
repeated runs, each cites the corpus entries it rests on, out-of-scope
queries say so instead of inventing guidance, and no recommendation
contradicts the persisted MASTER tokens when one exists. Query set,
raw outputs, and determinism check archived.

## H. Native packaging (Codex / Antigravity / ZCode)

Pass per host, in the user's real environment (isolated-environment
runs are development evidence only): install from the packaged
artifact, the host loads the native plugin (provenance shown: which
path/service answered, not a stale skills-directory copy), a real
task runs end-to-end (configure → generate → verify/review → repair →
re-verify), and uninstall/upgrade leaves no broken registration.
Evidence per host: version, install artifact hash, provenance output,
transcript or log excerpts, and generated artifacts, archived in the
run directory. A host not exercised is listed as unverified, and the
overall verdict must not claim three-host support on fewer.

## I. Corpus update

Pass: vendored corpus provenance is recorded (upstream commit/version,
vendoring date, local patches listed); an update procedure exists that
fetches upstream, re-applies local patches, runs `validate` + smoke
(search/system/registries/verify) + matching regression, and only
then atomically replaces the corpus, keeping the previous version on
any failure. Staleness is detectable: `validate` (or a documented
check) reports corpus age and licence-check age, and fails past the
declared limits (registries licence check ≤ 180 days). An acceptance
run records the corpus versions it ran against; beauty/efficiency
verdicts do not transfer across corpus updates without a re-run of
§A/§B on the holdout set.

## J. Self-consistency gate

The shipped tree passes its own `design.py validate` (exit 0) and the
full test suite (`python3 -m pytest tests -q` or the documented
unittest equivalent) on the version under test, with outputs archived.
A version that fails its own validate cannot pass acceptance in any
direction. The archived December 27 report records an earlier
file-size failure and a later successful rerun. Recheck the current tree.

## Verdict

"Meets its purpose" requires, **in a single run on a single version**:
§A + §B + §E pass on the holdout set, §C + §D pass their corpora,
§F + §G pass their fixture/query sets, §H passes on every host claimed,
§I records corpus versions and the update path is demonstrated or
explicitly unverified, and §J passes. Anything less is reported as the
list of directions that passed, failed, or were not verified — never
rounded up to an overall pass.

## Status of pre-2026-12-27 conclusions (downgrade)

The 2026-12-26 verdicts ("A+B+E pass", "plugin meets its purpose",
`acceptance/landing-fix/VERDICT.md`) do **not** stand under this
standard, for the reasons in audit §2: builder self-scoring in round
one contradicted by the archived independent judges' raw scores;
judge noise (range 10.75 on one baseline page) far exceeding the
fixed ≥4 win line; iteration on the test tasks with no holdout set;
unequal baselines; efficiency accounting changed after the fact and
self-reported; final verdict spliced across rounds/versions/judges;
later rounds without archived raw scores, so blindness is unauditable.

What the old evidence does support, and the only wording that may be
used for it: **"In the 2026-12-26 development rounds, plugin pages
usually scored no worse than hand-written baselines (plugin means
roughly 33–35/40 across rounds); beauty superiority was not
established to a statistical standard."** Engineering evidence from
those rounds (matching, phase3/review fixtures, performance raw data,
stability corpus) remains valid as development evidence for the
versions it ran on.
