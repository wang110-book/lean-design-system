"""Create an isolated two-page acceptance project after native generate_system.

Use a fresh directory with Studio MASTER.md and CSS tokens. The --repair
operation only replaces the exact defective test page written by this script.
"""
import argparse
import json
from pathlib import Path

CSS = """
*{box-sizing:border-box}
body{margin:0;background:var(--color-background);color:var(--color-foreground);font:16px/1.6 system-ui,sans-serif}
main{max-width:720px;margin:6vh auto;padding:20px}
header,nav{display:flex;align-items:center;flex-wrap:wrap;gap:12px}
header{justify-content:space-between}
a{display:inline-flex;align-items:center;min-height:44px;color:var(--color-primary)}
h1{font-size:28px;margin:24px 0 16px;line-height:1.35}
section{background:var(--color-card);padding:24px;border-radius:12px;border:1px solid #94a3b8}
button,input{display:block;font:inherit;min-height:48px;width:100%;border-radius:8px;padding:10px 16px}
input{border:1px solid #475569;margin:6px 0 20px}
button{border:none;background:var(--color-primary);color:var(--color-on-primary);font-weight:600;cursor:pointer}
button:hover{filter:brightness(.9)}button:active{transform:scale(.98)}
:focus-visible{outline:3px solid #92400e;outline-offset:3px}
strong{font-size:32px}p{color:var(--color-muted-foreground)}
"""
HEAD = """<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Studio · {title}</title><link rel="stylesheet" href="design-system/studio/tokens.css">
<link rel="stylesheet" href="studio.css"><body><main>
<header><b>Studio</b><nav><a href="dashboard.html">仪表盘</a><a href="settings.html">个人设置</a></nav></header>
<h1>{title}</h1><section>"""
DASH = HEAD.format(title="工作区仪表盘") + """
本月活跃成员<br><strong>1,284</strong><p>较上月增长 7%</p>
<button id="details">查看成员明细</button><p role="status" id="status">本月汇总</p>
</section></main><script>document.querySelector('#details').onclick=()=>{
document.querySelector('#status').textContent='新增成员 84 人'}</script></body></html>"""
GOOD = HEAD.format(title="个人设置") + """
<label for="name">显示名称</label><input id="name" value="Team">
<button id="save">保存设置</button><p role="status" id="status">尚未保存</p>
</section></main><script>document.querySelector('#save').onclick=()=>{
document.querySelector('#status').textContent='已保存 '+document.querySelector('#name').value}</script></body></html>"""
BAD = GOOD.replace("<body>", """<style>:root{--color-primary:#7c2353}
section{width:660px}button{border-radius:25px}</style><body>""").replace("已保存 ", "未保存 ")
PLAN = dict(master="design-system/studio/MASTER.md", components={"primary":"button"},
            pages=[dict(path="dashboard.html", flows=[dict(name="查看成员", steps=[
                {"click":"#details"},{"expect":"#status","text":"新增成员 84 人"}])]),
                   dict(path="settings.html", flows=[dict(name="保存名字", steps=[
                {"fill":"#name","value":"Studio"},{"click":"#save"},
                {"expect":"#status","text":"已保存 Studio"}])])])


def prepare(root, repair=False):
    page = root/"settings.html"
    if repair:
        if page.read_bytes() != BAD.encode():
            raise ValueError("Not the expected defective fixture")
        page.write_bytes(GOOD.encode())
        return
    for name in ("MASTER.md","tokens.css","pages/dashboard.md","pages/settings.md"):
        if not (root/"design-system/studio"/name).is_file():
            raise ValueError("Generate the Studio system and both page overrides first")
    files = {"studio.css":CSS,"dashboard.html":DASH,"settings.html":BAD,
             "review.json":json.dumps(PLAN,ensure_ascii=False,indent=2)}
    if any((root/name).exists() for name in files):
        raise FileExistsError("Use a clean project")
    for name, data in files.items():
        with (root/name).open("xb") as stream:
            stream.write(data.encode())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--repair", action="store_true")
    args = parser.parse_args()
    prepare(args.root,args.repair)
