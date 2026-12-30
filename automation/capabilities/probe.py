"""Functional checks. Each expression must produce the expected value, twice."""
from pathlib import Path
import json
import os
import platform
import subprocess
import sys
import tempfile

# One capability per isolated expression. Absence or failure is not an unsupported verdict.
TESTS = {
    "Array mapping": ("[1,2].map(x=>x*3).join(',')", "3,6"),
    "Array flattening": ("[1,[2,3]].flat().join('')","123"),
    "Stable sort": ("[[1,'a'],[1,'b'],[0,'c']].sort((a,b)=>a[0]-b[0]).map(x=>x[1]).join('')","cab"),
    "Non-mutating sort": ("[2,1].toSorted().join('')","12"),
    "Array grouping": ("Object.groupBy([1,2,3],x=>x%2)[1].length",2),
    "Map keys": ("new Map([[true,3]]).get(true)",3),
    "Set deduplication": ("new Set([1,1,2]).size",2),
    "Set intersection": ("new Set([1,2]).intersection(new Set([2,3])).size",1),
    "Weak collections": ("(()=>{const k={};return new WeakMap([[k,42]]).get(k)})()",42),
    "Big integers": ("String(9007199254740993n+1n)","9007199254740994"),
    "Typed arrays": ("new Uint8Array([256,258])[1]",2),
    "DataView byte order": ("(()=>{let v=new DataView(new ArrayBuffer(2));v.setUint16(0,513,true);return v.getUint8(1)})()",2),
    "Resizable buffers": ("(()=>{let b=new ArrayBuffer(2,{maxByteLength:4});b.resize(4);return b.byteLength})()",4),
    "JSON reviver": ("JSON.parse('[1]',(k,v)=>k==='0'?v+1:v)[0]",2),
    "Optional chaining": ("({}).missing?.field??42",42),
    "Private class fields": ("new(class{#x=4; get(){return this.#x}})().get()",4),
    "Destructuring defaults": ("(({a=7})=>a)({})",7),
    "Object rest": ("(({a,...b})=>b.c)({a:1,c:8})",8),
    "Generators": ("[...(function*(){yield 2;yield 4})()].join('')","24"),
    "Iterator helpers": ("[1,2].values().map(x=>x*3).toArray().join('')","36"),
    "Proxy getter": ("new Proxy({},{get:()=>7}).x",7),
    "Symbol keys": ("Object.getOwnPropertySymbols({[Symbol('s')]:1}).length",1),
    "Reflect apply": ("Reflect.apply(Math.max,null,[1,4])",4),
    "Unicode normalization": (r"'e\u0301'.normalize('NFC').length",1),
    "Unicode property matching": (r"/\p{Letter}/u.test('é')",True),
    "Named capture groups": ("/(?<n>ab)/.exec('abc').groups.n","ab"),
    "Regex lookbehind": ("/(?<=a)b/.test('ab')",True),
    "String replacement": ("'aba'.replaceAll('a','x')","xbx"),
    "Date UTC formatting": ("new Date(0).toISOString()","1970-01-01T00:00:00.000Z"),
    "Locale number formatting": ("new Intl.NumberFormat('en-US').format(12345)","12,345"),
    "Grapheme segmentation": ("[...new Intl.Segmenter('en').segment('🇬🇧')].length",1),
    "Error causes": ("new Error('test',{cause:4}).cause",4),
    "Promise resolvers": ("typeof Promise.withResolvers().resolve","function"),
    "URL parsing": ("new URL('/a','https://example.org').pathname","/a"),
    "Query parameter encoding": ("new URLSearchParams({a:'b c'}).toString()","a=b+c"),
    "UTF-8 encoding": ("new TextEncoder().encode('é').length",2),
    "Structured clone": ("structuredClone({a:[3]}).a[0]",3),
    "WebAssembly validation": ("WebAssembly.validate(new Uint8Array([0,97,115,109,1,0,0,0]))",True),
    "Stream reader": ("new ReadableStream().getReader().releaseLock()===undefined",True),
    "Abort signal": ("(()=>{let c=new AbortController();c.abort();return c.signal.aborted})()",True),
}
# Browser host APIs must not be credited to an embedded engine.
HOST_ONLY = list(TESTS)[-7:]


