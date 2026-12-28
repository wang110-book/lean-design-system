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
come from vendored axe-core, not hand-written rules. The project's own
code and documentation are MIT licensed (root LICENSE); vendored
components keep their own licences and licence files below.

## ui-ux-pro-max (vendored)

- Repository: https://github.com/nextlevelbuilder/ui-ux-pro-max-skill
- Commit: 6232af2d96dd32274d7fbbac67c3ae3f3fffc71d (vendored 2026-12-27)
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
- Pinned: axe-core is deliberately excluded from automatic corpus
  updates (scripts/update_corpus.py never touches upstream/axe-core
  and verifies its hash is unchanged across an update). Rule changes
  in a new axe release can flip verify verdicts, so upgrades are a
  reviewed, manual step.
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

- Index: https://ui.shadcn.com/r/registries.json (official registry
  directory; entries carry name, homepage, url template with {name},
  and description, but no licence information)
- Role: component libraries install through shadcn registry namespaces.
  references/registries.json records the six libraries the user picked,
  with licence notes checked 2026-12-25; those curated annotations are
  the licence-checked defaults and are never overwritten at runtime.
  @shadcn is the CLI built-in default registry and is not in the index.
- Runtime directory: scripts/registries_fetch.py fetches the index
  into a timestamped local cache (default 7-day TTL, --refresh to
  force, --offline to skip the network), merges it behind the curated
  six, and marks directory-only namespaces licence-unknown. Offline
  it serves the cache, or the curated six alone when no cache exists.
  Prefer the live index when a namespace fails to resolve, and recheck
  the curated licences when the recorded check date is over 180 days
  old, validate fails then.

## Automatic corpus updates

scripts/update_corpus.py keeps the ui-ux-pro-max snapshot current
without hand-copying. Run it when idle (manually or from a scheduler);
it is safe to run repeatedly and changes nothing when already current
or when the network is unavailable.

- `--check` reports the vendored commit (recorded above) versus the
  latest upstream `main` commit via the GitHub API. Exit 3 means an
  update is available, exit 0 means current or unreachable.
- Without flags (or with `--ref <sha>` to pin), it downloads the
  recorded and the new snapshot tarballs into a temporary directory,
  re-applies the local performance patches listed under ui-ux-pro-max
  above by diffing pristine-recorded against the vendored
  `core.py`/`design_system.py` and applying that diff to the new
  files with `git apply`. If a patch no longer applies, a stack is
  added or removed, or the upstream layout changed, it aborts and
  keeps the current corpus; those need a human wrapper update first.
- It then stages a full copy of this skill with the new corpus,
  recopies quick-reference.md with its attribution header, rewrites
  the pinned content hashes in the staged `scripts/design.py`
  (EXPECTED_HASHES quick-reference entry and EXPECTED_DATA_HASH;
  exactly one match each or abort), updates the commit line above in
  the staged copy, and runs validate, search, system and registries
  smoke checks plus tests/test_optimizations.py when present.
- Only when every check passes does it swap the live files
  (upstream/ui-ux-pro-max, references/quick-reference.md, and the
  commit/hash lines re-applied onto the live UPSTREAM.md and
  scripts/design.py so concurrent edits are not clobbered), keeping
  a `.corpus-backup-<timestamp>` copy for rollback. `--dry-run`
  stages and smoke-tests without swapping.
- axe-core is pinned and excluded (see its section); the script
  verifies the axe hash is unchanged across an update.
- Note: validate currently also gates SKILL.md size and the
  registries licence age, so an unrelated validate failure blocks a
  corpus swap by design. Fix that first, then re-run.
