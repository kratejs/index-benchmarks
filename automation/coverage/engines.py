"""Fresh-process latency incl. the shell. No claim of standalone VM speed."""
from record import save
from pathlib import Path
import subprocess as sp
import time


def output(*cmd):
    return sp.check_output(cmd, text=True, timeout=60).strip()


def apt(name):
    return output('dpkg-query','-W','-f=${Version}',name)


tools = {
    'opon': ('./opon/target/release/opon', '1afc85aa53'),
    'v8': ('node', output('node','-p','process.versions.v8')+' via Node '+output('node','-v')),
    'javascriptcore': ('./jsc', apt('libjavascriptcoregtk-4.1-dev')),
    'spidermonkey': ('js115', apt('libmozjs-115-dev')),
    'quickjs': ('./quickjs-2026-06-04/qjs','2026-06-04'),
    'quickjs-ng': ('./ng','0.19.0'),
    'boa': ('./boa','0.22'),
    'hermes': ('./hermes','0.13.0'),
    'jerryscript': ('./jerryscript-3.0.0/build/bin/jerry','3.0.0'),
}
cases = {
    'launch_ms': ('var answer=42;', 42),
    'json_ms': ("""var answer=0;
for (var i=0;i<1000;i++){
  var item=JSON.parse(JSON.stringify({name:"index", id:i, tags:[true,false]}));
  answer+=item.id+item.name.length+(item.tags[0]?1:0);
}""", sum(range(1000))+6000),
    'sort_ms': ("""var a=[],answer=0;
for (var i=0;i<4096;i++) a.push((i*283)%4096);
a.sort(function(a,b){return a-b});
for(var j=0;j<a.length;j++) answer+=a[j]*(j+1);""", sum(i*(i+1) for i in range(4096))),
}
for key,(src,_) in cases.items():
    Path(key+'.js').write_text(src+'\nif(typeof print==="function"){print(answer)}else{console.log(answer)}\n')
rows = {t: [] for t in tools}
failed = set()
for n in range(len(tools)+1):
    ids=list(tools)
    for tool in ids[n:]+ids[:n]:
        if tool in failed:
            continue
        cmd,version=tools[tool]
        row={}
        try:
            for k,(_,expected) in cases.items():
                start=time.perf_counter()
                text=output(cmd,k+'.js')
                row[k]=(time.perf_counter()-start)*1000
                if text != str(expected):
                    raise ValueError((k,text[:120],expected))
        except Exception as e:
            failed.add(tool)
            print(tool,e,flush=True)
            continue
        if n:
            rows[tool].append(row)
        if n == len(tools):
            save('engine','shell',tool,version,
                 'Linux x64. Nine fresh processes per task after warmup, rotating order. Each latency includes shell startup. V8 uses Node.js. Exact checksums required for 1,000 JSON round trips and 4,096 sorted integers.',
                 rows[tool],shell=cmd,checksums={k:v for k,(_,v) in cases.items()})
if failed:
    raise SystemExit(str(failed))
