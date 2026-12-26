# Windows runtime acceptance

Tested 2026-12-26 on native Windows with Python 3.12.10. The original CLI
filtered out the Python standard library, then failed on POSIX-only
subprocess and file-lock APIs once the import issue was isolated.

Run `python -I -X utf8 tests/test_runtime.py` from a full checkout. The
suite uses temporary projects with spaces and Chinese characters. It
exercises the actual CLI and stdio server, including all seven tools.

| Scenario | Observed result |
| --- | --- |
| Self-check and Chinese search | 12 domains, 23 stacks and reasoning data validated. 仪表盘 配色 maps to dashboard color palette. |
| Single and multi-page saves | Master, overrides, CSS, DTCG and DESIGN.md generated. A forced DESIGN.md update preserved the previous file in a backup. |
| Contention and recovery | A second writer refused while the first held the lock. Killing a multi-page writer left a journal. Incomplete recovery was refused and a covering force run restored matching generation markers. |
| Output boundaries | Writes inside the installed skill and through a Windows directory junction were rejected. |
| Stdio MCP | Initialization, discovery and seven tool calls passed, including reading a generated master and rendering an HTML page. |
| Browser | Playwright headless shell accepted the landing fixture and flagged the overflow fixture. Installed Chrome and Edge both reported the overflow at a measured 390 CSS pixels. |
| Client smoke | Codex CLI, Antigravity CLI 1.6.1 and ZCode CLI 0.18.4 returned the validation result and @magicui for the 动效 registry query with an explicit skill request. |

Full Chrome originally used a viewport wider than its requested mobile
window. The wrapper now uses a fixed viewport for full Windows browsers
and checks the reported inner width on every probe. The landing page
still has non-blocking interaction and contrast warnings.

These checks do not measure automatic skill selection, desktop GUI
interactions, visual quality, network isolation or performance. Historical
Unix attack reports were not rerun as part of Windows acceptance.
