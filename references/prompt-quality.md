# Prompt quality standard （提示质量标准）

Purpose: prompts exist so the agent makes a better design decision, not
so the tool looks quiet or busy. Each tool in its role: inside a design
task, prompt in time; outside design work, stay silent. **Reducing the
prompt count is never a goal.** Deleting a prompt that would change a
decision or prevent a mistake is a defect, exactly like spam is.

## The six tests every prompt must pass

A prompt (any `tip()` / `note()` / `warn()` line, MCP prompt block, or
SKILL.md instruction to speak up) is qualified only if all six hold:

1. **In role （本职相关）** — it fires only inside a design task, about
   the design work at hand. Backend/copy/SEO/logo work, other projects,
   and unrelated steps of the same session get silence.
2. **Decision-changing （影响决策）** — reading it would change what the
   agent does next, or prevent a concrete mistake (wrong palette applied,
   unmapped query trusted, licence assumed, MASTER silently mixed).
   "For your information" that changes nothing belongs in `report`.
3. **Before the decision point （时机）** — it arrives before the agent
   commits: translation before trusting results, palette conflict before
   writing CSS, licence staleness before installing, verify findings
   before declaring done. A correct prompt after the fact is a miss.
4. **One line, actionable （一行可执行）** — one line stating the fact
   and the action ("contrast 2.1:1, darken X or lighten Y"), not a
   lecture, not a bare error code, not multi-line dumps.
5. **No repeats （不重复）** — same kind aggregated with a count
   (`x20, e.g. …`), same text once per run. Aggregation must not hide
   distinct kinds: cap by kind, overflow goes to `report`, `--verbose`
   shows all.
6. **Right tier （分级正确）**
   - `tip()` — in-role, decision-changing, timely. Printed inline,
     recorded for `report`.
   - `note()` — summary/boilerplate/maintenance. Recorded only, pulled
     via `report`/`get_report` or `--verbose`. Never auto-reported.
   - `warn()` — disaster/blocking/accessibility floor. Always shown,
     never aggregated away, never downgraded to look quieter.

## Anti-standards (both directions fail)

- **Silencing to look quiet**: removing, downgrading or delaying a
  decision-changing prompt to reduce line counts =不合格. If a scenario
  in the matrix below stops prompting, that is a regression even if
  output got shorter.
- **Spam**: per-element repeats, no cap, multi-line dumps =不合格.
- **Context chatter （语境多嘴）**: prompting about a different page
  type/task than the current one (landing-page brand warning on a
  dashboard) =不合格， even if the fact is true.
- **Process reporting**: query counts, token estimates, deviation lists,
  "none" placeholders, running narration =不合格. Summaries are pulled
  via `report` on demand, never pushed.

## Measurable criteria (acceptance matrix)

Measured on a fixed scenario matrix with two halves:

- **Should-prompt scenarios** （该提示）: palette contrast/border/dual-
  brand (marketing context), translation mapping, unmapped Chinese,
  negation, missing `--domain`, `--lang` misuse, licence check stale,
  MASTER missing markers / mixed generation, `--force` overwrite,
  verify hard issues and each advisory kind, external stylesheet not
  loaded, review failure.
- **Should-stay-silent scenarios** （不该提示）: non-design task (skill
  not triggered / CLI not called), clean English search with domain,
  clean system generation, app-context dual-brand (note only),
  registries/reference/validate happy path, repeated identical prompt
  within one run.

Metrics and pass bars:

| Metric | Definition | Bar |
|---|---|---|
| Recall （召回率） | should-prompt scenarios that prompt in time / all should-prompt | 100% for warn-tier; ≥95% overall, every miss explained |
| False-positive rate （误报率） | silent scenarios that prompt / all silent scenarios | 0% warn/tip; note-only is not a false positive |
| Duplicate rate （重复率） | repeated identical lines / total prompt lines in a run | 0 within a run (aggregation counts as one) |
| Line-count guardrail | stderr lines per normal-flow command | guardrail only (system ≤6, search ≤3, verify advisory ≤13 kinds+summary); exceeding triggers review, **never** auto-deletion of prompts |
| Timeliness | prompt emitted before the decision it affects | checked per scenario; late = miss |

Line counts are a smoke alarm, not a score. A change that lowers line
counts by lowering recall fails acceptance. A change that raises line
counts by restoring a decision-changing prompt passes.

## How to apply

- Adding a prompt: name the decision it changes and the scenario that
  proves it fires; add that scenario to the matrix.
- Removing/downgrading a prompt: name why it no longer changes a
  decision, or which other prompt covers it earlier; matrix must stay
  green on recall.
- Re-run the matrix after any prompt change; record recall/false-
  positive/duplicate numbers with the change.
