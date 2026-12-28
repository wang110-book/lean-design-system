# Acceptance redo — run report 2026-12-27

Scope: rewrite the acceptance standard per `../../AUDIT-20261227.md`
§2/§7 item 6, ship a runnable score aggregator, define a holdout set,
and execute every machine-verifiable part available in this
environment. Old `acceptance/` evidence was not modified.

**Tree state warning:** HEAD is `4710bbf` with staged changes, and
other work lanes were actively editing the tree during this run
(SKILL.md went 12,097 → 11,885 bytes between 16:07 and 16:12 CST;
`scripts/_shared.py`, `INSTALL.md`, `LICENSE` appeared). All results
below are timestamped snapshots of a moving tree, not a verdict on a
frozen version. Under the new ACCEPTANCE.md method rule 1, no overall
pass can be claimed from this run.

## What changed

- `../../ACCEPTANCE.md` — full rewrite. Method rules: one version/one
  verdict, no cross-round splicing; iteration tasks ≠ acceptance
  tasks (holdout); fixed judge pool (≥3) + frozen prompt + raw scores
  archived before any verdict; pass line = paired difference
  significantly positive (95% CI entirely above 0), replacing
  "wins by ≥4"; equal baselines (same spec/states/effort); no
  self-scoring; costs from automatic tally, not self-report.
  §B accounting fixed: skill text + command outputs + files read +
  screenshot cost + output, per task, no amortisation, no exclusions.
  New sections: §F review module, §G recommend, §H native packaging
  (per-host, real environment, provenance), §I corpus update,
  §J self-consistency gate (own validate + tests must pass).
  §E craft now requires a baseline comparison. Old conclusions
  downgraded (see below); README wording problem stated in-file.
- `score.py` — reads raw judge scores (JSON/CSV), computes means,
  paired diffs, Student-t 95% CIs, §A verdict; `--costs` checks §B
  from a tally JSON. Exit 0 pass / 1 not pass / 2 input error.
