# Windows 跨宿主兼容性验收

本次围绕 1.1.0 检查三个边界。首先验证已注册的 Skill 和 stdio 服务能否被真实客户端调用，然后用隔离的用户目录验证新插件包，最后单独验证设置页的宿主桥接。验证用户目录中的运行文件时仅同步本项目文件，未修改现有 MCP 注册或全局审批配置。

## 兼容性问题与修复

| 发现 | 修复与复验 |
| --- | --- |
| 原 70 文件 ZIP 符合按目录加载的 Skill 形式。Antigravity 和 ZCode 的原生插件校验器均报告缺少清单 | 保留原 Skill 格式，另生成 79 文件的本地市场分发包，内含一份运行代码及三个原生插件清单 |
| Codex 和 ZCode 本地市场入口、插件路径字段不同 | 同一分发根目录提供两份本地索引。真实客户端分别发现、安装和启用插件 |
| Antigravity 严格校验提示另一个宿主的根级 .mcp.json 会被忽略，重复前缀限制工具名长度 | ZCode 使用清单显式指向其自己的 MCP 文件。Antigravity 使用短服务名 ui。严格校验无错误和警告，保留使用通用图标的提示 |
| 对 ZIP 直接调用 ZCode 插件校验，或者把裸目录当成安装标识均失败 | 先解压，使用本地市场目录安装，单独对内层插件目录执行校验 |
| 旧 Codex 会话工具快照只有 8 项 | 新会话可以调用新增设置工具。隔离安装后由 Codex app-server 确认完整的 10 项，不依赖旧会话的工具列表 |
| 只保留文本内容的桥接层可能令设置页无法加载 | 读不到结构化字段时只解析有长度限制的 JSON 文本。浏览器测试覆盖两种响应 |

## 宿主侧实测

| 平台 | 真实客户端 | 隔离安装 |
| --- | --- | --- |
| Codex CLI 0.180.0-alpha.5.1 | 新建临时只读会话，核对 JSON 事件和结构化结果 | 本地 marketplace 添加和安装，app-server 枚举技能、10 个工具并调用 get_browser_settings |
| Antigravity CLI 1.6.4 | Google 签名的 CLI，检查 stream-json 工具完成事件及报告 | plugin validate --strict 通过，安装后列出 1 项技能和 1 个 MCP 服务 |
| ZCode 4.2.1 自带 CLI 0.18.4 | 使用该安装自带的提供方配置，核对模型返回的报告路径和真实产物 | 目录校验无诊断；添加本地市场、安装、插件和技能枚举通过，注册了命名空间服务 |

三个客户端先在现有注册配置中依次调用 get_browser_settings、list_registries 和 review_ui。设置返回 serial、1，动效检索匹配 Magic UI、React Bits 和 Motion Primitives。在中文含空格的临时项目测试 c4-bad-overflow.html。每个报告均覆盖三个视口，在 390px 命中一次 overflow。对每份报告逐图重新计算 SHA-256，三组 views、issues 和计划指纹一致。Codex 的结构化结果为 findings，退出码 1。

Antigravity 首次在无交互模式拒绝 MCP 请求，进程却返回 0，结果中有 denied_actions。复测仅为当前测试会话允许上述三个工具，未跳过全部授权。ZCode 的独立 CLI 首次启动缺少内置提供方路径，复测在进程环境内指定随安装分发的配置。两次初始失败均不计为通过。

## 最终复测

三份本机安装与最终 Skill 包的 70 个文件逐字节一致。同步后使用全新客户端会话，分别委托 review_ui 执行 [双页清单](../phase3/corrected/review.json) 的临时副本，对照[已提交基线](../phase3/after/report.json)。每份报告均校验原计划路径、基线路径、multi、问题列表、视图与流程数据，并独立重新计算每张 PNG 的 SHA-256。

| 客户端 | 视图 | 交互流程 | 断言 | 与原基线相同的 PNG | 结果 |
| --- | ---: | ---: | ---: | ---: | --- |
| Codex | 6 | 6 | 9 | 12/12 | pass |
| Antigravity | 6 | 6 | 9 | 12/12 | pass |
| ZCode | 6 | 6 | 9 | 12/12 | pass |

这是同一组回归样本在三个宿主下的复测。29 项 unittest 全部通过。设置页以两种桥接返回格式完成回归。并行时检测到两次线程池提交和五次视图重叠，恢复串行后两项均为 0。两种模式的双页审查均通过。

Windows 市场包 79 个文件，两次打包 SHA-256 均为 `2dfd6a20086f5efcdc90ac7946b2f558b8b53855267b586627581717d840d0f5`。Skill 包 SHA-256 为 `810189ed74c4515008305cc7b24d8975458b3e3d0eaf9ff778a374a3f2a47537`。不提交本机用户配置、模型会话或带用户路径的日志。

## 范围和复现

- 真实客户端模型调用使用已注册的本机 Skill 与 MCP。原生插件市场安装在隔离用户目录完成，避免在日常配置里重复注册同一服务。未通过三个桌面 GUI 逐一点击验收。未测试其他操作系统、其他厂商或公开市场发布。
- 设置页使用真实 Chromium、模拟的 MCP Apps iframe 宿主以及真实 stdio 进程。检查加载、保存、重新打开、键盘恢复默认及两种调度的实际行为。普通 MCP 客户端可以通过工具进行配置。不能由此推断所有 GUI 都支持内嵌面板。
- 从 Git 仓库运行 `tools/package_skill.py`，指定一个不存在的输出文件。默认生成 Skill，增加 `--marketplace` 生成本地市场，`--plugin` 仅生成内层插件。Windows 市场默认使用 PATH 内的 python；提供 python3 的环境可以在打包时指定 `--python python3`。
- 运行 `python -I -B -X utf8 -m unittest discover -s tests -v`。设置联调使用审查环境运行 `acceptance/performance/check_settings.py` 并指定截图目录。真实模型调用需要已经登录的宿主，未编入自动回归。
- 格式依据见 [Codex 插件打包](https://developers.openai.com/plugins/build/plugins)、[Antigravity 插件](https://antigravity.google/docs/build-plugins/) 和 [ZCode 插件](https://zcode.z.ai/cn/docs/plugin)。
