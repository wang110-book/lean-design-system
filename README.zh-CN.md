# Lean Design System

<p><a href="README.md">English</a> · <strong>简体中文</strong></p>

让 AI 写网页不再凭感觉——**先定统一设计规范，再写界面，最后用真实浏览器验收。**

![Lean Design System 概览](assets/showcase.png)

## 它能帮你解决什么问题？

- **告别“一眼 AI 模板味”**：不靠瞎猜配色和排版，自动生成统一色板、字号、圆角和动效规范（支持中文排版与从品牌色推导 OKLCH 明暗色阶）。
- **防止手机端乱版和看不清**：写完自动拉起无头浏览器，按 390 / 768 / 1280px 实测对比度、点击热区、元素遮挡和溢出。
- **多页面越写越统一**：设计规范落盘成 `MASTER.md` 和 CSS 变量，后面再加新页面直接沿用，不会每页一个风格。
- **省上下文、不拖慢对话**：设计语料和组件库按需检索，不往对话里塞大段规则书。

## 装完怎么用？直接对话即可

不用记命令，在你的前端项目里直接这样提需求就行：

- **做新页面**：「做一个社区小家电维修预约页，面向居民，浅色亲和风格，主色 `#2761D3`，手机和桌面都要好用。」
- **重构 / 美化旧页面**：「重构一下这个页面的界面和交互，保持风格统一，改完用浏览器视觉审查验收。」
- **体检并修复**：「检查 `index.html` 的对比度、手机适配和交互问题，发现硬伤直接修完复测。」

## 3 步安装（直接下载插件包）

