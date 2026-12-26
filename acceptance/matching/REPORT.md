# Phase 2 — design recommendation acceptance

Windows, Python 3.12.10. The baseline is the unmodified checkout of
`aaec5f4081f840c4026de637d7d5cb296b658a93`. The runner invokes the real CLI in
a separate process per brief. No model is used to score the results.

| Cases | Baseline | First phase 2 run | After fixes |
| --- | ---: | ---: | ---: |
| [38 fixed briefs](cases.json) | [6/38](before.json) | 38/38 | [38/38](after.json) |
| [16 additional briefs](extended.json) | [1/16](extended-before.json) | [14/16](extended-initial.json) | [16/16](extended-after.json) |

The additional run missed two Chinese expressions of negation, “不能是深色” and “不想要暗色模式”.
The first produced a dark palette and the second triggered a spurious
conflict. Both are covered in the final run. The test set now includes
46 generation cases and 8 requests that should be declined or clarified.

## Scope of the score

These are targeted, developer-authored regression cases. Many were chosen
because the old version failed. They are not a blind sample or a measure of
general accuracy. Each accepted case must return a pattern, sections, named
style and background. The independent checks in [evaluate.py](evaluate.py)
use keyword patterns over the layout, optional style inclusions or exclusions,
an RGB light/dark threshold, and static-feedback text where required.
A rejected case must exit 1 with a diagnostic and no proposed layout.
Keyword tests can miss semantically poor answers or reject valid synonyms.
No screenshots, native UI behavior or aesthetic preferences were scored.

## End-to-end checks

- All 10 unittest groups in [test_runtime.py](../../tests/test_runtime.py)
  passed, including the 7 actual MCP tools, a rejected MCP request, no-write
  checks, Chinese multi-page overrides, no-motion CSS and DTCG durations,
  DESIGN.md export, concurrency and interrupted-write recovery.
- A dashboard persisted by the baseline had the Enterprise Gateway layout.
  An attempted extension by the new generator was refused with exit 2 and
  the master stayed byte-identical. A complete forced rewrite of the
  disposable project produced Analytics Dashboard.
- Each installed Windows client ran its own skill copy on an explicit request.

| Client | Brief | Pattern | Style | Background |
| --- | --- | --- | --- | --- |
| Codex CLI | saas dashboard analytics | Analytics Dashboard | Data-Dense Dashboard | #F8FAFC |
| Antigravity CLI | Rhino插件属性面板深色模式 | Plugin Panel / Property Inspector | Fluent 2 | #0F172A |
| ZCode CLI | 浅色的账户偏好设置，禁用动效 | Settings / Preferences | Minimalism & Swiss Style | #F0FDFA |

These CLI checks verify explicit use, not automatic discovery from an
unprompted conversation. The professional panel layout borrows a nearby
catalog entry for its palette and font choices. It does not render Rhino.

## Reproduction

Run in this checkout. Replace the first path argument after evaluate.py with
a separate checkout of the baseline to measure the original behavior. Keep
the result paths separate from the committed evidence.

```powershell
python -I -X utf8 acceptance/matching/evaluate.py . "$env:TEMP/lean-main.json"
python -I -X utf8 acceptance/matching/evaluate.py . "$env:TEMP/lean-more.json" extended.json
python -I -X utf8 tests/test_runtime.py
```