def run(host,version,evaluate):
    tests={}
    for name,(expression,expected) in TESTS.items():
        if name in HOST_ONLY and host not in ('bun','node-js','deno','opon'):
            continue
        source='('+expression+') === '+json.dumps(expected)
        tests[name]=[evaluate(source) for _ in range(2)]
    passed=sum(v==['pass','pass'] for v in tests.values())
    if passed<5:
        raise RuntimeError('Control failure for '+host)
    print(host,passed,len(tests),flush=True)
    return dict(version=version,tests=tests)


def environment(data):
    system={'Darwin':'mac','Windows':'windows','Linux':'linux'}[data['os']]
    arch={'x86_64':'x64','amd64':'x64','arm64':'arm64','aarch64':'arm64'}[data['architecture'].lower()]
    return system+'-'+arch


def collect(mode,folder):
    reports={}
    if mode=='browser':
        from playwright.sync_api import sync_playwright, Error
        with sync_playwright() as pw:
            for name,host in [('chromium','v8'),('firefox','spidermonkey'),('webkit','javascriptcore')]:
                browser=getattr(pw,name).launch()
                page=browser.new_page()
                def evaluate(code):
                    try:
                        return 'pass' if page.evaluate('()=>('+code+')') is True else 'mismatch'
                    except Error:
                        if not browser.is_connected() or page.is_closed():
                            raise
                        return 'error'
                reports[host]=run(host,name+' '+browser.version,evaluate)
                browser.close()
    else:
        tools={}
        if mode in ('cli','runtimes'):
            from automation.cli_matrix import binary, HOSTS
            host=environment(dict(os=platform.system(),architecture=platform.machine()))
            pins=json.loads(Path(__file__).with_name('runtime-pins.json').read_text())
            hosts=HOSTS if host=='linux-x64' else pins[host]
            for name,(_,version,_) in hosts.items():
                path=binary(folder,name,hosts)
                line=subprocess.check_output([path,'--version'],text=True).splitlines()[0]
                expected='deno '+version if name=='deno' else version
                if line!=expected and not (name=='deno' and line.startswith(expected+' (')):
                    raise ValueError(f'Unexpected version for {name}: {line!r}')
                args=['--no-config','--no-prompt'] if name=='deno' else []
                tools[name]=([path,'run',*args],version)
        if mode in ('cli','opon'):
            opon='opon/target/release/opon'+('.exe' if os.name=='nt' else '')
            tools['opon']=([opon],subprocess.check_output(['git','-C','opon','rev-parse','HEAD'],text=True).strip())
        elif mode=='quick':
            tools={name:([path],subprocess.check_output(['git','-C',name,'rev-parse','HEAD'],text=True).strip()) for name,path in [('quickjs','./quickjs/qjs'),('quickjs-ng','./quickjs-ng/build/qjs')]}
        elif mode=='node':
            tools={'node-js':(['node'],subprocess.check_output(['node','-v'],text=True).strip())}
        if not tools:
            raise ValueError('Unknown runtime group')
        for host,(cmd,version) in tools.items():
            def evaluate(code):
                script=folder/'test.js'
                script.write_text("console.log(("+code+")?'pass':'mismatch');",encoding="utf-8")
                try:
                    r=subprocess.run([*cmd,script],capture_output=True,timeout=10)
                except subprocess.TimeoutExpired:
                    return 'timeout'
                if r.returncode:
                    return 'error'
                return 'pass' if r.stdout.strip()==b'pass' else 'mismatch'
            reports[host]=run(host,version,evaluate)
    return reports


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        payload=dict(revision=os.environ['GITHUB_SHA'],os=platform.system(),architecture=platform.machine(),
                     reports=collect(sys.argv[1],Path(tmp)))
    Path('probes.json').write_text(json.dumps(payload,indent=2))
