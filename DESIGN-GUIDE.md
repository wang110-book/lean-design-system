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
2. Do not hand-write what the community maintains. Vendor open
   source with its licence and commit recorded (UPSTREAM.md), keep
   a thin wrapper. Design rules from ui-ux-pro-max, accessibility
   checks from axe-core. Hand-written rendering judgement grows
   without bound: 24 rounds took the probe to 8000 lines and it
   still was not clean, because approximating a browser has no end.
3. Token cost is a design requirement. Catalogue lookup instead of
   browsing files, hard caps on result count and output size,
   section extraction instead of whole-file reads, persist prints
   paths not content. Measure lookup cost per task against a budget.
4. Make misuse hard. Validate inputs, refuse instead of silently
   defaulting, exit codes that mean something (0 ok, 1 issues,
   2 could not check), warnings on stderr, errors that name the
   element and the fix. A generator that never says no-match needs
   a wrapper that warns on mismatch and bad contrast.
5. Persist state the next session can trust. Master plus overrides,
   generation fingerprints, refuse mixed generations, never silently
   overwrite hand edits, symlinks and path traversal refused.
6. Verify with community tools, smoke-check the rest. axe-core for
   WCAG, a small geometry check for overflow and touch targets,
   screenshots for what neither can judge. State the limits in the
   skill text; a documented limitation is not a failure, a false
   pass inside the claimed scope is.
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
- Claiming clean because your own tests pass. Independent blind
  evaluation against a baseline is the bar.