前往 [GitHub Releases](https://github.com/wang110-book/lean-design-system/releases/latest) 下载对应压缩包并解压到稳定目录（**保留 `.agents` / `.codex-plugin` / `.zcode-plugin` 等隐藏目录**）：

| 包名 | 适用环境 | 说明 |
| --- | --- | --- |
| `lean-design-system-vX.Y.Z-windows-marketplace.zip` | Windows | 原生插件市场包（要求 `PATH` 中有 Python 3.10+ 的 `python`） |
| `lean-design-system-vX.Y.Z-unix-marketplace.zip` | macOS / Linux | 原生插件市场包（要求 `python3`） |
| `lean-design-system-vX.Y.Z-skill.zip` | 通用（Claude Code 等） | 独立 Skill 包（不含插件清单，需另行注册 MCP） |

安装步骤（装好后**重启或新开会话**即可使用）：

- **Antigravity**：安装解压根目录下的 `lean-design-system/` 子目录。
- **Codex**：添加包含 `.agents/plugins/marketplace.json` 的解压根目录作为本地市场，再安装 `lean-design-system`。
- **ZCode**：添加包含 `marketplace.json` 的解压根目录作为本地市场，再安装 `lean-design-system`。

设计生成、规范检索与基于 Chrome / Edge 的 `verify` 开箱即用；深度交互审查（`review_ui`）需另行按 [审查说明](references/review-guide.md) 安装可选的 Playwright + Pillow 环境。

---

## 命令行用法

在技能根目录执行：

```sh
DESIGN="python3 -I -X utf8 scripts/design.py"
$DESIGN search "仪表盘 配色" --domain ux                  # 中文自动翻译检索
$DESIGN system "saas dashboard analytics" -p MyApp      # 生成设计系统
$DESIGN system "saas dashboard" -p MyApp --persist --output-dir <项目根目录>
$DESIGN registries 动效                                  # 查询精选组件库
$DESIGN reference craft                                 # 读取单项参考规范
$DESIGN verify page.html                                # 浏览器合规健康检查
$DESIGN validate                                        # 自检
$DESIGN report                                          # 按需查看汇总提示
```

AI 会先读取操作手册 `SKILL.md`。影响当前决策的提示（翻译、推荐、配色与合规建议）会单行内联输出；汇总类说明默认记录在案，可通过 `design.py report` 或 MCP `get_report` 按需拉取。

## 仓库结构

| 路径 | 用途 |
| --- | --- |
| `SKILL.md`, `skill.yaml` | Agent Skill 入口文件与元数据 |
| `assets/logo.svg` | 共享 128×128 插件品牌图标（浅色/深色背景均清晰） |
| `scripts/` | CLI 入口（`design.py`）、MCP 服务（`mcp_server.py`）、意图路由（`recommend.py`）、排序检索（`retrieval.py`）、可选离线语义检索（`semantic.py`）、本地反馈记录（`feedback.py`）、OKLCH 品牌色（`color_science.py`）、审美规则（`aesthetics.py`）、浏览器审查（`review.py`, `review_probe.js`）、安装器（`install.py`）、语料更新（`update_corpus.py`）、组件库缓存（`registries_fetch.py`） |
| `references/` | 按需参考文档（`craft-guide.md`、`persist-guide.md`、`review-guide.md`、`integration.md`、`prompt-quality.md`、`quick-reference.md`、`registries.json`、`zh-keywords.json`） |
| `tools/package_skill.py` | 构建 `skill`、`--plugin` 和 `--marketplace` 三种分发压缩包 |
| `tests/` | 自动化回归测试套件（`unittest` 与 `prompt_matrix.py`） |
| `upstream/` | 内嵌的开源设计语料与 `axe-core`（详见 `UPSTREAM.md`） |
| `acceptance/` | 验收夹具、评分脚本与历史验收归档，见 [acceptance/README.md](acceptance/README.md) |

## 如何写需求匹配更准？

按「**页面类型 + 行业/受众 + 风格或硬约束**」描述即可，例如下面三个任务会得到完全不同的方案：

```powershell
python -I -X utf8 scripts/design.py system "SaaS analytics dashboard" -p Metrics
python -I -X utf8 scripts/design.py system "Landing page for a SaaS dashboard" -p Metrics
python -I -X utf8 scripts/design.py system "Rhino 插件属性面板，浅色，禁用动画" -p Modeler
```

第一条会给出筛选、KPI、趋势和下钻布局；第二条给出产品介绍落地页；第三条会给出分组参数、预览和应用/重置布局。显式页面类型优先于泛化产品默认值，指定风格与「禁用动画」等硬约束会直接覆盖默认参数。

传入 `--brand <#RRGGBB>`（或 MCP 参数 `brand`）可从现有品牌色推导 `50..950` OKLCH 色阶、交互态及通过对比度校验的明暗色板。传入 `--semantic` 或 `--rerank` 可在安装可选依赖时启用本地离线语义重排序（默认仅用标准库 BM25F）。

`v1.2.4` 起在生成方案与 `MASTER.md` 中加入了可选视觉方向说明；审查计划里可设置 `primary` CSS 选择器以核验主工作区在各视口下的位置与占比；响应截断时的接续修复流程见 [审查说明](references/review-guide.md#continued-drafts)。使用 `--force` 覆盖生成前请先阅读并备份现有文件。

## 真实浏览器视觉与交互审查

`verify` 负责合规检查（无障碍与几何边界），美观度需结合截图判断。默认交付闭环为 390 / 1280px 截图并对照需求与 `MASTER.md` 自检。需要更深入的交互测试、多页一致性与截图回归时，按 [审查说明](references/review-guide.md) 一次性安装可选环境后运行：

```powershell
python -I -X utf8 scripts/design.py review acceptance/ui-review.json
python -I -X utf8 scripts/design.py review acceptance/repair/review.json
```

第二个夹具为故意损坏的页面（预期退出码 1）。在临时副本中修复后可加 `--previous <report.json>` 复测。报告与截图在 Windows 下保存于 `%LOCALAPPDATA%/lean-design-system/reviews/`，其他系统在 `~/.cache/lean-design-system/reviews/`。

## 本地插件市场与三平台打包

在干净的 Git 工作区下可构建三种分发包（`dist/` 已在 `.gitignore` 中排除）：

```powershell
python -I -B -X utf8 tools/package_skill.py dist/skill.zip
python -I -B -X utf8 tools/package_skill.py --plugin dist/plugin.zip
python -I -B -X utf8 tools/package_skill.py --marketplace dist/market.zip
```

插件包同时包含三家宿主的官方规范清单与共享图标 `assets/logo.svg`：

- **Antigravity**：根目录 `plugin.json` + `.antigravity-plugin/plugin.json`（含 `displayName`、`logo`、3 条 `suggestedPrompts`）与 `mcp_config.json`（服务名 `ui`）。
- **Codex**：`.codex-plugin/plugin.json`（含 `license`、`keywords`、`interface` / `composerIcon` / `defaultPrompt`）与 `.codex-plugin/mcp.json`（服务名 `lean-ui`）。
- **ZCode**：`.zcode-plugin/plugin.json`（含 `description_i18n`、`license`）与 `.zcode-plugin/mcp.json`（服务名 `lean-ui`）。

更新后请开启新会话。若此前已单独装过独立 Skill 和 MCP，建议只保留原生插件那一套（Codex / ZCode 使用 `lean-ui`，Antigravity 使用 `ui`）。

## 浏览器检查设置

在对话中说「打开设计检查设置」，支持 MCP Apps 的宿主会内嵌展示设置面板，可在**串行**（默认）与**并行**之间切换并保存；普通 MCP 客户端可直接调用 `get_browser_settings` 和 `set_browser_mode`。详见 [集成说明](references/integration.md)。

## 仅安装 Skill 与 Windows 说明

- **仅安装 Skill**：将 skill-only ZIP 中的 `lean-design-system/` 解压到宿主技能目录（如 `~/.claude/skills/lean-design-system/`），需 Python 3.10+，`verify` 需本机已装 Chromium / Chrome / Edge。
- **Windows（PowerShell）**：若 `python` 会打开微软商店，请改用 `py -3` 或 `python.exe` 绝对路径。可用 `$env:DESIGN_CHROME = 'C:\Program Files\Google\Chrome\Application\chrome.exe'` 指定浏览器路径。仅用于受信任的本地 HTML。
- **完整回归测试**：`python -I -B -X utf8 -m unittest discover -s tests -v` 与 `python -I -B -X utf8 tests/prompt_matrix.py`。

## MCP 服务

`scripts/mcp_server.py` 是标准 stdio MCP 服务（协议 `2025-06-18`），独立客户端配置示例见 `references/mcp-config.example.json`。

最新综合验收摘要：[acceptance/v1.1.1-20261228/SUMMARY.md](acceptance/v1.1.1-20261228/SUMMARY.md)（总索引：[acceptance/README.md](acceptance/README.md)），质量与成本门槛见 [ACCEPTANCE.md](ACCEPTANCE.md)。

## 相关文档

- `SKILL.md` — AI 操作手册与触发描述
- `ACCEPTANCE.md` — 质量标准与通过门槛
- `DESIGN-GUIDE.md` — 插件设计指南
- `UPSTREAM.md` — 内嵌开源组件来源、协议与更新方式
- `acceptance/` — 验收夹具与证据归档（运行时不需要）

## 开源协议

本项目自有代码与文档见 [LICENSE](LICENSE)。内嵌组件保留各自协议：`ui-ux-pro-max`（MIT）与 `axe-core`（MPL-2.0），详见 `UPSTREAM.md` 与 `upstream/` 下各协议文件。
