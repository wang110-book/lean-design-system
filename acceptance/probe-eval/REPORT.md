# Verify 探针评估：手写探针 vs 开源方案

日期：2026-12-26。对象：`scripts/design.py` 的 verify（评估开始时 7,953 行，其中
PROBE JS 约 5,041 行 + `cmd_verify` 约 485 行，合计约 5,526 行、占全文件 69%；
评估期间文件被并行工作改到 8,104 行，未影响本结论）。未改动 design.py 的 verify 实现。

## 结论（先行）

**换开源：vendoring axe-core（单个 axe.min.js）+ 保留约 200 行几何冒烟，删掉手写语义/对比度探针。**

证据一句话：原型（`verify2.py`，214 行）在基线三页检出的问题类别与现探针基本一致、
plugin 三页与 3 个干净构造页零假红、7 个坏页检出 6 个（现探针 5 个 + 1 个超时 exit 2），
耗时约 1.9s/页（现探针 3.5–6.1s），输出字节少 33–58%；同时可把 SKILL.md 里
14,505 字符的 verify 说明（占全文 30,638 字符的 47%，粗估 3.5k+ tokens，每次加载 skill 都付）
压到一小段。唯一实质损失是渐变/伪元素/placeholder 对比度从“检出”降为 axe 的
incomplete 警告（见缺口）。

## 1. 现探针实际用处

### 基线三页（acceptance/baseline/）实测

| 页 | 现探针 exit / 耗时 / 输出 | 主要检出（去重后类别） |
|---|---|---|
| t1-dashboard | 1 / 6.1s / 2,529B | 灰字对比度 3.54:1、绿色涨幅 3.30:1、页脚 2.63:1；按钮/筛选控件高 34–38px <44；3 个表单字段无 label |
| t2-landing | 1 / 4.3s / 2,456B | 橙色 logo/徽章对比度 2.15:1、说明字 2.50:1；导航链接 30×17、页脚链接 56×22；h1→h3 跳级 |
| t3-settings | 1 / 3.5s / 4,890B | 通篇说明字 3.54:1；大量字段无 label；开关/单选 13×13、滑杆 200×16；1280px 下 8 个隐形 input 无可见焦点 |

plugin 三页现探针全过（exit 0，输出 45B，约 4–6s/页）。

### 盲评看截图能否看到

对照 baseline 截图（t1-390、t2-390、t3-1280）逐项判断：

- **看得见但无法定量**：灰字偏淡、橙字偏亮——评委可能在 Colour/Typography 上扣一点，
  但分不清 3.54:1 与 4.5:1 的界线，更不会逐个元素指出。探针的价值是把“有点淡”
  变成可修复的清单。
- **截图完全看不见**：label 未关联（视觉上有占位文字/相邻文字）、标题跳级、
  焦点指示缺失（静态截图无焦点态）、触控目标 36px vs 44px 的差（肉眼不可靠）。
  这四类占基线检出的大半，正是探针不可替代的部分——但它们是标准 WCAG 检查，
  不是本 skill 独有的设计判断。
- **与美观判定的关系**：探针不测间距尺度、对齐、层级、AI-slop（SKILL.md 明示不查），
  对 ACCEPTANCE 的 A 美观分几乎无直接贡献；它服务的是 C 稳定性“正常页零假红”
  与交付前冒烟。也就是说它是一个无障碍冒烟检查，却以 5,500 行手写代码维护，
  而无障碍检查恰是开源社区维护最成熟的品类。

### 构造页假绿/假红（cases/，3 干净 + 7 坏，真值见 cases/truth.json）

| 用例 | 真值 | 现探针 | 原型 verify2 | 纯 axe |
|---|---|---|---|---|
| c1 干净基础页 | 过 | 过 | 过 | 过 |
| c2 干净棘手页（行内链接、整行 label 复选框、装饰图 alt=""、overflow-x:clip 出血、深色渐变标题） | 过 | 过 | 过 | 过 |
| c3 干净表单（fieldset/legend、th scope、地标） | 过 | 过 | 过 | 过 |
| c4 溢出（600px 盒 + 长单词） | 挂 | 挂 | 挂（几何） | **过（假绿）** |
| c5 低对比 + 10px 字 | 挂 | 挂 | 挂 | 挂 |
| c6 语义坏（无 lang/title/viewport、img 无 alt、无 label、跳级、重复 id、tabindex=5、假按钮） | 挂 | 挂 | 挂 | 挂（但漏 viewport/重复 id/placeholder-label/假按钮，靠几何层静态检查补齐） |
| c7 20px 无名按钮 + outline:none | 挂 | 挂 | 挂（含焦点差分） | 挂（target-size；不查焦点） |
| c8 meta refresh + 自动播放 + aria-hidden 焦点 | 挂 | **exit 2，27.4s**（768px 渲染超时，问题虽报出但按 C 标准算“不能查”） | 挂，2.6s | 挂 |
| c9 固定底栏盖住最后元素 + sticky 锚点 | 挂 | **过（假绿）** | 挂（几何底栏检查） | 挂（仅因 region 规则，关掉后假绿） |
| c10 渐变字淡出 + 淡 placeholder + 伪元素小字 | 挂 | 挂 | **过（假绿）**，仅 axe incomplete 警告 | 过（假绿） |

