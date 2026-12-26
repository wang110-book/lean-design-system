# Beauty rerun2 — 提效数据（插件方自报，未评分）

口径：查资料 token = wrapper 命令输出（stdout+stderr）字符数 / 4，四舍五入；
SKILL.md 加载约 2,900 token 单列（全程只加载一次，下表「含 SKILL」按每任务全额计入供与阈值比对）。
页面代码本身不计入查资料 token。verify 输出 token 另列，不计入查资料。

| 任务 | 查资料命令（1 system + 2 search） | 输出字符 | 查资料 token | 含 SKILL.md（+2,900） | wrapper 命令总数（含 verify） | verify 次数 | 修复迭代 |
|---|---|---:|---:|---:|---:|---:|---:|
| T1 数据看板（中文查询） | `system "数据看板 运营分析 指标图表" -p "运营数据看板" --lang zh-Hans`；`search "图表 数据表格" --domain ux`；`search "筛选 排序" --domain ux` | 6,025（3,924+1,394+707） | ≈1,506 | ≈4,406 | 6 | 3 | 2 |
| T2 产品落地页（英文查询） | `system "team productivity software landing page" -p "栖云协作" --lang zh-Hans`；`search "hero social proof pricing" --domain landing`；`search "call to action button contrast" --domain ux` | 7,671（3,478+2,583+1,610） | ≈1,918 | ≈4,818 | 6 | 3 | 2 |
| T3 设置页（英文查询） | `system "account settings preferences dashboard" -p "账户设置" --lang zh-Hans`；`search "form labels toggle switches" --domain ux`；`search "focus indicator outline ring" --domain ux` | 6,767（3,615+1,192+1,960） | ≈1,692 | ≈4,592 | 4 | 1 | 0 |

verify 输出 token（字符/4）：T1 三次 ≈106+104+70=280；T2 三次 ≈88+40+40=168；T3 一次 ≈11。
原始输出存 `logs/`（每条命令 .txt/.err 分开）。

## 过程记录

- T1 全程中文查询走 zh 映射：system 译为 `dashboard 运营 analytics 指标 chart`，search1 译为 `chart table 格`，均有未映射中文警告（结果仍可用：Data-Dense Dashboard 风格 + 表格溢出/筛选芯片规则）；search2 完整映射为 `filter sort`。未按警告重试英文——任务限定每任务一次 system + 最多两次 search。
- T1/T3 的 system 返回营销 pattern（Enterprise Gateway / Hero+Features+CTA）并带警告；按 SKILL.md 只取风格与色板、不用 pattern，边框色按警告加深、CTA 按警告改用深色底白字（T2 粉色 #EC4899 加深为 #BE185D）。
- T1 verify 迭代：① 390/768px 横向溢出（grid 子项 min-content 撑开）→ minmax(0,…)+min-width:0；② 表格横滚区 axe scrollable-region-focusable → tabindex=0+region 标签。第三次三宽度全过。残留 axe incomplete color-contrast 警告（SVG 图表文字等，exit 不受影响），已截图目检图表文字可读。
- T2 verify 迭代：① 390px 导航链接宽 37px、768px 品牌高 32px 低于 44px → min-width/min-height 44px，第二次全过；② 截图目检发现 390px 顶栏折行 → 移动端隐藏导航链接、品牌与 CTA 不换行，第三次 verify 全过并重截。残留 axe incomplete color-contrast x1 警告。
- T3 verify 一次三宽度全过，无警告，零修复。
- 截图：chrome-headless-shell（Playwright 未安装），390×900 与 1280×900，与原基线截图尺寸一致；插件三页与基线三页混排随机编码，见 shots/ 与 key.md。
