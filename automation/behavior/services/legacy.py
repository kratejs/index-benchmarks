"""Separate negative control, excluded from supported feature totals."""
from pathlib import Path
import json,os,tempfile,subprocess
exe=Path(os.environ['TOOLS'])/'zola'
observations=[]
for _ in range(2):
 with tempfile.TemporaryDirectory() as td:
  root=Path(td)
  files={'zola.toml':'base_url="https://example.org/"\n','templates/page.html':'<article>{{ page.content | safe }}</article>','templates/shortcodes/garden.html':'<b>Tree-{{ label }}</b>','content/leaf.md':'+++\ntitle="Leaf"\n+++\n{{ garden(label="Maple") }}\n'}
  for p,text in files.items():f=root/p;f.parent.mkdir(exist_ok=True,parents=True);f.write_text(text)
  cmd=[exe,'build'];proc=subprocess.run(cmd,cwd=td,capture_output=True,text=True,timeout=10,env={'HOME':td,'TMPDIR':td,'PATH':os.defpath,'RAYON_NUM_THREADS':'2'})
  output=proc.stdout+proc.stderr
  print(proc.returncode,output.replace(td,'<fixture>')[-360:])
  observations.append({'code':proc.returncode,'diagnostic':output.replace(td,'<fixture>')[-360:]})

entry={'id':'zola','name':'Shortcodes','track':'tooling','version':'0.23.6',
       'scenario':'Invoke a legacy shortcodes template in Markdown. Check that the build rejects the garden function.',
       'expected':'Unknown function garden',
       'actual':['Unknown function garden' if r['code']==1 and 'Unknown function `garden`' in r['diagnostic']
                 else 'different result' for r in observations]}
Path(os.environ['CHECKS_OUT']).write_text(json.dumps([entry],indent=2)+'\n')
