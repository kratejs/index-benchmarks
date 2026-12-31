"""Check every stdout against independent oracles. Includes process launch and shutdown."""
from pathlib import Path
import hashlib
import os
import subprocess as sp
import sys
from common import ROOT, collect, recorded_process

sys.path.insert(0,str(ROOT))
from automation.cli_matrix import FIXTURES, HOSTS, binary

CASES = {
    'launch': ('var answer=42;', 42),
    'json': ("""var answer=0;
for (var i=0;i<1000;i++){
  var item=JSON.parse(JSON.stringify({name:"index", id:i, tags:[true,false]}));
  answer+=item.id+item.name.length+(item.tags[0]?1:0);
}""", sum(range(1000))+6000),
    'sort': ("""var a=[],answer=0;
for (var i=0;i<4096;i++) a.push((i*283)%4096);
a.sort(function(a,b){return a-b});
for(var j=0;j<a.length;j++) answer+=a[j]*(j+1);""", sum(i*(i+1) for i in range(4096))),
}
PRINT = '\nif(typeof print==="function"){print(answer)}else{console.log(answer)}\n'


def output(*cmd):
    return sp.check_output(cmd, text=True, timeout=60).strip()


def apt(name):
    return output('dpkg-query','-W','-f=${Version}',name)


def execute(group, tools, cases):
    meta = {}
    for key,(src,expected) in cases.items():
        filename=group+'-'+key+'.js'
        Path(filename).write_text(src)
        meta[key]=dict(filename=filename, expected=str(expected), sha256=hashlib.sha256(src.encode()).hexdigest())
    def run(tool, n):
        times, observed, peaks = {}, {}, []
        for key,case in meta.items():
            elapsed, peak, answer = recorded_process([*tools[tool][0],case['filename']])
            if answer != case['expected']:
                raise ValueError((tool,key,answer[:100],case))
            times[key+'_ms']=elapsed
            peaks.append(peak)
            observed[key] = dict(stdout=answer, rss_mib=peak)
        return dict(**times,peak_rss_mib=max(peaks)),observed
    collect(group, {t:v for t,(_,v) in tools.items()}, run, dict(cases=meta,
            commands={t:[os.path.basename(a) if os.path.isabs(a) else a for a in cmd] for t,(cmd,_) in tools.items()}))


def main():
    opon=(['./opon/target/release/opon'],output('git','-C','opon','rev-parse','HEAD'))
    node=output('node','-v')
    engine={
        'opon': opon,
        'v8': (['node'],output('node','-p','process.versions.v8')+' via Node '+node),
        'javascriptcore': (['./jsc'], apt('libjavascriptcoregtk-4.1-dev')),
        'spidermonkey': (['js115'], apt('libmozjs-115-dev')),
        'quickjs': (['./quickjs-2026-06-04/qjs'],'2026-06-04'),
        'quickjs-ng': (['./ng'],'0.19.0'),
        'boa': (['./boa'],'0.22'),
        'hermes': (['./hermes'],'0.13.0'),
        'jerryscript': (['./jerryscript-3.0.0/build/bin/jerry'],'3.0.0'),
    }
    runtime={
        'node-js': (['node'],node),
        'opon': opon,
        'deno': ([binary(Path.cwd(),'deno'),'run','--no-prompt','--no-config'],HOSTS['deno'][1]),
        'bun': ([binary(Path.cwd(),'bun'),'run'],HOSTS['bun'][1]),
    }
    execute('engine',engine,{k:(s+PRINT,v) for k,(s,v) in CASES.items()})
    execute('runtime',runtime,FIXTURES)


if __name__ == '__main__':
    main()
