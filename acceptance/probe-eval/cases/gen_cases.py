#!/usr/bin/env python3
"""Generate 10 ground-truth cases: 3 clean (must pass), 7 bad (must fail)."""
import json, os
H = os.path.dirname(os.path.abspath(__file__))
HEAD = '<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
BASE = "body{font-family:system-ui,sans-serif;margin:0;padding:24px;color:#1a1a1a;background:#fff;line-height:1.6}button{min-height:48px;padding:0 20px;font-size:16px}a{color:#0b4fd6}:focus-visible{outline:3px solid #0b4fd6;outline-offset:2px}input,select,textarea{min-height:48px;font-size:16px;padding:0 12px;box-sizing:border-box}"
def page(title, css, body, lang=' lang="zh-CN"', head=HEAD):
    return f"<!doctype html><html{lang}><head>{head}<title>{title}</title><style>{BASE}{css}</style></head><body>{body}</body></html>"

cases = {}
cases["c1-clean-basic"] = ("pass", "clean", page("干净页", "",
  '<main><h1>标题</h1><p>正文文字对比度充足，字号正常。</p>'
  '<img src="data:image/gif;base64,R0lGODlhAQABAAAAACw=" alt="示例图片" width="48" height="48">'
  '<form><label for="n">姓名</label><input id="n" type="text"><button type="submit">提交</button></form></main>'))
cases["c2-clean-tricky"] = ("pass", "clean: inline links, label-wrapped checkbox, decorative img, clip bleed, gradient text",
  page("棘手干净页",
  "html,body{overflow-x:clip}.bleed{position:absolute;right:-80px;top:0;width:200px;height:60px;background:#dde7ff;z-index:-1}"
  ".row{display:flex;align-items:center;gap:12px;min-height:48px}.grad{background:linear-gradient(90deg,#0b2a6b,#5b21b6);-webkit-background-clip:text;background-clip:text;color:transparent;font-size:28px;font-weight:700}",
  '<main><div class="bleed"></div><h1 class="grad">渐变标题深色</h1>'
  '<p>这是一段正文，里面有<a href="#a">行内链接</a>和<a href="#b">另一个链接</a>，按 WCAG 行内链接豁免目标尺寸。</p>'
  '<label class="row"><input type="checkbox"> 接收通知（整行可点）</label>'
  '<img src="data:image/gif;base64,R0lGODlhAQABAAAAACw=" alt="" width="48" height="48">'
  '<button type="button" aria-label="关闭" style="width:48px;padding:0">×</button></main>'))
cases["c3-clean-form"] = ("pass", "clean: fieldset/table/landmarks",
  page("干净表单", "table{border-collapse:collapse}td,th{border:1px solid #888;padding:10px}",
  '<header><nav aria-label="主导航"><a href="#m" style="display:inline-block;padding:14px 8px">首页</a></nav></header>'
  '<main id="m"><h1>设置</h1><h2>通知</h2><form><fieldset><legend>方式</legend>'
  '<label style="display:flex;align-items:center;gap:8px;min-height:48px"><input type="radio" name="w" checked> 邮件</label>'
  '<label style="display:flex;align-items:center;gap:8px;min-height:48px"><input type="radio" name="w"> 短信</label></fieldset>'
  '<label for="s">语言</label><select id="s"><option>简体中文</option></select><button type="submit">保存</button></form>'
  '<table><caption>用量</caption><tr><th scope="col">项目</th><th scope="col">次数</th></tr><tr><td>搜索</td><td>12</td></tr></table></main>'))
cases["c4-bad-overflow"] = ("fail", "600px fixed box + unbreakable long word at 390px",
  page("溢出", ".wide{width:600px;background:#fee;padding:16px}",
  '<main><h1>溢出页</h1><div class="wide">固定 600px 宽的盒子，在手机上必然横向溢出。</div>'
  '<p>SupercalifragilisticexpialidociousSupercalifragilisticexpialidocious</p><button>确定</button></main>'))
cases["c5-bad-contrast-tiny"] = ("fail", "low contrast + 10px text",
  page("低对比", ".dim{color:#a8a8a8;font-size:10px}.dim2{color:#8a8a8a}",
  '<main><h1>标题</h1><p class="dim">这段灰字又小又淡，几乎读不了。</p><p class="dim2">这段对比度也不够 4.5。</p><button>确定</button></main>'))
cases["c6-bad-semantic"] = ("fail", "no lang/title/viewport, img no alt, unlabeled input, heading skip, dup id, positive tabindex, unfocusable role=button",
  "<!doctype html><html><head><meta charset=\"utf-8\"><style>" + BASE + "</style></head><body><main>"
  '<h1>标题</h1><h4>跳级小标题</h4><img src="data:image/gif;base64,R0lGODlhAQABAAAAACw=" width="48" height="48">'
  '<input type="text" placeholder="没标签"><div id="x">甲</div><div id="x">乙</div>'
  '<button tabindex="5">抢焦点</button><div role="button">假按钮</div></main></body></html>')
cases["c7-bad-touch-focus"] = ("fail", "20px unlabeled icon buttons, outline:none",
  page("小触控", "button{min-height:20px;width:20px;padding:0;font-size:12px}:focus{outline:none}",
  '<main><h1>工具栏</h1><p>下面按钮只有 20px 且无名称、焦点不可见。</p>'
  '<button>×</button><button>+</button><button>−</button><a href="#a">链接</a></main>'))
cases["c8-bad-autoplay"] = ("fail", "meta refresh, unmuted autoplay, aria-hidden focusable",
  page("自动播放", "", '<main><h1>标题</h1><video autoplay src="x.mp4" width="200" height="100"></video>'
  '<div aria-hidden="true"><button>藏起来的按钮</button></div></main>',
  head=HEAD + '<meta http-equiv="refresh" content="30">'))
cases["c9-bad-fixed-bar"] = ("fail", "fixed bottom bar covers last element, sticky header covers anchor target",
  page("遮挡", "header{position:sticky;top:0;height:64px;background:#123;color:#fff}.bar{position:fixed;left:0;right:0;bottom:0;height:72px;background:#123;color:#fff}.spacer{height:1200px}",
  '<header>顶栏</header><main><h1>长页</h1><p><a href="#end" style="display:inline-block;padding:14px 8px">跳到底部</a></p>'
  '<div class="spacer"></div><section id="end"><h2>底部小节</h2><button>最后一个按钮</button></section></main>'
  '<div class="bar">固定底栏盖住最后的内容</div>'))
cases["c10-bad-gradient"] = ("fail", "gradient text fading to near-white, faint placeholder, faint pseudo text",
  page("渐变低对比",
  ".g{background:linear-gradient(90deg,#111,#e8e8e8);-webkit-background-clip:text;background-clip:text;color:transparent;font-size:20px}"
  "input::placeholder{color:#c9c9c9}.ps::before{content:'伪元素小字';color:#b5b5b5;font-size:11px;display:block}",
  '<main><h1>标题</h1><p class="g">渐变文字右半边淡到看不见渐变文字右半边淡到看不见</p>'
  '<form><label for="q">搜索</label><input id="q" placeholder="请输入关键词"></form><p class="ps">正文</p><button>确定</button></main>'))

truth = {}
for name, (expect, why, html) in cases.items():
    open(os.path.join(H, name + ".html"), "w").write(html)
    truth[name] = {"expect": expect, "why": why}
json.dump(truth, open(os.path.join(H, "truth.json"), "w"), ensure_ascii=False, indent=1)
print(len(cases), "cases")