汇总：干净页三方均 3/3 无假红；坏页现探针检出 5/7（+1 超时、1 假绿），
原型 6/7（1 假绿），纯 axe 5/7 且漏掉最常见的溢出。现探针在构造集上并不比原型准，
其 5,000 行主要买的是 c10 一类边缘对比度（渐变/伪元素/placeholder 采样）。

## 2. 开源对比（2026-12-26 npm registry 实查 + 本机实装）

| 工具 | 版本 / 许可 | 体积 | 离线跑现有 headless-shell | 输出成本 | 覆盖与缺口 |
|---|---|---|---|---|---|
| **axe-core** | 4.14.1 / MPL-2.0 | npm 解包 3.44MB；实际只需 `axe.min.js` **654KB**、零依赖 | ✅ 注入页面即可，与现探针同一机制（dump-dom + 代理封网）；原型实测通过 | 原始 JSON 大，但汇总成“规则×节点数”后基线页 335–519B（纯 axe） | WCAG 2.0–2.2 + best-practice：对比度、label、alt、lang、标题序、aria、target-size 等。与现探针语义面高度重叠。缺口：溢出、44px 触控（target-size 只到 WCAG 24px 级）、<12px 字号、渐变对比度只给 incomplete、焦点指示不查、缺 viewport/重复 id/placeholder-label 不报 |
| Lighthouse | 13.9.1 / Apache-2.0 | 解包 19.6MB，装后约 22MB + 依赖 | ⚠️ 能驱动 headless-shell，但**拒绝 file://**（INVALID_URL），须起本地 http 服务；实测 6.1s | 仅 accessibility 类别 JSON 就 141KB，须二次汇总 | a11y 类别本质是 axe 子集（实测 t1 只报 color-contrast、select-name，与 axe 一致但更少）；多出性能/SEO 与本 skill 无关。无增量价值 |
| pa11y | 10.0.0 / **LGPL-3.0-only** | 本体 105KB，但依赖 puppeteer（13MB）+ puppeteer-core（14MB）等 | ✅ puppeteer 指定 executablePath 指向现有 shell 可跑，实测 3.0s | 逐节点展开，基线 t1 一页数十段，token 成本最高 | 内置 axe 4.13（旧一版）+ HTML_CodeSniffer；覆盖 ≈ axe，无几何检查。LGPL + puppeteer 依赖链不值得 |
| html-validate | 11.30.0 / MIT | 解包 12.2MB | ✅ 纯静态，不需浏览器 | 中等，但噪声大 | 只查静态 HTML：c6 能报 lang/title/alt/重复 id；但基线 t1 报 14 条全是 doctype 大小写、button type、inline style——单文件页必然内联样式，属假红噪声；对比度/触控/溢出全不查。不能替代渲染探针 |

许可注意：axe-core 是 MPL-2.0 文件级 copyleft——原样 vendoring 并保留 LICENSE 即可
商用/再分发，改它源码才触发公开义务；本方案不改其源码。pa11y 的 LGPL 更麻烦且无收益。

## 3. 原型实测（acceptance/probe-eval/verify2.py，214 行）

构成：注入 vendored `vendor/axe.min.js`（axe-core 4.14.1 + LICENSE，共 670KB）
跑 wcag2a/2aa/21a/21aa/22aa + best-practice（关掉 region、landmark-one-main 两条
地标噪声规则——它们会让 plugin t2/t3 假红，且不在现探针清单内）；
几何冒烟约 110 行 JS：横向溢出（最外层元素、跳过 overflow 祖先裁剪与完全右出屏抽屉、
跳过 SVG 内部）、触控目标（44/24px、label 扩张、行内链接豁免限 p/li/td 内）、
视觉字号 <12px、空白页、固定底栏遮挡、简易焦点差分（focus 前后比
outline/shadow/border/background，含父级/相邻兄弟，隐形元素不算自身变化），
外加 axe 漏报的静态项（缺 viewport、重复 id、placeholder 不算 label、
interactive role 不可聚焦、自动播放未静音）。三宽度 390/768/1280，axe 跑 390+1280，
封网与 CSP 处理同现探针，exit 0/1/2 语义不变。

