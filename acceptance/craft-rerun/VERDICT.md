# Craft layer verdict 2026-12-26

E craft: PASS all three tasks (two judges, item means below).
A beauty round2: plugin mean 33.3 vs baseline 31.3; T1 +4.5, T2 -2.0,
T3 +3.5. A FAILS strict standard (T2 below baseline veto, only one
task beats baseline by >=4). Round1 A also failed (32.1, all tasks
below or near baseline); iteration removed gradients/pills/demo
switcher exposure and recovered T1/T3.
B efficiency fresh build: lookup ~1615-1791 tokens, commands 4-6,
iterations 1-2. Pass. Post-acceptance iteration extra.
Verify craft checks: attack1 30 pages all handled as designed;
attack2 51 pages converged from 39 missed + 3 false reds to
5 missed (declared unchecked: shadow/iframe/WAAPI/mid-width var/
JS-triggered var) + 1 warning + 0 false reds. Normal pages zero
false reds.
