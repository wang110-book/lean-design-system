# Acceptance Index

Directory index for fixtures, scoring tools, and archived verification reports.

## Active Fixtures & Scoring (referenced by automated tests)

| Path | Role |
| --- | --- |
| `ui-review.json` | Default multi-page browser review plan example |
| `probe-eval/` | Geometry/overflow/contrast fixtures used by `tests/test_runtime.py` and `tests/test_optimizations.py` |
| `landing-fix/` | Landing page compliance fixture used by `tests/test_runtime.py` |
| `repair/` | Deliberately broken multi-page review + repair workflow fixture |
| `redo-20261227/` | Holdout task definitions, hardened `score.py` aggregator (`1.8×` ratio, `≤6,000` overhead), and example score JSONs tested by `tests/test_hardening.py` |

## Latest v1.1.1 Verification

| Path | Role |
| --- | --- |
| `v1.1.1-20261228/SUMMARY.md` | Consolidated v1.1.1 summary: optimizations, `75/75` suite, `exp6`/`exp-v2` blinded results, and 3-platform plugin validation |
| `platforms/` | Cross-host Windows compatibility report and studio fixture |

## Historical Phase Archives

Kept as provenance for earlier development stages; do not mix scores across phases when computing acceptance verdicts (see `../ACCEPTANCE.md`).

- `baseline/`, `beauty/`, `beauty-rerun2/`, `craft-rerun/`, `landing-rerun/`, `matching/`
- `performance/`, `phase3/`, `plugin/`, `plugin-rerun/`, `plugin-v2/`
- `security/`, `stability/`, `windows/`
