# Changelog

## v1.3.3

- 精简前端控制台（`scripts/settings.html`）：移除「版本更新」与「宿主适配」两个冗余标签页，收束为聚焦的单栏工作台（「设置与诊断」），保留右上角「检查更新」弹窗入口与全部诊断功能。

## v1.3.2

- 彻底重构前端设置与更新页面（`scripts/settings.html`）为商业级双栏桌面工作台（对齐 `e2e-suite` 视觉规范）：冷中性灰基底 + 品牌青色（`#0f766e` / Dark `#2dd4bf`）、56px 紧凑顶栏、264px 粘性左轨、移动端凹槽分段导航（`设置` / `版本更新` / `宿主适配`）与 `≥44px` 触控高度。
- 新增真实诊断工具区：前端可直接调用 `validate_skill`（运行技能自检）与 `get_report`（查看最近报告），并在 `mcp_server.py` 为其声明 `_meta.ui.visibility: ["model", "app"]`。
- 通过 `scripts/design.py verify` 全视口校验（390/768/1280/dark/reduced-motion，0 hard failures，0 warnings）。

## v1.3.1

- 补齐反重力（Antigravity）左侧栏全页入口（`global`）与侧边栏 `+` 菜单入口（`aux_pane`）声明（`_meta["com.google.antigravity/ui"].entrypoints`，标题均为「设计系统」）。
- 为 `get_browser_settings`、`set_browser_mode`、`check_plugin_update`、`apply_plugin_update` 显式声明 `_meta.ui.visibility: ["model", "app"]`，并为 UI 资源补充 `prefersBorder: false`。

## v1.3.0

- 重构三平台配置面板（Antigravity / ZCode / Codex）：支持宿主浅色/深色主题自适应、`ui.surfaces` 原生侧栏声明（ZCode）、高度自适应上报与双路径初始化桥接。
- 新增插件原地增量更新能力：基于 GitHub 正式版 tag 与 `update-manifest.json` 逐文件 SHA-256 校验、原子替换、失败自动回滚与一次性 HMAC 计划令牌（`check_plugin_update` / `apply_plugin_update`）。
- 安全加固：`cmd_screenshot` 补齐独立临时浏览器配置目录、断网隔离与 Windows 进程树回收；`install.py` 收紧安装拷贝排除集，避免带入开发/演示文件。
- 工程化改进：新增 `CI` 工作流与发版前清单/单测校验门禁。

## v1.2.5

- 新增界面重构、页面改版与界面优化触发词，覆盖更多日常前端任务表达。

## v1.2.4

- 强化设计方向推导与明确品牌/模式/风格约束优先级，支持 `MASTER.md` 持久化视觉方向。
- `review_ui` 支持 `page.primary` 主操作选择器位置/填充检测及截断草稿续写恢复验证（`recovery: true`）。

## v1.2.1

- 修复品牌 CSS 变量持久化、链接路由、图表边界、语义检索离线回退及版本化升级暂存。

## v1.2.0

- 升级排序检索（BM25F + 形态学 + MMR 多样性）、OKLCH 品牌色推导、可选离线语义检索与本地反馈记录。

## v1.1.1

- 完善 Antigravity / Codex / ZCode 三平台原生插件清单、共享图标、默认提示与独立验收基线。
