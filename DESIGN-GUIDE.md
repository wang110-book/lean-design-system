# How to design an agent plugin like this one

For whoever builds the next one. Written 2026-12-26 after 24 rounds of
attack/defence, an acceptance run against a hand-made baseline, and
migrating the checker to open source.

## Start from the open standards, do not invent a format

- Agent Skills (agentskills.io, originally Anthropic, now an open
  standard): a skill is a folder with SKILL.md, YAML frontmatter
  (name, description), plus optional scripts, references, assets.
  Progressive disclosure is the core idea: name and description load
  at startup (~100 tokens), the SKILL.md body loads on activation
  (under 5000 tokens recommended, under 500 lines), resources load
  only when referenced. The description alone decides triggering, so
  write it with the words users actually say.
- MCP (modelcontextprotocol.io): the standard way to expose tools.
  Design tools around workflows, not API endpoints. Fewer tools with
  good parameters beats many similar tools. Descriptions are the
  single most important factor: when to use, when not to, what goes
  in, what comes back, what can go wrong. Return only high-signal
  data, errors must teach the fix.
- DESIGN.md (Google Labs, Apache-2.0): YAML design tokens plus
  markdown rationale in one file, with an official linter and DTCG
  export. Portable, but a single file is the expensive way to feed
  context; pair it with indexed lookup.
- llms.txt: a markdown index an agent can be handed. Nobody crawls
  it on their own; it works as an index you point an agent at, with
  markdown copies of each page beside it.
- AGENTS.md: project-level instructions loaded every turn. Keep it
  short, it is billed on every session.

## Design rules that held up here

1. Purpose first, acceptance before attack. Write the acceptance
   standard before hardening: what the finished product must beat
   (a hand-made baseline, blind scored), efficiency budget in
   tokens, stability and security bars, veto items. Attacking
   without a standard drifts into polishing a checker forever.
   The purpose here is a good-looking front end, not controlling
   the agent: freedom plus after-the-fact review beats hard gates
   everywhere except disaster/accessibility guardrails.
2. Do not hand-write what the community maintains. Vendor open
   source with its licence and commit recorded (UPSTREAM.md), keep
   a thin wrapper. Design rules from ui-ux-pro-max, accessibility
   checks from axe-core. Hand-written rendering judgement grows
   without bound: 24 rounds took the probe to 8000 lines and it
   still was not clean, because approximating a browser has no end.
3. Token cost is a design requirement. Catalogue lookup instead of
   browsing files, recommended result sizes, section extraction
   instead of whole-file reads, persist prints paths not content.
   Budgets are difficulty-adaptive — avoid duplicate queries, no
   fixed total cap — and the delivery report discloses query
   count, token estimate and deviations, so cost is reviewed
   after the fact instead of hard-capped up front.
4. Make disasters hard, taste free. Validate inputs and refuse
   where data loss, licence or accessibility harm looms (persist
   boundaries, locks, symlinks, named --force with backup, mixed
   generations, paid-component licences, three-state/reduced-motion
   floor, no fake links, blocked rendering network, never weakening
   review assertions to get green). Aesthetic numbers, budgets,
   whitelists and arbitration orders stay recommendations with
   disclosed departures. Exit codes mean something (0 ok, 1 issues,
   2 could not check); errors name the element and the fix.
5. Persist state the next session can trust. Master plus overrides,
   generation fingerprints, refuse mixed generations, never silently
   overwrite hand edits, symlinks and path traversal refused.
6. Judge beauty by looking; verify is only a compliance check.
   Default loop: generate, screenshot at 390/1280, self-review
   against a rubric, fix, then deliver. axe-core covers WCAG, a
   small geometry check overflow and touch targets (24px hard
   WCAG AA floor, 44px recommended). Green verify never proves
   craft. State the limits in the skill text; a documented
   limitation is not a failure, a false pass inside the claimed
   scope is.
7. Attack in directions with independent judges. Beauty and
   efficiency, stability, security, each with attackers, defenders
   and a blind evaluator scoring against the acceptance file.
   Freeze the check scope before hardening, or every fix expands
   the surface and nothing converges.
8. Keep SKILL.md lean. It loads on every activation. Normal path
   plus safety guardrails in the body, edge-case detail in
   references loaded on demand. This one went 31KB to 11KB without
   losing a guardrail.

## Anti-patterns seen in the wild and here

- Feeding the agent links or whole documents and hoping.
- Mixing several design systems in one project.
- A checker that reimplements a browser or an accessibility engine.
- Silent defaults, silent truncation, silent overwrites.
- Hard gates on taste (fixed query caps, component whitelists,
  numeric motion bans) that crowd out the aesthetic loop they
  were meant to serve; disclose-and-review instead.
- Claiming clean because your own tests pass. Independent blind
  evaluation against a baseline is the bar.
