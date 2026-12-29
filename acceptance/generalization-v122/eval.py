from pathlib import Path
import os,sys,tempfile,subprocess,json,re,concurrent.futures
here=Path(__file__).parent
root=Path(sys.argv[1]).resolve()
def test(case):
 i,lang,q,want=case
 chart=i>18
 argv=['search',q,'--domain','chart','--json'] if chart else ['system',q,'-p','Generalization']
 with tempfile.TemporaryDirectory() as t:
  env=dict(os.environ,HOME=t,USERPROFILE=t,APPDATA=t,LOCALAPPDATA=t,XDG_CONFIG_HOME=t,DESIGN_REGISTRIES_OFFLINE="1",DESIGN_SEMANTIC="0",DESIGN_SEMANTIC_RERANK="0")
  p=subprocess.run([sys.executable,'-I','-B','-X','utf8','scripts/design.py',*argv],cwd=root,capture_output=True,encoding='utf8',env=env,timeout=90)
 assert p.returncode in [0,1],(q,p.stderr)
 if chart:
  rows=json.loads(p.stdout)['results']
  got=rows[0]['Data Type'] if rows else 'NONE'
  assert bool(rows)==(p.returncode==0),q
 else:
  m=re.search(r'recommendation: (\w+) \(',p.stderr)
  got=m[1] if m and not p.returncode else 'NONE'
 return dict(i=i,lang=lang,query=q,track='chart' if chart else 'route',want=want,got=got,ok=want==got)
cases=[]
for i,line in enumerate((here/'holdout.txt').read_text('utf-8-sig').splitlines(),1):
 want,en,zh=line.split('|')
 cases.extend([(i,'en',en,want),(i,'zh',zh,want)])
assert len(cases)==80
with concurrent.futures.ThreadPoolExecutor(3) as ex: rows=list(ex.map(test,cases))
(here/(sys.argv[2]+'.json')).write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf8')
for key in ['en','zh','chart','route']:
 sub=[r['ok'] for r in rows if key in (r['lang'],r['track'])]
 print(key,sum(sub),len(sub))
print([(r['i'],r['lang'],r['got']) for r in rows if not r['ok']])