| 页 | 现探针 | 原型 verify2 |
|---|---|---|
| baseline t1 | exit1，6.1s，2,529B，19 类 | exit1，1.9s，1,057B，12 类（对比度按规则聚合 x9，不逐元素展开） |
| baseline t2 | exit1，4.3s，2,456B，30 类 | exit1，1.9s，1,600B，26 类 |
| baseline t3 | exit1，3.5s，4,890B，49 类 | exit1，1.9s，2,941B，43 类（同样报出开关触控与隐形焦点） |
| plugin t1/t2/t3 | exit0，45B | exit0，46B，1.7s/页；连跑 3 轮 ×（plugin+干净页）18/18 稳定过 |

原型迭代中真实踩到的坑（说明几何层不能再省）：v1 未等 load/字体就测，
plugin t1 一度误报导航溢出（其 390 截图里导航确实被裁，但当前布局下 flex 收缩后不溢出，
属时序性假红）；加等待后消失。best-practice 地标规则、行内链接豁免过宽
（漏报导航链接）、输出去重把不同尺寸触控问题并掉，都是实测修正的。

原型已知缺口（迁移时须明示或补齐）：
- 渐变/伪元素/placeholder 对比度：axe 只给 incomplete 警告（c10 假绿）。
  缓解：把 color-contrast incomplete 打印为警告并在 SKILL.md 写明“渐变字须截图目检”；
  不能直接计为失败——干净渐变页 c2 与 plugin t1 也有 incomplete，会假红。
- 深色模式 / reduced-motion 复渲染：现探针有，原型未做；迁移时用同一注入方式
  加一轮 390px 暗色仿真即可（axe+几何同跑），工作量小但须实测。
- sticky 锚点遮挡、clip-path/transform 下的触控面积、label 并集等现探针的
  长尾几何：原型只做直白版，复杂组件可能假红/假绿；构造集与三任务页未触发。
- 对比度逐元素定位：axe 按规则聚合，只给首个节点选择器，修复时需多跑一轮；
  换来的是输出 token 大幅下降，符合 skill 的低 token 目标。

## 4. 建议与迁移路径

选**换开源**（等价于把手写探针精简为几何冒烟，语义面交社区维护）：

1. vendoring `axe.min.js` + LICENSE 到 skill 内（记入 UPSTREAM.md：版本、来源、
   MPL-2.0、更新方式为换文件），verify 改为“axe + 几何冒烟”两层，保留
   exit 0/1/2、三宽度、封网、超时 exit 2 等外壳行为。
2. SKILL.md verify 节从 14,505 字符压到约 1–2k：只写命令、exit 语义、
   44px/12px 两个自有阈值、incomplete 警告含义与已知不查项；不再逐条描述探针内部几何。
   这是每次加载 skill 都省的 token，比单次 verify 输出更重要。
3. 迁移验收门（过不了不切换）：本目录 cases 10 页 + baseline/plugin 6 页
   结论不劣于本报告表格；补深色/reduced-motion 一轮；meta refresh 页不超时
   （现探针 c8 的 27s exit 2 应顺带消失）；正常页零假红连跑 3 轮。
4. 不引入 Lighthouse/pa11y/html-validate：前两者是 axe 的更重包装，
   后者静态噪声与单文件页形态冲突。

保留手写探针的唯一理由是 c10 类边缘对比度与长尾几何的极致覆盖；
代价是 5,500 行代码 + 14.5k 字符说明的持续维护与攻防成本，且构造集显示
它仍有假绿（c9）与超时（c8）。按用户“开源社区好的用开源的”与 skill 自身
“不要手搓”的定位，这个交换不划算。

## 附：产物与复现

- `verify2.py`（214 行原型）、`vendor/axe.min.js` + `vendor/LICENSE`、
  `cases/`（10 个构造页 + gen_cases.py + truth.json）、
  `results/`（all-runs.txt 全量原始输出、summary.json、verify2-v2.txt）。
- 复现：`python3 verify2.py <file.html>`（`--axe-only` / `--geo-only` 可拆分）；
  现探针：`python3 ../../scripts/design.py verify <file.html>`。
- 四个开源工具均在本机实装验证（npm 经代理可达，装后 129MB 已删除，
  只保留 vendored axe 与 package.json/package-lock.json 记录版本）。
