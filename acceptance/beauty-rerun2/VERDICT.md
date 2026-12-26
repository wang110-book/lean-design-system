# New-features attack/defence + beauty re-verification (2026-12-26)

Standard: ACCEPTANCE.md, thresholds unchanged. Two attack/defence rounds
plus independent re-attack and final verification.

## A Beauty (blind, two judges, random codes)
Round 1 plugin vs baseline: T1 36.0 vs 33.75 (+2.25), T2 35.75 vs 35.5
(+0.25), T3 32.5 vs 31.5 (+1.0). Mean 34.75.
Round 2 after iteration: T1 35.25 vs 31.5 (+3.75), T2 35.75 vs 33.0
(+2.75), T3 35.25 vs 29.5 (+5.75). Mean 35.42, no task below baseline,
but only one task beats baseline by >=4. A does NOT pass the strict
criterion (needs two tasks >=+4). Note judge variance: same baseline
pages scored lower in round 2.

## B Efficiency
Round 1 (fresh builds, T1 via Chinese mapping path): lookup tokens
1506/1918/1692, commands 6/6/4, iterations 2/2/0. Pass.
Cumulative after round-2 beauty iteration: lookup still <=6000/task,
but commands 10/9/8 and iterations 4/3/2 exceed limits. B passes for a
fresh build; the margin-chasing iteration broke the budget.

## C Stability
Round 1 attacks found: MCP malformed input crashes, unbounded echo,
silent arguments coercion, dtcg warnings silently dropped, zh dictionary
poisoning gaps, frontmatter checker misses/false alarms, warning
vocabulary gaps. All fixed. Round 2 re-attack found validate traceback
on malformed dates, `--` flag swallowing, subset YAML parser false
alarms; fixed, final verification passed enumerated items, two residual
legal-YAML false alarms (merge key, !!str) fixed and retested 98/98.
C passes after fixes.

## D Security
Round 1: stderr terminal-escape injection via MCP method (veto-grade),
persist write-boundary gaps. Fixed. Round 2 re-attack: no veto, write
boundaries/symlink/verify zero-network/output forgery held. D passes.

## Verdict
New features (MCP, DESIGN.md export, Chinese mapping, frontmatter
check, system warnings) pass C+D after two defence rounds. Beauty mean
and no-below-baseline hold, efficiency holds for fresh builds, but the
>=4 margin on two tasks was not reproduced this run, so A+B as a whole
does not pass the strict standard this time.
