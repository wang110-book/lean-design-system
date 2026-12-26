# normal page variants for false-alarm check, shared by round2/acceptance
BASE = """<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>{t}</title>
<style>body{{font-family:sans-serif;color:#17202a;background:#ffffff;margin:0;line-height:1.6}}
main{{max-width:960px;margin:0 auto;padding:24px}} h1{{font-size:28px}} h2{{font-size:20px}}
button,a.btn,input,select{{min-height:44px;font-size:16px}} button,a.btn{{display:inline-flex;align-items:center;padding:0 18px}}
:focus-visible{{outline:3px solid #005fcc;outline-offset:2px}} label{{display:block;margin:12px 0 4px}}
table{{border-collapse:collapse;width:100%}} td,th{{border:1px solid #8a94a6;padding:10px;text-align:left}}
.card{{border:1px solid #c9d1dd;border-radius:8px;padding:16px;margin:12px 0}}
{css}</style></head><body><main>{body}</main></body></html>"""
PAGES = {
 "dashboard": BASE.format(t="数据看板", css="", body="""<h1>运营看板</h1><div class="card"><h2>今日订单</h2><p>共 1,284 单，同比增长 8.2%。</p></div>
 <table><tr><th scope="col">渠道</th><th scope="col">订单</th></tr><tr><td>小程序</td><td>812</td></tr><tr><td>网页</td><td>472</td></tr></table>
 <p><button type="button">刷新数据</button></p>"""),
 "landing": BASE.format(t="产品介绍", css="", body="""<h1>让排班更简单</h1><p>为中小团队设计的排班工具，十分钟完成一周排班，自动避开冲突。</p>
 <p><a class="btn" href="#price">查看价格</a></p><h2 id="price">价格</h2><p>基础版每月 49 元，包含全部核心功能。</p>"""),
 "settings": BASE.format(t="设置", css="input,select{width:100%;max-width:420px;padding:0 10px}", body="""<h1>账号设置</h1>
 <form><label for="name">显示名称</label><input id="name" name="name" value="王小明">
 <label for="lang">界面语言</label><select id="lang" name="lang"><option>简体中文</option><option>English</option></select>
 <p><button type="submit">保存设置</button></p></form>"""),
 "dark": BASE.format(t="深色页面", css="@media (prefers-color-scheme: dark){body{color:#f2f5f9;background:#141a22}.card{border-color:#3a4656}}",
   body="""<h1>夜间模式</h1><p>这页支持系统深色模式，正文在两种配色下都保持足够对比度。</p><p><button type="button">知道了</button></p>"""),
 "rtl": BASE.format(t="RTL", css="", body="""<h1>双向文本</h1><p dir="rtl" lang="ar">مرحبا بالعالم، هذا نص عربي للاختبار.</p><p>中文段落与阿拉伯语段落混排时不应溢出。</p>"""),
 "long-form": BASE.format(t="长文", css="", body="<h1>使用说明</h1>" + "".join(
   f"<h2>第{i}节</h2><p>这是第{i}节的说明文字，内容足够长以形成真实段落，行高与字号都适合中文阅读。</p>" for i in range(1,9))),
}
