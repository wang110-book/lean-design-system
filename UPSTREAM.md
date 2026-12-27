# Upstream sources

Design rules come from vendored community open source projects, keeping
their licences and attribution. Local additions include the workflow and constraint adapter
(`scripts/recommend.py`), the wrapper
(scripts/design.py including the verify geometry smoke, parameter
whitelist, token caps and persist safeguards), the MCP server
(scripts/mcp_server.py), SKILL.md, skill.yaml,
this file, references/registries.json, and the attribution header on
references/quick-reference.md. Design guidance data comes from upstream.
Local hand-written parts are the wrapper checks and thresholds (from
upstream priority rules), SKILL.md routing and arbitration notes,
reference aliases and registry summaries. Verify semantics and contrast
come from vendored axe-core, not hand-written rules.

## ui-ux-pro-max (vendored)

- Repository: https://github.com/nextlevelbuilder/ui-ux-pro-max-skill
- Commit: 5d580c32798bb449a667760551e4aeec8c257093 (vendored 2026-12-25)
- Licence: MIT, see upstream/ui-ux-pro-max/LICENSE
- Vendored: src/ui-ux-pro-max/data, src/ui-ux-pro-max/scripts (tests
  removed), the repository root LICENSE, and
  src/ui-ux-pro-max/templates/base/quick-reference.md as
  references/quick-reference.md with an attribution header
- Provides: BM25 search over 12 domains (style, color, chart, landing,
  product, ux, typography, icons, gsap, react, web, google-fonts) and 23
  stacks; design-system generation with Master plus page overrides
  persistence; DTCG and CSS token export; --lang for CJK font pairing.
  Upstream --preview, --rtl and --direction are intentionally not exposed
  through the wrapper.
- Local performance changes in two MIT Python files must be carried over
  when updating this snapshot. In `core.py`, the synonym prefilter shares
  word boundaries and checks CJK alternatives separately. Substitutions
  remain longest-first and BM25 skips zero-frequency contributions. In
  `design_system.py`, `persist_design_system` accepts optional keyword-only
  `page_content` for a workflow already resolved by the local adapter.
  Passing None keeps upstream page generation. For non-overwriting saves,
  `_write_persisted_file` skips the temporary write for existing targets
  while retaining exclusive publication for new files. Reapply these changes
  before testing an update, then run `tests/test_optimizations.py` and
  `acceptance/performance/compare_catalog.py` against the previous checkout.
- Update procedure:
  1. Back up the current upstream/ and references/quick-reference.md.
  2. Re-clone, copy data, scripts and LICENSE, delete files upstream
     removed instead of copying over them, remove __pycache__ and tests.
  3. Recopy quick-reference.md and re-add the attribution header.
  4. Diff upstream CLI flags, domains and stacks against the wrapper
     whitelist and its DOMAINS and STACKS tables, update them together.
  5. Update EXPECTED_HASHES and EXPECTED_DATA_HASH in scripts/design.py, run scripts/design.py validate, then smoke every command: search in
     two domains and one stack, system with and without --persist,
     registries, reference, verify on a good and a bad page.
  6. Update the commit and vendored date above. Roll back from the backup
     if any smoke check fails.

## axe-core (vendored)

- Repository: https://github.com/dequelabs/axe-core
- Version: 4.14.1 (vendored 2026-12-26 from the npm package, unmodified)
- Licence: MPL-2.0, see upstream/axe-core/LICENSE. File-level copyleft:
  the vendored file is distributed as-is with its licence text; do not
  modify axe.min.js, replace it wholesale on update instead.
- Vendored: axe.min.js (653,780 bytes) and LICENSE only, no other
  package files. SHA-256 of axe.min.js:
  29348999450cdf2849a8e70b7912fc2da85a849da39c0d0d5394f51d4a9ed95c
- Provides: WCAG 2.0-2.2 and best-practice accessibility rules for
  verify (contrast, labels, alt text, lang, heading order, aria,
  target size), injected into the page in headless chrome with the
  network blocked. The wrapper geometry smoke covers overflow, 44/24px
  touch targets, text under 12px and other items axe does not check.
- Update procedure: install the new axe-core npm package in a temp
  directory, copy its axe.min.js and LICENSE over upstream/axe-core/,
  update version, date and SHA-256 above, then run verify on a good
  and a bad page plus the acceptance cases. Roll back from the
  previous files if a smoke check fails.

## DESIGN.md format (referenced, not vendored)

- Repository: https://github.com/google-labs-code/design.md
- Commit: 326ec860e51fce0241ce4d750df0fe880a374759 (checked 2026-12-25)
- Licence: Apache-2.0
- Role: format reference only, and the format is alpha. The persisted
  MASTER.md from ui-ux-pro-max is plain markdown tables, not DESIGN.md
  YAML front matter, so do not run the DESIGN.md linter on it.
  `system --tokens designmd` exports a real DESIGN.md (YAML tokens plus
  rationale, values only from the generated system, unsupplied groups
  declared under omitted); `--designmd --persist` also writes it at the
  project root, refusing overwrite unless --force backs it up. Export
  verified 2026-12-26 with the official CLI
  (npx @google/design.md lint DESIGN.md): 0 errors, 0 warnings. Pin a
  version when it matters, npx floats to latest. On Windows the bin
  name can collide, the project documents a designmd alias.

## MCP protocol (implemented, SDK not vendored)

- Specification: https://modelcontextprotocol.io/specification/2025-06-18
  (also accepts 2025-03-26 and 2024-11-05 clients), MIT licensed spec.
- The official Python SDK (modelcontextprotocol/python-sdk) is not
  vendored: it is not installed on this machine and pulls pydantic plus
  a large dependency tree, while the stdio transport is
  newline-delimited JSON-RPC 2.0. scripts/mcp_server.py is a minimal
  stdlib implementation (initialize, notifications/initialized,
  tools/list, tools/call, resources/list, resources/read, ping; -32700/-32600/-32601/-32602 errors;
  notifications never answered; stdout protocol only). Design tools each
  invoke scripts/design.py with an argument list, never a shell, so
  wrapper guardrails, token caps and verify network blocking hold on
  the MCP path too. Revisit vendoring the SDK if HTTP transport or
  resources/prompts are ever needed.

## shadcn registry directory (referenced)

- Index: https://ui.shadcn.com/r/registries.json
- Role: component libraries install through shadcn registry namespaces.
  references/registries.json records the six libraries the user picked,
  with licence notes checked 2026-12-25. @shadcn is the CLI built-in
  default registry and is not in the index. Prefer the live index when a
  namespace fails to resolve, and recheck licences there when the
  recorded check date is over 180 days old, validate fails then.