- `holdout-tasks.md` — 3 frozen holdout tasks (H1 家庭药箱库存，
  H2 会议室预订时间轴， H3 定价页） with baseline/plugin build methods,
  judge procedure, run-directory layout.
- `example-scores.json`, `example-noisy-scores.json`,
  `legacy-beauty-scores.json` — aggregator inputs (see below).
- `evidence/` — raw command logs for everything run here.

## Verified (actually run, 2026-12-27 ~16:07–16:15 CST, Linux)

| Check | Result | Evidence |
|---|---|---|
| `design.py validate` (16:07) | **exit 1** — SKILL.md 12,097 > 12,000 cap | `evidence/validate.log` |
| `design.py validate` rerun (16:12, after parallel lane shrank SKILL.md) | exit 0, "local references ok" | `evidence/validate-rerun.log` |
| `search "dashboard spacing" --domain ux` | exit 0, 2 results | `evidence/search.log` |
| `search "看板 间距" --domain ux` | exit 0 | `evidence/search-zh.log` |
| `system "analytics dashboard" -p Smoke` | exit 0, recommendation + 3 contrast/brand warnings | `evidence/system.log` |
| `registries` | exit 0, 6 registries, licences checked 2026-12-25 | `evidence/registries.log` |
| `verify acceptance/plugin/t1-dashboard.html` | exit 1 — 1 issue: 5 fake links in nav at 390px (newer craft check vs old page) + hover-without-active warning | `evidence/verify-plugin-t1.log` |
| `verify acceptance/baseline/t1-dashboard.html` | exit 1 — 15 issues (labels, touch targets, silent buttons, axe contrast/select-name) | `evidence/verify-baseline-t1.log` |
| `recommend.py --help` | first attempt hung with no output (killed after >5 min; audit W8); rerun after parallel lane's fix: exit 0 with help text | `evidence/recommend-help.log` |
| `review.py --help` | exit 0, usage printed | `evidence/review-help.log` |
| `echo '{}' \| recommend.py` | exit 2, clean error message, no traceback | `evidence/recommend-empty.log` |
| `score.py --selftest` | OK — clear-win PASS, noisy NOT PASS, costs PASS | stdout in run transcript; rerun anytime |
| `score.py example-scores.json` | PASS (diff +4.67, 95% CI [+3.58, +5.75]) | `evidence/score-runs.log` |
| `score.py example-noisy-scores.json` | NOT PASS — diff +2.78 but CI [−0.17, +5.72] straddles 0 ("not established"); this is the 2026-12-26 noise shape the old ≥4 rule misjudged | `evidence/score-runs.log` |
| Legacy beauty rescore (below) | NOT PASS under new standard | `evidence/score-runs.log` |
| matching rescore | before 6/38, after 38/38, extended 1/16 → 14/16 → 16/16 — exactly as `matching/REPORT.md` claims | `evidence/legacy-rescore.log` |
| stability rescore | acceptance 40/40; round1 57/66 → 66/66; round2 50/53 → 53/53 — as reported | `evidence/legacy-rescore.log` |
| Full test suite | **29 tests, 19 ok, 9 failures, 1 error** (pytest not installed; `python3 -m unittest discover -s tests`) | `evidence/tests-full.log` |

Test failure breakdown (not fixed here — outside this lane's files):
8 failures are "Review dependencies missing" (Playwright/Pillow not
installed in this environment; review tests cannot run, and they fail
rather than skip); 1 error is `test_packaging` requiring a clean
`git diff` over packaged files, impossible on this dirty tree;
1 failure is `test_runtime.test_design_tools_and_settings_discovery`
(MCP result flagged isError) — cause not isolated; plausibly the
concurrent edits or the then-failing validate. §J therefore does
**not** pass on this tree snapshot.

## Legacy beauty scores under the new standard

`legacy-beauty-scores.json` transcribes the only archived independent
raw scores (`../beauty/judge1.md`, `judge2.md`; mapping from
`blind-mapping*.json`; T3 = v2 pages N/M, v1 R/Q excluded).
`score.py` result: plugin mean 34.67, baseline 31.33, paired diff
+3.33, 95% CI [+0.47, +6.20] — but **NOT PASS**: only 2 judges
(< 3 required), and T1/T2/T3 are development tasks, not holdout.
Per-task CIs with 2 judges are uselessly wide (e.g. T1
[−24.41, +26.41]). This is the honest residue of the old A verdict:
directionally positive, statistically and procedurally insufficient.

## Not verified (not run, and why)

- **Beauty/craft blind judging (§A/§E): not run.** No judge pool
  available to this agent (depth 2/2, cannot spawn independent
  judges; self-scoring is prohibited by the new standard). No scores
  were fabricated. Next step: build H1–H3 baseline+plugin per
  `holdout-tasks.md`, judge with ≥3 independent judges, aggregate
  with `score.py`.
- **§B efficiency tally: not run** — no build transcript to tally;
  `score.py --costs` is ready and self-tested.
- **§F review module end-to-end: not run** — Playwright/Pillow
  missing here; only `--help` and the missing-dependency failure mode
  observed. Seeded-defect/regression fixtures still to be frozen.
- **§G recommend query set: not run** beyond `--help` and empty-input
  rejection; frozen query set still to be defined.
- **§H native packaging: not exercised** — needs the user's real
  Codex/Antigravity/ZCode environments; untouched per instructions.
- **§I corpus update: not demonstrated** — update scripts were
  appearing from a parallel lane during this run; not evaluated here.
- **Windows behaviour**: not tested (Linux only); audit W1/W2 remain
  open in this report's scope.

## Difference from old conclusions

Old: "A+B+E pass on all three tasks… Plugin meets its purpose"
(`../landing-fix/VERDICT.md`), spliced across rounds/versions/judges.
New, and the only permitted wording for the old evidence (now in
ACCEPTANCE.md): *"In the 2026-12-26 development rounds, plugin pages
usually scored no worse than hand-written baselines (plugin means
roughly 33–35/40); beauty superiority was not established to a
statistical standard."* Matching/stability/performance engineering
evidence re-verified above stands as development evidence.
**README:** its acceptance section still points at ACCEPTANCE.md and
`acceptance/` without the downgrade caveat; ACCEPTANCE.md now states
this explicitly and is the authority until the README lane fixes the
wording. This lane did not edit README.
