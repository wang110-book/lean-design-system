# Craft rerun efficiency（plugin，质感层补完后重做）

口径：命令数 = `scripts/design.py` 调用次数（system / search / reference / verify）；查资料 token 为 system+search+reference 输出字符数 ÷ 3.5 的估算（不含任务要求的 SKILL.md 全文阅读、不含 verify 输出）；迭代数 = verify 后修改轮次。原始输出存 `logs/`。

| 任务 | system | search | reference | verify | 命令合计（≤6） | 查资料字符 | 查资料 token 估算（≤6000） | 迭代（≤2） | verify 结果 |
|---|---|---|---|---|---|---|---|---|---|
| T1 数据看板 | 1 | 1（ux） | 1（craft，三任务共用，计入 T1） | 3 | 6 | 6,268 | ~1,791 | 2 | 390/768/1280 通过 |
| T2 产品落地页 | 1 | 1（landing） | 0（复用 T1 craft） | 3 | 5 | 6,209 | ~1,774 | 2 | 390/768/1280 通过 |
| T3 设置页 | 1 | 1（ux） | 0（复用 T1 craft） | 2 | 4 | 5,653 | ~1,615 | 1 | 390/768/1280 通过 |

## 查询明细

- T1：`system "analytics dashboard SaaS operations metrics data visualization" -p "运营数据看板" --lang zh-Hans`；`search "loading skeleton empty state feedback" --domain ux`；`reference craft`。
- T2：`system "product landing page SaaS collaboration tool conversion" -p "协作产品落地页" --lang zh-Hans`；`search "hero social proof call to action" --domain landing`。
- T3：`system "settings page account preferences SaaS form" -p "账号设置页" --lang zh-Hans`；`search "form validation error success feedback" --domain ux`。生成器对 T3 给出营销 pattern 并在 stderr 警示不适配，仅取其配色/风格，未套用 hero 结构（按 SKILL 标为 pattern 不适配处理）。

## 迭代记录

- T1：第 1 轮 verify 报 390px 横向溢出（grid 子项 min-content 撑宽），加 `min-width:0` 后通过；第 2 轮修星标按钮 aria-label 与可见字符一致，复验通过。残留 warning：axe incomplete（渐变对比度需人工看、label-content-name-mismatch），已截图目检。
- T2：第 1 轮 verify 报 logo/页脚链接触控目标 <44px 与点赞按钮 label mismatch，修复后通过；第 2 轮补页脚链接 active 态（craft warning），复验通过。残留 warning 同上，已截图目检。
- T3：第 1 轮 verify 报 logo 触控目标 <44px，修复后通过。残留 warning：axe incomplete 渐变对比度，已截图目检。

## 产物

- `plugin/t1-dashboard.html`、`plugin/t2-landing.html`、`plugin/t3-settings.html`（中文单文件，无外部资源）
- 截图 `plugin/t{1,2,3}-390.png`（390×844）、`plugin/t{1,2,3}-1280.png`（1280×900）
- 日志 `logs/`（system/search/reference/verify 原始输出）

未查看 baseline 页面内容；未自评分数。

## 验收后迭代（2026-12-26，盲评反馈驱动）

口径：上表 B 效率按新鲜构建计，不变；本轮为验收后迭代，成本另记于此，不并入 B。未查看 baseline。

改动（三任务页 plugin/t1/t2/t3）：
- 去 AI 味：全部渐变改纯色（页底洗色、logo、柱图、引言块、头像）；圆角收敛 6/8/10–12px，药丸仅保留开关轨道与圆形头像/勾选圈；同构卡拆解——T1 KPI 改分隔条、T2 指标/功能改顶边线编辑式排版、T3 页签改浅底+左指示条；彩色头像堆叠改纯文字社会证明；杂字形图标（⌕★♥◉✎⚡▾◎♪⛨◐▭▯等）统一为 1.8px 描边 SVG。
- 状态演示入口降调：三页均改为内容区下方右对齐小字「状态预览 正常/加载/空/错误」（下划线标当前态，触控 ≥44px，仍可交互判定），不再以分段控件暴露在面板头。
- E 假 affordance 修复：静态卡/行/柱图去除 hover 浮起（hover 仅剩可点击元素）；T3 密度真生效（body[data-density] 驱动 --pad-panel/--row-pad/--field-gap/--tab-h，紧凑下面板高 389→357px 实测）、强调色真生效（--primary/--primary-h 全页变量，logo/头像/主按钮/页签/开关同步，紫色 rgb(109,40,217) 实测）；T1 侧栏锚点与区块一一对应（总览 #top/趋势 #trend/排行 #rank/报表 #projects，删无对应区块的收藏/设置，顺修横轴周一至周日）；T2 FAQ 改 grid-template-rows 0fr→1fr 平滑过渡（实测高度 0→27→44px 渐变，aria-expanded/aria-hidden 同步）。
- 骨架等高：T1 表头 46px+5×68px 行高固定，骨架同构（含表头骨架条）；T2 任务行/骨架行同为 68px；T3 设备行/骨架行同为 74px；空/错误盒定高。CDP 实测状态区高度四态一致：T1 386px（正常 386.5）、T2 222px、T3 222px，原 61px 高度差消除。

本轮成本（另记）：design.py verify 共 8 次（首轮 3 页 exit 0/0/1，T3 面板 padding 过渡触发 layout 动画告警，移除后复验 3 页全 exit 0；seg hover 补底色后 T2/T3 再验 exit 0）；无头 Chromium 截图+交互实测脚本 2 轮，截图 t{1,2,3}-390.png / -1280.png 已覆盖重截。残留 warning：T1 axe incomplete color-contrast x7（无渐变，截图目检对比度正常）。
