# Phase 3 · 浏览器审查与修复验收

在 Windows、Python 3.12.10、Playwright 1.66.1、Pillow 13.0.0 和 Chromium 157.0.8103.15 上执行。浏览器为本地隔离上下文，页面使用测试数据。输入为静态 HTML 与清单，未接入真实账号、生产后端或 Rhino 原生窗口。

## 从发现到修复

[原始测试计划](../repair/review.json) 对同一产品的概览页、设置页执行三档视口审查，并约束主按钮样式和品牌色。单独复制一份到隔离工作目录，把自动输出的 feedback.txt 交给真实 Codex CLI。只允许修改 settings.html，要求保持测试、预期结果及共享样式不变。复检前核对了 review.json、overview.html、base.css 三个文件的内容。

| 观察项 | [修复前](before/report.json) | [修复后](after/report.json) |
| --- | --- | --- |
| 初始页面截图 | 6 | 6 |
| 交互流程 | 3/6 通过 | 6/6 通过 |
| 保存操作 | 输入后仍显示 Unsaved | 按输入值显示 Saved Studio |
| 390px 布局 | 内容宽度 604px | 无横向越界 |
| 标题 | 固定宽度造成截断 | 自然换行 |
| 主按钮 | 局部覆盖颜色和圆角 | 继承共享样式 |
| 问题记录 | 25 | 0，新增 0 |

25 条记录包含 1 条溢出、3 条截断、3 条背景色差异、12 条四角半径差异、3 条主色变量不符、3 条状态断言失败。它们来自多个视口和属性，不能当作 25 个独立缺陷。最初的 AI 试验和最终版本复跑均得到了上述结果。对比[缺陷源码](../repair/settings.html)和[修复源码](corrected/settings.html)。

| 390px 修复前 | 390px 修复后 |
| --- | --- |
| ![Before](before/p2-390-flow1.png) | ![After](after/p2-390-flow1.png) |

[打开缺陷报告](before/index.html) · [打开修复报告](after/index.html) · [打开三个产品样例的报告](examples/index.html)。可在本地浏览器中切换视口和初始或交互截图。原始截图逐一核对了 SHA-256。归档时将清单和前次报告的绝对路径替换为项目相对路径，并用同一份报告模板生成可移植 HTML。没有提交运行时依赖、用户目录、客户端日志或凭据信息。

## 真实页面与测量

[真实页面计划](../ui-review.json)覆盖三种不同产品，分别分组。它们不共享设计系统，跨页对比由上面的同产品案例验证。

- 看板执行收藏切换并等待同步确认。
- 落地页往返切换月付、年付，校验价格和选中状态，检查空邮箱错误、焦点、键盘提交、禁用状态与成功反馈。
- 设置页打开演示对话框，按 Escape 关闭并验证焦点回到发起按钮。切换设备列表到空状态、错误状态，然后重试。

每个流程在 390、768、1280px 执行。最终 [机器报告](examples/report.json) 记录了 9 个初始视图、15 个交互流程、87 个步骤、51 条通过的断言。两次运行的 24 张截图逐一一致。两次各 6 次计时点击，收藏与计费切换从 pointerdown 到检测到首个样式或状态变化为 10–15ms，低于计划规定的 100ms。该值不等于完成同步的耗时，也不代表所有控件或设备的响应速度。文字对比度采样检查了 537 个候选区域中的 530 个，7 个未自动确认。人工审美验收和完整 WCAG 认证不在此次自动判定范围。

## 稳定性与正确性

- 对修复案例再次指定通过报告作为截图基线。独立复跑与 Codex、Antigravity、ZCode 三份本机安装目录的 stdio 服务都返回通过。每次都与通过报告的 12 张 PNG 逐一比对，哈希相同。服务测试使用实际 MCP 初始化、工具发现及调用，未验证全部桌面端自动触发。
- 有意改变颜色时初始及交互后图像均报差异。还原后重新比较，旧问题归零。修改计划、撤掉上次基线或破坏参考图会返回无法完成检查。
- [反向测试](../../tests/test_review.py)覆盖错位、遮挡、重叠、间距相关布局、文字对比度、标题层级、脚本异常、缺失资源、空白页、无反馈按钮、错误状态和不存在的选择器。分组测试区分了同品牌偏差和独立主题。错误清单、重复 JSON 键、越界路径以及没有结尾断言的流程不能通过。
- [运行回归](../../tests/test_runtime.py)覆盖八个 MCP 工具及前两阶段已有的生成、保存、并发与恢复检查。16 组 unittest 通过。
- 最初报告的长图预览在移动端只有 22px 宽。修复后，三份报告在三个视口均通过 verify，报告筛选、点击区域和截图标记容器尺寸由 [check_reports.py](check_reports.py) 复验。

## 复现

先按[安装说明](../../references/review-guide.md)准备独立环境。以下命令在项目根目录执行。第二条会故意返回 1。使用本机新生成的报告做重测，避免把其他系统的字体差异当成界面回归。

```powershell
python -I -X utf8 -m unittest discover -s tests -v
python -I -X utf8 scripts/design.py review acceptance/repair/review.json
python -I -X utf8 scripts/design.py review acceptance/phase3/corrected/review.json --previous acceptance/phase3/before/report.json
python -I -X utf8 scripts/design.py review acceptance/ui-review.json
& "$HOME\.cache\lean-design-system\review-v1\Scripts\python.exe" -I -X utf8 acceptance/phase3/check_reports.py "C:\Program Files\Google\Chrome\Application\chrome.exe"
```

这些是本地、受控的功能和回归证据。没有用同一批样例推算通用误报率、覆盖率或独立审美评分。真实产品应使用自己的页面、动作、断言和人工确认过的截图基线。
