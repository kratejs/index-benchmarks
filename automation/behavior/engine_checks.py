"""Unranked, two fresh processes per feature. Supply --tool ID PATH VERSION repeatedly.

The caller verifies each release pin. No installation or third-party requests.
Only temporary local files and numeric loopback endpoints are used. The version
string identifies the host binary, including the shell around an embedded VM.
"""

import argparse
import dataclasses
import sys
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

ENGINES = {
    "opon",
    "v8",
    "javascriptcore",
    "spidermonkey",
    "quickjs",
    "quickjs-ng",
    "boa",
    "hermes",
    "jerryscript",
}
RUNTIMES = {"opon", "node-js", "bun", "deno"}


@dataclasses.dataclass
class Check:
    name: str
    scenario: str
    expected: str
    source: str
    ext: str = "js"
    files: dict = dataclasses.field(default_factory=dict)
    flags: tuple = ()
    stdin: str = ""
    mode: str = "script"


DEPS = {"dep.mjs": "export let n=40; export function add(){n+=2;} export default n;"}
BJSON = """import * as binary from 'qjs:bjson';
const original={items:[7,11], name:'river'};
const buf=binary.write(original);
original.items[0]=0;
const copy=binary.read(buf,0,buf.byteLength);
out(copy.name+'-'+(copy.items[0]+copy.items[1]));"""
TYPED = "var data=new Uint8Array([1,257,258]); data.subarray(1)[0]=9; out(data.join(','));"
TEMPORAL = "out(Temporal.PlainDate.from('2024-02-28').add({days:1}).toString());"
WASM = """var bytes=new Uint8Array([0,97,115,109,1,0,0,0,1,5,1,96,0,1,127,
  3,2,1,0,7,5,1,1,102,0,0,10,6,1,4,0,65,42,11]);
var moduleObject=new WebAssembly.Module(bytes);
out(new WebAssembly.Instance(moduleObject).exports.f());"""
C = Check


def engines(tool):
    yield C(
        "Regular expressions",
        "Capture a word and number, then reorder the groups in a replacement.",
        "17/fox",
        "out('fox-17'.replace(/^([a-z]+)-([0-9]+)$/, '$2/$1'));",
    )
    yield C(
        "JSON parsing",
        "Parse an array of two records and sum their numeric fields.",
        "42",
        """var rows=JSON.parse('[{"n":17},{"n":25}]'); out(rows[0].n+rows[1].n);""",
    )
    if tool in {"quickjs", "javascriptcore", "v8", "hermes", "spidermonkey"}:
        yield C(
            "Script execution",
            "Run a script that computes the sum of the first nine positive integers.",
            "45",
            "var total=0;for(var j=1;j<=9;j++)total+=j;out(total);",
        )
    if tool in {"opon", "quickjs", "quickjs-ng", "v8", "javascriptcore"}:
        yield C(
            "Exception handling",
            "Catch a RangeError inside JavaScript and recover its name and message.",
            "RangeError: range",
            "try{throw new RangeError('range')}catch(e){out(e.name+': '+e.message)}",
        )
    if tool in {"boa", "hermes", "jerryscript", "opon"}:
        yield C(
            "Typed arrays",
            "Write through a shared Uint8Array view and read the wrapped bytes from the original array.",
            "1,9,2",
            TYPED,
        )
    if tool == "jerryscript":
        yield C(
            "Big integers",
            "Multiply a BigInt above the safe Number range by three.",
            "27021597764222979",
            "out(String(BigInt('9007199254740993')*BigInt(3)));",
        )
    if tool in {"v8", "javascriptcore", "spidermonkey", "boa", "opon", "hermes"}:
        yield C(
            "Internationalization",
            "Format 12,345 in German with grouping and two fractional digits.",
            "12.345,00",
            "out(new Intl.NumberFormat('de-DE',{minimumFractionDigits:2}).format(12345));",
        )
    if tool in {"javascriptcore", "spidermonkey", "boa"}:
        yield C(
            "Temporal API",
            "Advance a Temporal.PlainDate by one day across the 2024 leap day.",
            "2024-02-29",
            TEMPORAL,
        )
    if tool in {"v8", "javascriptcore", "spidermonkey", "quickjs-ng"}:
        yield C(
            "WebAssembly API",
            "Compile and instantiate a minimal inline WebAssembly module, then call its export.",
            "42",
            WASM,
        )
    if tool in {"v8", "javascriptcore"}:
        yield C(
            "Weak references",
            "Dereference a WeakRef while its JavaScript target is still alive.",
            "42",
            "var target={n:42};var ref=new WeakRef(target);out(ref.deref().n);",
        )
        yield C(
            "Finalizers",
            "Register and unregister a target before collection. No finalizer timing is measured.",
            "true,false",
            """var reg=new FinalizationRegistry(function(){});var key={},item={};
reg.register(item,1,key);out([reg.unregister(key),reg.unregister(key)].join(','));""",
        )
    if tool == "javascriptcore":
        yield C(
            "Atomics",
            "Add to an Int32Array with Atomics and read back the result in one thread.",
            "35,42",
            "var a=new Int32Array([35]);out([Atomics.add(a,0,7),Atomics.load(a,0)].join(','));",
        )
    if tool in {"jerryscript", "quickjs", "opon"}:
        yield C(
            "Shared memory",
            "Write through one view over a SharedArrayBuffer and read from another in the same thread.",
            "42",
            "var buf=new SharedArrayBuffer(8);new Int32Array(buf)[1]=42;out(new Int32Array(buf)[1]);",
        )
    if tool in {"v8", "quickjs", "quickjs-ng", "boa", "spidermonkey", "javascriptcore", "jerryscript"}:
        yield C(
            "Promise objects",
            "Construct a JavaScript promise, chain a handler and inspect both objects.",
            "true,true,true",
            """var a=new Promise(function(resolve){resolve(7)});var b=a.then(function(n){return n*6});
out([a instanceof Promise,b instanceof Promise,a!==b].join(','));""",
        )
    if tool in {"opon", "quickjs", "quickjs-ng", "v8", "boa", "jerryscript", "hermes", "spidermonkey"}:
        yield C(
            "Promises and microtasks",
            "Chain two promise callbacks and confirm synchronous work completes first.",
            "sync,6,42",
            """var seen=[]; Promise.resolve(6).then(function(n){seen.push(n);return n*7})
.then(function(n){seen.push(n);out(seen.join(','))});seen.push('sync');""",
        )
    if tool == "boa":
        yield C(
            "Promise resolvers",
            "Settle a promise with its external resolver and observe the fulfillment value.",
            "42",
            "var p=Promise.withResolvers();p.promise.then(out);p.resolve(42);",
        )
    if tool in {"opon", "quickjs", "quickjs-ng", "v8", "boa", "jerryscript", "spidermonkey"}:
        options = {
            "boa": ("--module",),
            "jerryscript": ("--module",),
            "spidermonkey": ("--module",),
        }.get(tool, ())
        yield C(
            "Module loading",
            "Import a sibling ES module and call an exported function that changes a live binding.",
            "42",
            "import {add,n} from './dep.mjs';add();out(n);",
            "mjs",
            DEPS,
            options,
        )
        yield C(
            "Module namespaces",
            "Read a live named export and an unchanged default value from a module namespace.",
            "40,42",
            "import * as ns from './dep.mjs';ns.add();out([ns.default,ns.n].join(','));",
            "mjs",
            DEPS,
            options,
        )
    if tool in {"v8", "spidermonkey"}:
        yield C(
            "Top-level await",
            "Await a fulfilled promise at the top level of an ES module.",
            "42",
            "out(await Promise.resolve(6*7));",
            "mjs",
            flags=("--module",) if tool == "spidermonkey" else (),
        )
    if tool in {"v8", "jerryscript"}:
        is_jerry = tool == "jerryscript"
        scenario = (
            "Read the default export via import() in the stock shell and again using a C host with an import callback."
            if is_jerry
            else "Dynamically import a local module and read its default export."
        )
        yield C(
            "Dynamic imports",
            scenario,
            "CLI 40, host 40" if is_jerry else "40",
            "import('./dep.mjs').then(function(ns){out(ns.default)},function(e){out(e.name)});",
            "js",
            DEPS,
        )
    if tool in {"quickjs", "quickjs-ng"}:
        name = "qjs:" if tool == "quickjs-ng" else ""
        yield C(
            "Timers",
            "Run a timer from the shell’s os module after synchronous setup.",
            "ready",
            "import * as os from '"
            + name
            + "os';let x='before';os.setTimeout(()=>out(x),1);x='ready';",
            "mjs",
        )
        yield C(
            "File system API",
            "Write and close a temporary file with the std module, then read it back.",
            "oak-42",
            "import * as std from '"
            + name
            + """std';const f=std.open('sample.txt','w');
f.puts('oak-42');f.close();out(std.loadFile('sample.txt'));""",
            "mjs",
        )
    if tool in {"quickjs-ng", "opon"}:
        yield C(
            "Binary serialization",
            "Round-trip an object through bjson, changing the original before decoding.",
            "river-18",
            BJSON,
            "mjs",
        )


def runtimes(tool):
    skip = tool == "opon"
    yield C(
        "Script execution",
        "Run a file that calculates the sum of the squares of 3 and 4.",
        "25",
        "out([3,4].reduce((n,x)=>n+x*x,0));",
    )
    yield C(
        "TypeScript loading",
        "Execute a local .ts file with a type alias and annotated function.",
        "42",
        "type Pair={a:number,b:number};function sum(p:Pair):number{return p.a+p.b}out(sum({a:17,b:25}));",
        "ts",
    )
    yield C(
        "ES module loading",
        "Import a sibling ES module and verify a named binding changes after a function call.",
        "42",
        "import {n,add} from './dep.mjs';add();out(n);",
        "mjs",
        DEPS,
    )
    yield C(
        "CommonJS loading",
        "Require a local .cjs file twice and verify both references share one exported object.",
        "42",
        "const a=require('./box.cjs');a.value+=2;out(require('./box.cjs').value);",
        "cjs",
        {"box.cjs": "module.exports={value:40};"},
        ("--allow-read=.",) if tool == "deno" else (),
    )
    if tool in {"node-js", "bun"}:
        yield C(
            "Dynamic imports",
            "Use import() to load a local ES module and read its default export.",
            "40",
            "import('./dep.mjs').then(ns=>out(ns.default));",
            "mjs",
            DEPS,
        )
    if tool in {"node-js", "opon"}:
        yield C(
            "Top-level await",
            "Suspend an ES module until a promise resolves and double its value.",
            "42",
            "const n=await Promise.resolve(21);out(2*n);",
            "mjs",
        )
    if tool != "deno":
        yield C(
            "Timers",
            "Set a one-shot timer and verify that it runs after the rest of the script.",
            "ready",
            "let s='before';setTimeout(()=>out(s),1);s='ready';",
        )
    if skip:
        yield C(
            "Promises and microtasks",
            "Confirm queueMicrotask runs before a zero-delay timer in the CLI.",
            "now,job,timer",
            """const t=[];queueMicrotask(()=>t.push('job'));
setTimeout(()=>{t.push('timer');out(t.join(','))},0);t.push('now');""",
        )
        yield C(
            "File system API",
            "Write text to a scratch file and read it again through the standard library.",
            "oak-42",
            """import * as std from 'qjs:std';
const f=std.open('note.txt','w');f.puts('oak-42');f.close();out(std.loadFile('note.txt'));""",
            "mjs",
        )
        yield C(
            "Binary serialization",
            "Encode and decode a nested array with the CLI’s bjson module.",
            "42",
            """import * as b from 'qjs:bjson';const x=b.write([[40,2]]);
const a=b.read(x,0,x.byteLength);out(a[0][0]+a[0][1]);""",
            "mjs",
        )
        yield C(
            "Shared memory",
            "Read a value through a second typed view sharing the same SharedArrayBuffer.",
            "17",
            "const b=new SharedArrayBuffer(4);new Uint8Array(b)[0]=17;out(new Uint8Array(b)[0]);",
        )
        yield C(
            "Node.js compatibility",
            "Enable the experimental Node layer and join two path segments using node:path.",
            "a/b",
            "out(require('node:path').posix.join('a','b'));",
            "cjs",
            flags=("--node",),
        )
        return
    yield C(
        "Blob API",
        "Slice a multipart UTF-8 Blob at a byte boundary and decode its final bytes.",
        "é",
        """const blob=new Blob(['one','é']);out(await blob.slice(3).text());""",
        "mjs",
    )
    yield C(
        "FormData",
        "Append two values under the same key and check their order with getAll().",
        "oak,elm",
        "const f=new FormData();f.append('k','oak');f.append('k','elm');out(f.getAll('k').join(','));",
    )
    yield C(
        "Web streams",
        "Pipe two values through a TransformStream and collect them asynchronously.",
        "6,15",
        """const r=new ReadableStream({start(c){c.enqueue(2);c.enqueue(5);c.close()}});
const t=new TransformStream({transform(v,c){c.enqueue(v*3)}});const xs=[];
for await(const n of r.pipeThrough(t))xs.push(n);out(xs.join(','));""",
        "mjs",
    )
    yield C(
        "Broadcast channels",
        "Pass a structured message between two named channels in the same process.",
        "42",
        """const a=new BroadcastChannel('index-check'),b=new BroadcastChannel('index-check');
const deadline=setTimeout(()=>{a.close();b.close();out('no message')},2000);
b.onmessage=e=>{clearTimeout(deadline);out(e.data.n+2);a.close();b.close()};a.postMessage({n:40});""",
    )
    compression = {
        "node-js": """import {gzipSync,gunzipSync} from 'node:zlib';
out(gunzipSync(gzipSync('hello-42')).toString());""",
        "bun": """const gz=Bun.gzipSync(new TextEncoder().encode('hello-42'));
out(new TextDecoder().decode(Bun.gunzipSync(gz)));""",
        "deno": """const data=new Blob(['hello-42']).stream().pipeThrough(new CompressionStream('gzip'))
.pipeThrough(new DecompressionStream('gzip'));out(await new Response(data).text());""",
    }
    yield C(
        "Compression",
        "Compress a text payload with gzip, decompress it and compare the full text.",
        "hello-42",
        compression[tool],
        "mjs",
    )
    env = {
        "node-js": "process.env.INDEX_SAMPLE",
        "bun": "Bun.env.INDEX_SAMPLE",
        "deno": "Deno.env.get('INDEX_SAMPLE')",
    }
    yield C(
        "Environment access",
        "Read a single synthetic variable supplied to the child process.",
        "green-42",
        "out(" + env[tool] + ");",
        flags=("--allow-env=INDEX_SAMPLE",) if tool == "deno" else (),
    )
    reads = {
        "node-js": """import {readFile,writeFile} from 'node:fs/promises';await writeFile('x','café');out(await readFile('x','utf8'));""",
        "bun": """await Bun.write('x','café');out(await Bun.file('x').text());""",
        "deno": """await Deno.writeTextFile('x','café');out(await Deno.readTextFile('x'));""",
    }
    yield C(
        "File system API",
        "Write and read a UTF-8 file in a fresh temporary directory.",
        "café",
        reads[tool],
        "mjs",
        flags=("--allow-read=.", "--allow-write=.") if tool == "deno" else (),
    )
    streams = {
        "node-js": """import {createReadStream} from 'node:fs';const stream=createReadStream('x',{highWaterMark:2});""",
        "bun": """const stream=Bun.file('x').stream();""",
        "deno": """const stream=(await Deno.open('x')).readable;""",
    }
    yield C(
        "File streaming",
        "Iterate a local file stream and count the bytes including a UTF-8 accented character.",
        "5",
        streams[tool] + "let n=0;for await(const chunk of stream)n+=chunk.length;out(n);",
        "mjs",
        {"x": "café"},
        ("--allow-read=.",) if tool == "deno" else (),
    )
    stdin = {
        "node-js": "let s='';for await(const chunk of process.stdin)s+=chunk;out(s.trim().toUpperCase());",
        "bun": "out((await Bun.stdin.text()).trim().toUpperCase());",
        "deno": "out((await new Response(Deno.stdin.readable).text()).trim().toUpperCase());",
    }
    yield C(
        "Standard input",
        "Pipe a line into the program and uppercase it after reading standard input.",
        "OAK",
        stdin[tool],
        "mjs",
        stdin="oak\n",
    )
    http = {
        "node-js": """import {createServer} from 'node:http';
const server=createServer((req,res)=>{res.writeHead(201);res.end(req.url.toUpperCase())});
await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
const port=server.address().port;const close=()=>server.close();""",
        "bun": """const server=Bun.serve({hostname:'127.0.0.1',port:0,fetch:r=>new Response(new URL(r.url).pathname.toUpperCase(),{status:201})});
const port=server.port;const close=()=>server.stop(true);""",
        "deno": """const server=Deno.serve({hostname:'127.0.0.1',port:0,onListen(){}},r=>new Response(new URL(r.url).pathname.toUpperCase(),{status:201}));
const port=server.addr.port;const close=()=>server.shutdown();""",
    }
    flags = ("--allow-net=127.0.0.1",) if tool == "deno" else ()
    yield C(
        "HTTP server API",
        "Bind an ephemeral loopback port, serve one request and check its status and transformed path.",
        "201 /OAK",
        http[tool]
        + """
try{const r=await fetch('http://127.0.0.1:'+port+'/oak');out(r.status+' '+await r.text())}finally{await close()}""",
        "mjs",
        flags=flags,
    )
    yield C(
        "HTTP client",
        "Fetch a loopback URL and combine the HTTP status with the decoded, lowercased response.",
        "201:/elm",
        http[tool]
        + """
try{const r=await fetch('http://127.0.0.1:'+port+'/elm');out(r.status+':'+(await r.text()).toLowerCase())}finally{await close()}""",
        "mjs",
        flags=flags,
    )
    if tool in {"node-js", "bun"}:
        sql = (
            "import {DatabaseSync as DB} from 'node:sqlite';"
            if tool == "node-js"
            else "import {Database as DB} from 'bun:sqlite';"
        )
        prep = "db.prepare" if tool == "node-js" else "db.query"
        yield C(
            "SQLite client",
            "Create an in-memory table, insert two records and aggregate them using SQL.",
            "42",
            sql
            + """const db=new DB(':memory:');db.exec('CREATE TABLE sample (n INTEGER); INSERT INTO sample VALUES (17),(25);');out("""
            + prep
            + """('SELECT SUM(n) AS total FROM sample').get().total);db.close();""",
            "mjs",
        )
    if tool in {"deno", "bun"}:
        yield C(
            "Node.js compatibility",
            "Join and normalize a relative POSIX path using the node:path compatibility API.",
            "root/b",
            "import {posix} from 'node:path';out(posix.join('root','a','..','b'));",
            "mjs",
        )
    if tool == "node-js":
        yield C(
            "Execution realms",
            "Evaluate a script in a fresh VM context and verify the caller’s variable is unchanged.",
            "42,7",
            """import {runInNewContext} from 'node:vm';let a=7;const values={a:21};
runInNewContext('a*=2',values);out([values.a,a].join(','));""",
            "mjs",
        )
        yield C(
            "Diagnostics channel",
            "Subscribe to a named channel, publish a message and unsubscribe before a second message.",
            "42",
            """import {channel} from 'node:diagnostics_channel';let n=0;const c=channel('test');
const f=x=>n+=x;c.subscribe(f);c.publish(42);c.unsubscribe(f);c.publish(8);out(n);""",
            "mjs",
        )
        yield C(
            "Worker threads",
            "Post a numeric value to a separate worker and return the computed result.",
            "42",
            """import {Worker} from 'node:worker_threads';
const w=new Worker(new URL('./child.mjs',import.meta.url));w.once('message',x=>{out(x);w.terminate()});w.postMessage(21);""",
            "mjs",
            {
                "child.mjs": "import {parentPort} from 'node:worker_threads';parentPort.once('message',x=>parentPort.postMessage(x*2));"
            },
        )
    if tool == "bun":
        yield C(
            "Abortable fetch",
            "Use an already aborted signal for both a loopback HTTP URL and an inline data URL.",
            "HTTP AbortError, data AbortError",
            """const c=new AbortController();c.abort();
const srv=Bun.serve({hostname:'127.0.0.1',port:0,fetch:()=>new Response('hello')});
async function result(url){try{const r=await fetch(url,{signal:c.signal});await r.text();return 'fetched'}catch(e){return e.name}}
try{out('HTTP '+await result('http://127.0.0.1:'+srv.port+'/')+', data '+await result('data:text/plain,hello'))}
finally{srv.stop(true)}""",
            "mjs",
        )
        yield C(
            "Cookie management",
            "Parse a cookie string, update one value, then read both named cookies.",
            "oak:blue",
            """const c=new Bun.CookieMap('tree=oak; shade=green');c.set('shade','blue');
out(c.get('tree')+':'+c.get('shade'));""",
        )
    if tool == "deno":
        yield C(
            "Temporal API",
            "Advance a Temporal.PlainDate by one day across the 2024 leap day.",
            "2024-02-29",
            TEMPORAL,
        )
        yield C(
            "Permission model",
            "Attempt to read a local fixture file without granting read permission.",
            "NotCapable",
            """try{await Deno.readTextFile('x');out('read succeeded')}catch(e){out(e.name)}""",
            "mjs",
            {"x": "sample"},
        )
    if tool in {"bun", "deno"}:
        yield C(
            "Worker threads" if tool == "bun" else "Web workers",
            "Exchange a message with a local module worker and verify the doubled response.",
            "42",
            """const w=new Worker(new URL('./worker.mjs',import.meta.url).href,{type:'module'});
w.onmessage=e=>{out(e.data);w.terminate()};w.postMessage(21);""",
            "mjs",
            {"worker.mjs": "self.onmessage=e=>self.postMessage(e.data*2)"},
            ("--allow-read=.",) if tool == "deno" else (),
        )


def more_engines(tool):
    if tool == "v8":
        yield C(
            "Binary serialization",
            "Round-trip nested data through the V8 serializer exposed by Node and mutate the original.",
            "oak,42",
            """import {serialize,deserialize} from 'node:v8';
const data={label:'oak',a:[42]},b=serialize(data);data.a[0]=0;const copy=deserialize(b);out([copy.label,copy.a[0]].join(','));""",
            "mjs",
        )
        yield C(
            "Code caching",
            "Create V8 cache data for a script in Node and use it to run the same source again.",
            "accepted,42",
            """import {Script} from 'node:vm';
const src='21*2',cache=new Script(src).createCachedData(),s=new Script(src,{cachedData:cache});
out([cache.length>0 && s.cachedDataRejected===false?'accepted':'rejected',s.runInThisContext()].join(','));""",
            "mjs",
        )
        yield C(
            "Memory reporting",
            "Read V8 heap statistics through Node and compare used, total and maximum heap sizes.",
            "true,true,true",
            """import {getHeapStatistics} from 'node:v8';
const h=getHeapStatistics();out([h.used_heap_size>0,h.used_heap_size<=h.total_heap_size,h.heap_size_limit>=h.used_heap_size].join(','));""",
            "mjs",
        )
    if tool in {"spidermonkey", "hermes", "jerryscript", "v8", "boa"}:
        yield C(
            "Exception stacks",
            "Throw inside a named function and look for that function in the JavaScript error stack.",
            "found",
            """function stackCheck(){throw new Error('sample')}
try{stackCheck()}catch(e){out(String(e.stack).indexOf('stackCheck')>=0?'found':'missing')}""",
        )
    if tool == "spidermonkey":
        yield C(
            "Execution realms",
            "Set a property in a new shell global and confirm it is absent from the original.",
            "42,undefined",
            "var g=newGlobal();g.indexProbe=42;out([g.indexProbe,typeof indexProbe].join(','));",
        )
        yield C(
            "Structured clone",
            "Serialize a nested object with the shell, mutate the original, then deserialize the copy.",
            "42",
            "var sample={ns:[42]};var stored=serialize(sample);sample.ns[0]=0;out(deserialize(stored).ns[0]);",
        )
    if tool == "jerryscript":
        yield C(
            "Execution realms",
            "Create two globals through the JerryScript CLI realm helper and check isolated variables.",
            "42,undefined",
            "var other=createRealm();other.indexValue=42;out([other.indexValue,typeof indexValue].join(','));",
        )
    if tool == "hermes":
        yield C(
            "Bytecode serialization",
            "Compile a program to Hermes bytecode and run the saved file without the source.",
            "42",
            "out([6,7].reduce(function(a,b){return a*b}));",
            mode="hbc",
        )
    if tool in {"opon", "quickjs", "quickjs-ng"}:
        yield C(
            "Memory reporting",
            "Run a script with -d and check the shell prints a memory report with numeric values.",
            "script and report",
            "out(6*7);",
            flags=("-d",),
            mode="stats",
        )
    if tool == "boa":
        yield C(
            "Syntax tree inspection",
            "Ask the Boa CLI to print a parsed JSON syntax tree and locate a call expression.",
            "call node",
            "console.log(6*7);",
            flags=("--dump-ast=json",),
            mode="ast",
        )
        yield C(
            "Bytecode tracing",
            "Enable Boa tracing and verify instruction output accompanies a computed result.",
            "instructions and result",
            "out(6*7);",
            flags=("--trace",),
            mode="trace",
        )
    if tool == "quickjs-ng":
        yield C(
            "Standalone binary",
            "Compile a local script into an executable and run it with the source removed.",
            "42",
            "out(21*2);",
            mode="standalone",
        )
    if tool in {"quickjs", "quickjs-ng"}:
        mod = "qjs:os" if tool == "quickjs-ng" else "os"
        yield C(
            "Worker threads",
            "Launch a worker file, double a value it receives and post the result to the parent.",
            "42",
            f"""import * as os from '{mod}';
const w=new os.Worker('./worker.mjs');w.onmessage=e=>{{out(e.data);w.onmessage=null;}};w.postMessage(21);""",
            "mjs",
            {
                "worker.mjs": f"""import * as os from '{mod}';const p=os.Worker.parent;
p.onmessage=e=>{{p.postMessage(e.data*2);p.onmessage=null;}};"""
            },
        )
    if tool == "opon":
        yield C(
            "TypeScript loading",
            "Strip an annotated parameter and return type while evaluating a local TypeScript file.",
            "42",
            "function twice(v:number):number{return v*2}out(twice(21));",
            "ts",
        )
        yield C(
            "Bytecode serialization",
            "Write Opon bytecode and execute the bytecode file after removing its input script.",
            "42",
            "out(6*7);",
            mode="opbc",
        )


def more_runtimes(tool):
    if tool == "opon":
        yield C(
            "Standard input",
            "Read a small program from standard input and print its computed result.",
            "42",
            "console.log(6*7);",
            mode="stdin_script",
        )
        yield C(
            "Standalone binary",
            "Build an Opon executable, remove the input script and run the executable.",
            "42",
            "out(6*7);",
            mode="standalone",
        )
        yield C(
            "Bytecode serialization",
            "Write a compiled program to an .opbc file and run its array reduction through the CLI.",
            "42",
            "out([20,22].reduce((a,b)=>a+b));",
            mode="opbc",
        )
        yield C(
            "Memory reporting",
            "Check the CLI emits memory statistics at exit after processing an array.",
            "script and report",
            "out(Array(42).fill(1).length);",
            flags=("-d",),
            mode="stats",
        )
        yield C(
            "Worker threads",
            "Open a worker module, send a number and receive a doubled result.",
            "42",
            """import * as os from 'qjs:os';
const w=new os.Worker('./worker.mjs');w.onmessage=e=>{out(e.data);w.onmessage=null};w.postMessage(21);""",
            "mjs",
            {
                "worker.mjs": """import * as os from 'qjs:os';const p=os.Worker.parent;
p.onmessage=e=>{p.postMessage(e.data*2);p.onmessage=null};"""
            },
        )
        return
    if tool in {"node-js", "deno"}:
        options = (
            ("--experimental-webstorage", "--localstorage-file=./store")
            if tool == "node-js"
            else ("--location=https://example.invalid/",)
        )
        yield C(
            "Web storage",
            "Enable web storage, write distinct localStorage and sessionStorage values, read both and remove them.",
            "oak,elm",
            """localStorage.setItem('test','oak');sessionStorage.setItem('test','elm');
out([localStorage.getItem('test'),sessionStorage.getItem('test')].join(','));
localStorage.removeItem('test');sessionStorage.removeItem('test');""",
            flags=options,
        )
    if tool == "node-js":
        yield C(
            "Permission model",
            "Start with --permission and try to read an unapproved file created for the test.",
            "ERR_ACCESS_DENIED",
            """import {readFileSync} from 'node:fs';
try{readFileSync('fixture.txt');out('read succeeded')}catch(e){out(e.code)}""",
            "mjs",
            {"fixture.txt": "test"},
            ("--permission",),
        )
    if tool == "deno":
        yield C(
            "Import maps",
            "Resolve a short import alias to a local ES module using a JSON import map.",
            "42",
            "import {add,n} from 'sample';add();out(n);",
            "mjs",
            {**DEPS, "map.json": '{"imports":{"sample":"./dep.mjs"}}'},
            ("--import-map=map.json",),
        )
        yield C(
            "Key-value storage",
            "Open a temporary Deno KV database, read a written value and confirm deletion.",
            "42,null",
            """const db=await Deno.openKv('./scratch.sqlite');await db.set(['k'],42);
const first=(await db.get(['k'])).value;await db.delete(['k']);const second=(await db.get(['k'])).value;
db.close();out(first+','+String(second));""",
            "mjs",
            flags=("--unstable-kv", "--allow-read=.", "--allow-write=."),
        )
    if tool == "bun":
        yield C(
            "Shell scripting",
            "Use the built-in shell to interpolate a value with spaces into an echo command.",
            "green oak",
            """import { $ } from 'bun';const label='green oak';out((await $`echo ${label}`.text()).trim());""",
            "mjs",
        )
        yield C(
            "SQL client",
            "Use the SQL client with an in-memory SQLite connection and a bound parameter.",
            "42",
            """import {SQL} from 'bun';const db=new SQL({adapter:'sqlite',filename:':memory:'});
const n=21;const rows=await db`SELECT ${n}*2 AS total`;out(rows[0].total);await db.close();""",
            "mjs",
        )
        yield C(
            "Bundling",
            "Bundle an ES module with a local dependency and run the output after deleting both inputs.",
            "42",
            "import {n,add} from './dep.mjs';add();out(n);",
            "mjs",
            DEPS,
            mode="bundle",
        )
        yield C(
            "Source maps",
            "Generate an external bundle map and check for original filenames and nonempty mappings.",
            "mapped source",
            "import {n} from './dep.mjs';out(n);",
            "mjs",
            DEPS,
            mode="sourcemap",
        )
    if tool in {"deno", "bun"}:
        yield C(
            "JSX execution",
            "Transform one JSX tag with a local factory and check the element name and numeric prop.",
            "leaf:42",
            "function make(name,props){return name+':'+props.n}out(<leaf n={6*7} />);",
            "jsx",
            {"deno.json": '{"compilerOptions":{"jsx":"react","jsxFactory":"make"}}'}
            if tool == "deno"
            else {"tsconfig.json": '{"compilerOptions":{"jsx":"react","jsxFactory":"make"}}'},
            mode="jsx",
        )
    commands = {
        "node-js": """import {execFileSync} from 'node:child_process';
out(execFileSync(process.execPath,['child.js'],{encoding:'utf8'}).trim());""",
        "bun": """const r=Bun.spawnSync([process.execPath,'run','--no-install','child.js']);
if(r.exitCode)throw new Error('child');out(r.stdout.toString().trim());""",
        "deno": """const r=await new Deno.Command(Deno.execPath(),{args:['run','--no-config','--cached-only','--no-npm','child.js']}).output();
if(!r.success)throw new Error('child');out(new TextDecoder().decode(r.stdout).trim());""",
    }
    yield C(
        "Subprocesses",
        "Use the runtime to launch a second local script and collect its standard output.",
        "42",
        commands[tool],
        "mjs",
        {"child.js": "console.log(6*7);"},
        ("--allow-read=EXE", "--allow-run=EXE") if tool == "deno" else (),
    )
    tcp = {
        "node-js": """import {createServer,connect} from 'node:net';
const server=createServer(conn=>conn.end('oak-42'));await new Promise(r=>server.listen(0,'127.0.0.1',r));
let msg='';for await(const buf of connect(server.address().port,'127.0.0.1'))msg+=buf;
server.close();out(msg);""",
        "bun": """const server=Bun.listen({hostname:'127.0.0.1',port:0,socket:{open(s){s.end('oak-42')},data(){}}});
let msg='';await Bun.connect({hostname:'127.0.0.1',port:server.port,socket:{
data(s,d){msg+=d.toString()},close(){out(msg);server.stop(true)}}});""",
        "deno": """const srv=Deno.listen({hostname:'127.0.0.1',port:0});
const [client,peer]=await Promise.all([Deno.connect({hostname:'127.0.0.1',port:srv.addr.port}),srv.accept()]);
await peer.write(new TextEncoder().encode('oak-42'));peer.close();srv.close();out(await new Response(client.readable).text());""",
    }
    yield C(
        "TCP sockets",
        "Transfer a text payload from a temporary TCP listener to a client on loopback.",
        "oak-42",
        tcp[tool],
        "mjs",
        flags=("--allow-net=127.0.0.1",) if tool == "deno" else (),
    )
    udp = {
        "node-js": """import {createSocket} from 'node:dgram';
const socket=createSocket('udp4');socket.once('message',buf=>{out(buf.toString());socket.close()});
socket.bind(0,'127.0.0.1',()=>socket.send('oak-42',socket.address().port,'127.0.0.1'));""",
        "bun": """const udp=await Bun.udpSocket({hostname:'127.0.0.1',port:0,socket:{data(s,d){out(d.toString());s.close()}}});
udp.send('oak-42',udp.port,'127.0.0.1');""",
        "deno": """const udp=Deno.listenDatagram({hostname:'127.0.0.1',port:0,transport:'udp'});
await udp.send(new TextEncoder().encode('oak-42'),udp.addr);const [data]=await udp.receive();udp.close();out(new TextDecoder().decode(data));""",
    }
    yield C(
        "UDP sockets",
        "Send a UDP datagram to the sending socket’s own loopback port and inspect the received payload.",
        "oak-42",
        udp[tool],
        "mjs",
        flags=("--unstable-net", "--allow-net=127.0.0.1") if tool == "deno" else (),
    )

    if tool in {"node-js", "bun"}:
        yield C(
            "HTTP/2",
            "Serve one unencrypted HTTP/2 request on loopback and echo its path.",
            "/oak",
            """import {createServer,connect} from 'node:http2';
const server=createServer();
server.on('stream',(stream,h)=>{stream.respond({':status':200});stream.end(h[':path'])});
await new Promise(r=>server.listen(0,'127.0.0.1',r));
const client=connect('http://127.0.0.1:'+server.address().port);
const req=client.request({':path':'/oak'});let msg='';
req.on('data',x=>msg+=x);req.on('end',()=>{out(msg);client.close();server.close()});req.end();""",
            "mjs",
        )
    if tool == "node-js":
        # A minimal local peer only for checking that the client reads one text frame.
        yield C(
            "WebSocket API",
            "Connect the built-in WebSocket client to a local peer and receive one text frame.",
            "oak",
            """import {createServer} from 'node:http';import {createHash} from 'node:crypto';
const server=createServer();let peer;
server.on('upgrade',(req,socket)=>{
 peer=socket;
 const key=createHash('sha1').update(req.headers['sec-websocket-key']+'258EAFA5-E914-47DA-95CA-C5AB0DC85B11').digest('base64');
 socket.write(['HTTP/1.1 101 Switching Protocols','Upgrade: websocket','Connection: Upgrade','Sec-WebSocket-Accept: '+key,'',''].join('\\r\\n'));
 socket.write(Buffer.from([129,3,111,97,107]));
});
await new Promise(r=>server.listen(0,'127.0.0.1',r));
const socket=new WebSocket('ws://127.0.0.1:'+server.address().port);
socket.onmessage=e=>{out(e.data);peer.destroy();server.close()};""",
            "mjs",
        )
        yield C(
            "Web workers",
            "Enable experimental browser-style workers and double a value in a local worker script. Requires Node 26.9 or later.",
            "42",
            """const w=new Worker(new URL('./worker.js',import.meta.url));
w.onmessage=e=>{out(e.data);w.terminate()};w.postMessage(21);""",
            "mjs",
            {"worker.js": "addEventListener('message',e=>postMessage(e.data*2));"},
            ("--experimental-web-worker",),
        )
    elif tool == "bun":
        yield C(
            "WebSocket API",
            "Upgrade a loopback connection, then echo an uppercased text message to the client.",
            "OAK",
            """const server=Bun.serve({hostname:'127.0.0.1',port:0,
fetch(req,srv){if(srv.upgrade(req))return;return new Response('expected upgrade',{status:400})},
websocket:{message(s,m){s.send(m.toUpperCase())}}});
const client=new WebSocket('ws://127.0.0.1:'+server.port);
client.onopen=()=>client.send('oak');
client.onmessage=e=>{out(e.data);client.close();server.stop(true)};""",
            "mjs",
        )
    else:
        yield C(
            "WebSocket API",
            "Use Deno.upgradeWebSocket on loopback and echo an uppercased text message.",
            "OAK",
            """const server=Deno.serve({hostname:'127.0.0.1',port:0,onListen(){}},r=>{
const {socket,response}=Deno.upgradeWebSocket(r);socket.onmessage=e=>socket.send(e.data.toUpperCase());return response;});
const c=new WebSocket('ws://127.0.0.1:'+server.addr.port);
c.onopen=()=>c.send('oak');c.onmessage=e=>{out(e.data);c.close()};c.onclose=()=>server.shutdown();""",
            "mjs",
            flags=("--allow-net=127.0.0.1",),
        )
    testapi = {
        "node-js": "import {test} from 'node:test';",
        "bun": "import {test} from 'bun:test';",
        "deno": "const test=Deno.test;",
    }[tool]
    testspec = (
        testapi
        + """
import {twice} from './math.mjs';
test('double a number',()=>{if(twice(21)!==42)throw new Error('incorrect');console.log('CASE_DONE')});"""
    )
    files = {"math.mjs": "export function twice(n){return 2*n;}\n"}
    yield C(
        "Test runner",
        "Run one local unit test and require its assertion and completion marker.",
        "test completed",
        testspec,
        "mjs",
        files,
        mode="test",
    )
    yield C(
        "Coverage reports",
        "Run an instrumented unit test and check the report includes the imported math module.",
        "math.mjs covered",
        testspec,
        "mjs",
        files,
        mode="coverage",
    )
    if tool in {"deno", "bun"}:
        yield C(
            "Type checking",
            "Check a typed assignment and verify the checker rejects the same code with a string in place of a number.",
            "accepted number, rejected string",
            "const value: number = 42;\n",
            "ts",
            {"tsconfig.json": '{"compilerOptions":{"types":[]},"files":["main.ts"]}'}
            if tool == "bun"
            else {},
            mode="check_types",
        )
        yield C(
            "Linting and formatting",
            "Format a local JavaScript file and lint the result. Require both commands to succeed and the text to change.",
            "formatted, lint passed",
            "export const n=6*7\n",
            "js",
            mode="format",
        )
    if tool == "deno":
        yield C(
            "TypeScript compilation",
            "Transpile a local TypeScript function and run the emitted JavaScript without the TypeScript source.",
            "42",
            "function double(n:number):number{return n*2};console.log(double(21));",
            "ts",
            mode="transpile",
        )
        yield C(
            "Bundling",
            "Bundle an ES module with a local dependency and run the output after deleting both inputs.",
            "42",
            "import {n,add} from './dep.mjs';add();out(n);",
            "mjs",
            DEPS,
            mode="bundle",
        )
        yield C(
            "Documentation generation",
            "Generate JSON documentation and locate the exported function in the output.",
            "documented function",
            "/** Double a number. */\nexport function double(n:number):number{return n*2}\n",
            "ts",
            mode="doc",
        )
    yield C(
        "Task runner",
        "Run the local project task called sample and verify its computed value.",
        "42",
        "console.log(6*7);",
        "js",
        mode="task",
    )


# Small C hosts exercise the published embedding APIs directly. Each driver only
# evaluates its own literals. A missing toolchain is reported as a test failure.
C_STD = r"""
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define CASE(k) (!strcmp(argv[1],k))
"""
C_JSC = (
    C_STD
    + r"""
#ifdef __APPLE__
#include <JavaScriptCore/JavaScriptCore.h>
#else
#include <JavaScriptCore/JavaScript.h>
#endif
static JSValueRef run(JSContextRef c, const char *text) {
    JSStringRef src=JSStringCreateWithUTF8CString(text);
    JSValueRef error=NULL, value=JSEvaluateScript(c,src,NULL,NULL,1,&error);
    JSStringRelease(src);
    if (error || !value) exit(3);
    return value;
}
static void expose(JSContextRef c,const char *name,JSValueRef value) {
    JSStringRef key=JSStringCreateWithUTF8CString(name);
    JSValueRef error=NULL;
    JSObjectSetProperty(c,JSContextGetGlobalObject(c),key,value,0,&error);
    JSStringRelease(key);
    if (error) exit(4);
}
static JSValueRef twice(JSContextRef c,JSObjectRef fn,JSObjectRef self,size_t count,
                        const JSValueRef args[],JSValueRef *error) {
    return JSValueMakeNumber(c, count ? 2*JSValueToNumber(c,args[0],error) : 0);
}
static void releaseBytes(void *bytes, void *unused) { free(bytes); }
int main(int argc,char **argv) {
    if (argc!=2) return 2;
    JSContextGroupRef group=JSContextGroupCreate();
    JSGlobalContextRef c=JSGlobalContextCreateInGroup(group,NULL);
    JSValueRef error=NULL;
    if (CASE("Embedding API")) {
        printf("%.0f\n",JSValueToNumber(c,run(c,"6*7"),NULL));
    } else if (CASE("Native extensions")) {
        expose(c,"twice",JSObjectMakeFunctionWithCallback(c,NULL,twice));
        printf("%.0f\n",JSValueToNumber(c,run(c,"twice(21)"),NULL));
    } else if (CASE("Execution realms")) {
        JSGlobalContextRef other=JSGlobalContextCreateInGroup(group,NULL);
        run(c,"var n=6;");
        int separate=JSValueToBoolean(other,run(other,"typeof n==='undefined'"));
        printf("%d,%.0f\n",separate,JSValueToNumber(c,run(c,"n*7"),NULL));
        JSGlobalContextRelease(other);
    } else if (CASE("Syntax checking")) {
        run(c,"var n=0");
        JSStringRef a=JSStringCreateWithUTF8CString("n=1");
        JSStringRef b=JSStringCreateWithUTF8CString("var = 1");
        int valid=JSCheckScriptSyntax(c,a,NULL,1,NULL);
        int invalid=JSCheckScriptSyntax(c,b,NULL,1,NULL);
        printf("%d,%d,%.0f\n",valid,invalid,JSValueToNumber(c,run(c,"n"),NULL));
        JSStringRelease(a);JSStringRelease(b);
    } else if (CASE("Typed array bridge")) {
        unsigned char *bytes=calloc(3,1);
        if (!bytes) return 4;
        JSObjectRef a=JSObjectMakeTypedArrayWithBytesNoCopy(c,kJSTypedArrayTypeUint8Array,
                         bytes,3,releaseBytes,NULL,&error);
        if (error || !a) return 5;
        expose(c,"buf",a);
        run(c,"buf[1]=42");
        printf("%u\n",(unsigned)bytes[1]);
    } else if (CASE("Value retention")) {
        JSValueRef item=run(c,"({value:21})");
        JSValueProtect(c,item);JSGarbageCollect(c);
        expose(c,"item",item);
        printf("%.0f\n",JSValueToNumber(c,run(c,"item.value*2"),NULL));
        JSValueUnprotect(c,item);
    } else if (CASE("Garbage collection")) {
        run(c,"var live=[40,2]; Array.from({length:100},(_,i)=>({n:i}));");
        JSGarbageCollect(c);
        printf("%.0f\n",JSValueToNumber(c,run(c,"live[0]+live[1]"),NULL));
    } else if (CASE("Promise bridge")) {
        JSObjectRef resolve=NULL,reject=NULL;
        JSObjectRef p=JSObjectMakeDeferredPromise(c,&resolve,&reject,&error);
        if (!p || !resolve || error) return 6;
        JSValueProtect(c,resolve);expose(c,"task",p);
        run(c,"var result=0; task.then(n=>result=n*2);");
        JSValueRef args[1]={JSValueMakeNumber(c,21)};
        JSObjectCallAsFunction(c,resolve,NULL,1,args,&error);
        JSValueUnprotect(c,resolve);
        if (error) return 7;
        printf("%.0f\n",JSValueToNumber(c,run(c,"result"),NULL));
    } else if (CASE("Promises and microtasks")) {
        run(c,"var values=[]; Promise.resolve(6).then(n=>{values.push(n);return n*7}).then(n=>values.push(n)); values.push(1);");
        printf("%s\n",JSValueToBoolean(c,run(c,"values.join(',')==='1,6,42'"))?"1,6,42":"other order");
    } else return 2;
    JSGlobalContextRelease(c);JSContextGroupRelease(group);
    return 0;
}
"""
)

C_JERRY = (
    C_STD
    + r"""
#include "jerryscript.h"
static jerry_value_t run(const char *s) {
    return jerry_eval((const jerry_char_t *)s,strlen(s),JERRY_PARSE_NO_OPTS);
}
static void output(jerry_value_t v) {
    if (!jerry_value_is_number(v)) exit(3);
    printf("%.0f\n",jerry_value_as_number(v));jerry_value_free(v);
}
static jerry_value_t twice(const jerry_call_info_t *call, const jerry_value_t args[], jerry_length_t argc) {
    return jerry_number(argc ? 2*jerry_value_as_number(args[0]) : 0);
}
static jerry_value_t module(jerry_value_t spec,jerry_value_t ref,void *unused) {
    const char *source="export default 40;";
    jerry_parse_options_t options={.options=JERRY_PARSE_MODULE};
    jerry_value_t mod=jerry_parse((const jerry_char_t *)source,strlen(source),&options);
    if (jerry_value_is_exception(mod)) return mod;
    jerry_value_t r=jerry_module_link(mod,NULL,NULL);
    if (jerry_value_is_exception(r)) { jerry_value_free(mod);return r; }
    jerry_value_free(r);
    r=jerry_module_evaluate(mod);
    if (jerry_value_is_exception(r)) { jerry_value_free(mod);return r; }
    jerry_value_free(r);
    return mod;
}
int main(int argc,char **argv) {
    if (argc!=2) return 2;
    jerry_init(JERRY_INIT_EMPTY);
    if (CASE("Embedding API")) {
        output(run("6*7"));
    } else if (CASE("Native extensions")) {
        jerry_value_t g=jerry_current_realm(),fn=jerry_function_external(twice);
        jerry_value_free(jerry_object_set_sz(g,"twice",fn));
        jerry_value_free(fn);jerry_value_free(g);
        output(run("twice(21)"));
    } else if (CASE("Host object bridge")) {
        static const jerry_object_native_info_t info={0};
        static int value=42;
        jerry_value_t a=jerry_object();
        jerry_object_set_native_ptr(a,&info,&value);
        int *stored=(int *)jerry_object_get_native_ptr(a,&info);
        if (!stored) return 3;
        printf("%d\n",*stored);jerry_value_free(a);
    } else if (CASE("Garbage collection")) {
        jerry_value_free(run("var live=[40,2];Array.from({length:100},function(_,n){return {n:n}})"));
        jerry_heap_gc(JERRY_GC_PRESSURE_HIGH);
        output(run("live[0]+live[1]"));
    } else if (CASE("Feature detection")) {
        printf("%d,%d\n",jerry_feature_enabled(JERRY_FEATURE_JSON),jerry_feature_enabled(JERRY_FEATURE_TYPEDARRAY));
    } else if (CASE("Dynamic imports")) {
        jerry_module_on_import(module,NULL);
        jerry_value_free(run("var n=0;import('./dep.mjs').then(function(m){n=m.default});"));
        jerry_value_free(jerry_run_jobs());
        output(run("n"));
    } else return 2;
    jerry_cleanup();
    return 0;
}
"""
)

C_QJS = (
    C_STD
    + r"""
#include "quickjs.h"
static JSValue evaluate(JSContext *c,const char *s,int flags) {
    return JS_Eval(c,s,strlen(s),"sample.js",flags);
}
static void output(JSContext *c,JSValue v) {
    int32_t n;
    if (JS_IsException(v) || JS_ToInt32(c,&n,v)) exit(3);
    printf("%d\n",n);JS_FreeValue(c,v);
}
static JSValue twice(JSContext *c,JSValueConst self,int argc,JSValueConst *args) {
    int32_t n;
    if (argc!=1 || JS_ToInt32(c,&n,args[0])) return JS_EXCEPTION;
    return JS_NewInt32(c,n*2);
}
static int stop(JSRuntime *rt,void *flag) { *(int *)flag=1;return 1; }
static void track(JSContext *c,JSValueConst promise,JSValueConst reason,JS_BOOL handled,void *data) {
    int *counts=data;
    ++counts[handled?1:0];
}
int main(int argc,char **argv) {
    if (argc!=2) return 2;
    JSRuntime *rt=JS_NewRuntime();
    if (!rt) return 4;
    JSContext *c=JS_NewContext(rt);
    if (!c) return 4;
    int counts[2]={0,0};
    if (CASE("Embedding API")) {
        output(c,evaluate(c,"6*7",0));
    } else if (CASE("Native extensions")) {
        JSValue g=JS_GetGlobalObject(c);
        JS_SetPropertyStr(c,g,"twice",JS_NewCFunction(c,twice,"twice",1));
        JS_FreeValue(c,g);output(c,evaluate(c,"twice(21)",0));
    } else if (CASE("Garbage collection")) {
        JSValue v=evaluate(c,"var live=[40,2]; (function(){let a={};a.a=a})();",0);
        JS_FreeValue(c,v);JS_RunGC(rt);output(c,evaluate(c,"live[0]+live[1]",0));
    } else if (CASE("Memory limits")) {
        JS_SetMemoryLimit(rt,4*1024*1024);
        JSValue v=evaluate(c,"new ArrayBuffer(8*1024*1024)",0);
        printf("%s,",JS_IsException(v)?"rejected":"allocated");
        if (JS_IsException(v)) JS_FreeValue(c,JS_GetException(c));
        JS_FreeValue(c,v);output(c,evaluate(c,"6*7",0));
    } else if (CASE("Execution interruption")) {
        int called=0;
        JS_SetInterruptHandler(rt,stop,&called);
        JSValue v=evaluate(c,"for(let n=0;n<500000;n++){}",0);
        printf("%d,%d,",called,JS_IsException(v));
        JS_SetInterruptHandler(rt,NULL,NULL);
        if (JS_IsException(v)) JS_FreeValue(c,JS_GetException(c));
        JS_FreeValue(c,v);output(c,evaluate(c,"21*2",0));
    } else if (CASE("Promise rejection tracking")) {
        JS_SetHostPromiseRejectionTracker(rt,track,counts);
        JSValue v=evaluate(c,"const p=Promise.reject(1);p.catch(()=>0);",0);
        JS_FreeValue(c,v);
        JSContext *pending=NULL;
        if (JS_ExecutePendingJob(rt,&pending)<0) return 5;
        printf("%d,%d\n",counts[0],counts[1]);
    } else if (CASE("Typed array bridge")) {
        JSValue v=evaluate(c,"new Uint8Array([6,7])",0);
        size_t off,len,size,total;
        JSValue b=JS_GetTypedArrayBuffer(c,v,&off,&len,&size);
        uint8_t *bytes=JS_GetArrayBuffer(c,&total,b);
        if (!bytes || off!=0 || len!=2 || size!=1 || total!=2) return 6;
        printf("%d\n",bytes[0]*bytes[1]);JS_FreeValue(c,b);JS_FreeValue(c,v);
    } else if (CASE("Bytecode serialization")) {
        JSValue v=evaluate(c,"6*7",JS_EVAL_FLAG_COMPILE_ONLY);
        size_t n;
        uint8_t *data=JS_WriteObject(c,&n,v,JS_WRITE_OBJ_BYTECODE);
        if (!data || !n) return 7;
        JS_FreeValue(c,v);
        JSValue loaded=JS_ReadObject(c,data,n,JS_READ_OBJ_BYTECODE);
        js_free(c,data);
        if (JS_IsException(loaded)) return 8;
        output(c,JS_EvalFunction(c,loaded));
    } else return 2;
    JS_FreeContext(c);JS_FreeRuntime(rt);
    return 0;
}
"""
)
NATIVE = {"quickjs": C_QJS, "jerryscript": C_JERRY, "javascriptcore": C_JSC}


def native_checks(tool):
    if tool not in NATIVE:
        return
    common = [
        (
            "Embedding API",
            "Create a C embedding, evaluate an arithmetic expression and read the numeric result in C.",
            "42",
        ),
        (
            "Native extensions",
            "Expose a native C callback to JavaScript and invoke it with 21 to obtain its double.",
            "42",
        ),
        (
            "Garbage collection",
            "Request collection manually and verify an array still referenced by the global object remains usable.",
            "42",
        ),
    ]
    specific = {
        "javascriptcore": [
            (
                "Execution realms",
                "Create two contexts in one group and verify a global set in the first is absent in the second.",
                "1,42",
            ),
            (
                "Syntax checking",
                "Check valid and invalid syntax separately, then confirm the valid assignment was never executed.",
                "1,0,0",
            ),
            (
                "Typed array bridge",
                "Expose native bytes without copying them and observe an indexed JavaScript write from C.",
                "42",
            ),
            (
                "Value retention",
                "Protect a value in the host, request collection and read it in a later script.",
                "42",
            ),
            (
                "Promise bridge",
                "Create a deferred promise in C and observe its JavaScript handler after resolving from C.",
                "42",
            ),
            (
                "Promises and microtasks",
                "Observe synchronous code followed by two promise callbacks before evaluating a second script.",
                "1,6,42",
            ),
        ],
        "jerryscript": [
            (
                "Host object bridge",
                "Attach an integer to a JavaScript object via a native pointer and retrieve it from C.",
                "42",
            ),
            (
                "Feature detection",
                "Query the C feature flags for JSON and typed arrays in this build.",
                "1,1",
            ),
        ],
        "quickjs": [
            (
                "Memory limits",
                "Set a 4 MiB allocation ceiling and request an 8 MiB buffer. After the rejection, evaluate arithmetic.",
                "rejected,42",
            ),
            (
                "Execution interruption",
                "Interrupt a bounded loop, check for an exception and verify the context can run another script.",
                "1,1,42",
            ),
            (
                "Promise rejection tracking",
                "Count the host notifications when a rejected promise first lacks a handler and then gains one.",
                "1,1",
            ),
            (
                "Typed array bridge",
                "Read the exact byte range for a typed array created by JavaScript and multiply its elements in C.",
                "42",
            ),
            (
                "Bytecode serialization",
                "Compile an expression in memory, serialize it, then reload and run the same trusted bytecode.",
                "42",
            ),
        ],
    }
    for name, description, expected in common + specific[tool]:
        yield C(name, description, expected, "", mode="native")


def build_host(tool, exe, work):
    """Use the same build objects as the tested shell. All outputs go in work."""
    if tool not in NATIVE:
        return None
    cc = shutil.which("cc")
    if not cc:
        return "compiler unavailable"
    flags = []
    home = Path(exe).parent
    if tool == "quickjs":
        objects = ["quickjs", "dtoa", "libregexp", "libunicode", "cutils"]
        flags = [
            "-I",
            str(home),
            *[str(home / ".obj" / (n + ".o")) for n in objects],
            "-lm",
            "-lpthread",
            "-ldl",
        ]
    elif tool == "jerryscript":
        build = home.parent
        flags = [
            "-I",
            str(build.parent / "jerry-core/include"),
            "-I",
            str(build / "jerry-core"),
            str(build / "lib/libjerry-core.a"),
            str(build / "lib/libjerry-port.a"),
            "-lm",
        ]
    elif sys.platform == "darwin":
        flags = ["-framework", "JavaScriptCore"]
    else:
        import shlex

        info = subprocess.run(
            ["pkg-config", "--cflags", "--libs", "javascriptcoregtk-4.1"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        if info.returncode:
            return "JavaScriptCore headers unavailable"
        flags = shlex.split(info.stdout)
    source = work / "driver.c"
    source.write_text(NATIVE[tool], encoding="utf-8")
    host = work / "driver"
    r = subprocess.run(
        [cc, str(source), "-o", str(host), *flags],
        capture_output=True,
        cwd=work,
        timeout=60,
        env={
            "PATH": os.defpath,
            "HOME": str(work),
            "TMPDIR": str(work),
            "CLANG_MODULE_CACHE_PATH": str(work / "module-cache"),
        },
    )
    if r.returncode:
        print("Compilation failed", tool, r.stderr.decode("utf-8", "replace")[:550], flush=True)
        return "compile exit " + str(r.returncode)
    return host


def checks(tool):
    if tool in ENGINES:
        for case in [*engines(tool), *more_engines(tool), *native_checks(tool)]:
            yield "engine", case
    if tool in RUNTIMES:
        for case in [*runtimes(tool), *more_runtimes(tool)]:
            yield "runtime", case


def emit_script(tool, case):
    # The JavaScriptCore wrapper reads the last expression. Boa prints the
    # completion value, so other hosts end with a void expression.
    if tool == "javascriptcore":
        return (
            "var recorded;function out(x){recorded=String(x)}\ntry{\n"
            + case.source
            + "\n}catch(e){out(e.name)}\nrecorded;\n"
        )
    if case.mode in {"ast", "doc", "format", "check_types", "task", "transpile", "test", "coverage"}:
        return case.source
    pre = "/** @jsx make */\n" if case.mode == "jsx" else ""
    return (
        pre
        + 'function out(x){if(typeof print==="function")print(String(x));else console.log(String(x))}\n'
        + case.source
        + "\nvoid 0;\n"
    )


def commands(tool, exe, case, work, name, env):
    """Observe command-specific output without exposing temporary paths or compiler logs."""

    def run(argv):
        return subprocess.run(
            [exe, *argv], cwd=work, env=env, capture_output=True, input=b"", timeout=20
        )

    def text(proc):
        return (proc.stdout + b"\n" + proc.stderr).decode("utf-8", "replace")

    def error(stage, proc):
        return stage + " exit " + str(proc.returncode)

    offline = ["--no-config", "--no-remote", "--no-npm", "--cached-only"]
    if case.mode in {"test", "coverage"}:
        coverage = case.mode == "coverage"
        target = "sample.test.mjs"
        (work / name).rename(work / target)
        argv = {
            "node-js": ["--test", *(["--experimental-test-coverage"] if coverage else []), target],
            "bun": ["test", *(["--coverage"] if coverage else []), target],
            "deno": ["test", *offline, *(["--coverage=coverage"] if coverage else []), target],
        }[tool]
        r = run(argv)
        if r.returncode:
            return error("test", r)
        if "CASE_DONE" not in text(r):
            return "missing completion marker"
        if not coverage:
            return "test completed"
        if tool == "deno":
            r = run(["coverage", "coverage"])
            if r.returncode:
                return error("report", r)
        return (
            "math.mjs covered"
            if re.search(r"math\.mjs[^\n]*[1-9]", text(r))
            else "missing module coverage"
        )
    if case.mode == "check_types":
        args = ["check", *(offline if tool == "deno" else []), name]
        good = run(args)
        (work / name).write_text('const value: number = "wrong";\n', encoding="utf-8")
        bad = run(args)
        if good.returncode:
            return error("valid assignment", good)
        if bad.returncode and "2322" in text(bad):
            return "accepted number, rejected string"
        return "wrong diagnostic" if bad.returncode else "both accepted"
    if case.mode == "format":
        for sub in ["fmt", "lint"]:
            r = run([sub, *(["--no-config"] if tool == "deno" else []), name])
            if r.returncode:
                return error(sub, r)
        return "formatted, lint passed" if (work / name).read_text() != case.source else "unchanged"
    if case.mode == "doc":
        r = run(["doc", "--json", "--no-config", "--no-remote", name])
        if r.returncode:
            return error("doc", r)
        try:
            data = json.loads(r.stdout)
        except ValueError:
            return "invalid documentation"
        return (
            "documented function"
            if '"double"' in json.dumps(data) and '"function"' in json.dumps(data)
            else "missing function"
        )
    if case.mode == "task":
        manifest = "deno.json" if tool == "deno" else "package.json"
        key = "tasks" if tool == "deno" else "scripts"
        # Runtime is a fixed executable basename resolved on a restricted subprocess PATH.
        command = {
            "deno": "deno run --cached-only --no-npm --no-remote main.js",
            "node-js": "node main.js",
            "bun": "bun run --no-install main.js",
        }[tool]
        (work / manifest).write_text(json.dumps({key: {"sample": command}}))
        env["PATH"] = str(Path(exe).parent) + os.pathsep + os.defpath
        argv = {"deno": ["task", "sample"], "node-js": ["--run", "sample"], "bun": ["run", "sample"]}[
            tool
        ]
        r = run(argv)
        if r.returncode:
            return error("task", r)
        return r.stdout.decode("utf-8", "replace").strip()[:120] or "no output"
    raise ValueError(case.mode)


def trial(tool, exe, case, driver):
    with tempfile.TemporaryDirectory(prefix="engine-check-") as d:
        work = Path(d)
        env = dict(
            PATH=os.defpath,
            HOME=d,
            TMPDIR=d,
            LANG="C",
            TZ="UTC",
            INDEX_SAMPLE="green-42",
            DENO_DIR=str(work / "deno"),
            DENO_NO_UPDATE_CHECK="1",
            BUN_INSTALL_CACHE_DIR=str(work / "bun"),
            BUN_DISABLE_TELEMETRY="1",
            NO_COLOR="1",
        )
        combined = tool == "jerryscript" and case.name == "Dynamic imports"
        if case.mode == "native" or combined:
            native_result = driver
            if isinstance(driver, Path):
                try:
                    r = subprocess.run(
                        [driver, case.name],
                        cwd=work,
                        env=env,
                        capture_output=True,
                        input=b"",
                        timeout=10,
                    )
                    native_result = (
                        "native exit " + str(r.returncode)
                        if r.returncode
                        else r.stdout.decode("utf-8", "replace").strip()[:100] or "no native output"
                    )
                except subprocess.TimeoutExpired:
                    native_result = "native timeout"
            if not combined:
                return native_result
        name = "main." + case.ext
        for rel, text in {name: emit_script(tool, case), **case.files}.items():
            (work / rel).write_text(text, encoding="utf-8")
        args = {
            "deno": ["run", "--no-config", "--no-prompt", "--cached-only", "--no-npm"],
            "bun": ["run", "--no-install"],
        }.get(tool, [])
        if tool == "deno":
            args.append("--no-remote")
            if case.mode == "jsx":
                args[1] = "--config=deno.json"
        flags = [v.replace("=EXE", "=" + exe) for v in case.flags]
        command = [exe, *args, *flags, name]
        stdin = case.stdin.encode()
        if case.mode == "stdin_script":
            command = [exe, "-"]
            stdin = case.source.encode()
        try:
            if case.mode in {"doc", "format", "check_types", "task", "test", "coverage"}:
                return commands(tool, exe, case, work, name, env)
            if case.mode in {"transpile", "standalone", "hbc", "opbc", "bundle", "sourcemap"}:
                compile_cmd = {
                    "standalone": [exe, "-c", name, "-o", "saved"],
                    "hbc": [exe, "-emit-binary", "-out", "saved.hbc", name],
                    "opbc": [exe, "-b", "-c", name, "-o", "saved.opbc"],
                    "bundle": (
                        [exe, "build", name, "--outfile=saved.mjs", "--target=bun"]
                        if tool == "bun"
                        else [
                            exe,
                            "bundle",
                            "--no-remote",
                            "--no-config",
                            "--no-npm",
                            name,
                            "--output=saved.mjs",
                        ]
                    ),
                    "transpile": [
                        exe,
                        "transpile",
                        "--no-remote",
                        "--no-config",
                        name,
                        "-o",
                        "saved.mjs",
                    ],
                    "sourcemap": [exe, "build", name, "--outfile=saved.mjs", "--sourcemap=external"],
                }[case.mode]
                r = subprocess.run(
                    compile_cmd, cwd=work, env=env, capture_output=True, input=b"", timeout=15
                )
                if r.returncode:
                    return "compile exit " + str(r.returncode)
                if case.mode == "sourcemap":
                    try:
                        data = json.loads((work / "saved.mjs.map").read_text())
                    except (OSError, ValueError):
                        return "missing or invalid map"
                    if any(s.endswith("main.mjs") for s in data["sources"]) and data.get("mappings"):
                        return "mapped source"
                    return "incomplete map"
                for f in [name, *case.files]:
                    (work / f).unlink()
                command = {
                    "standalone": [str(work / "saved")],
                    "hbc": [exe, "saved.hbc"],
                    "opbc": [exe, "saved.opbc"],
                    "bundle": [exe, *args, "saved.mjs"],
                    "transpile": [exe, *args, "saved.mjs"],
                }[case.mode]
            r = subprocess.run(
                command, cwd=work, env=env, capture_output=True, input=stdin, timeout=10
            )
        except subprocess.TimeoutExpired:
            return "timeout"
        except OSError as exc:
            return "process error " + str(exc.errno)
        if r.returncode:
            if b"bad option: --experimental-web-worker" in r.stderr:
                return "worker flag unavailable"
            kind = re.search(rb"\b[A-Za-z]+(?:Error|Exception)\b", r.stderr)
            return "exit " + str(r.returncode) + (" (" + kind[0].decode() + ")" if kind else "")
        text = r.stdout.decode("utf-8", "replace").strip()
        if case.mode == "stats":
            report = text + "\n" + r.stderr.decode("utf-8", "replace")
            printed = re.search(r"(?m)^42$", text)
            numbers = re.search(r"(memory used|heap in use)\s+[1-9]\d+", report)
            return "script and report" if printed and numbers else "incomplete report"
        if case.mode == "ast":
            try:
                ast = json.loads(text)
            except ValueError:
                return "invalid syntax tree"
            return "call node" if '"Call":' in json.dumps(ast) else "missing call"
        if case.mode == "trace":
            trace = text + "\n" + r.stderr.decode("utf-8", "replace")
            if "Opcode" in trace and "Call" in trace and re.search(r"(?m)^42$", trace):
                return "instructions and result"
            return "incomplete trace"
        if combined:
            return "CLI " + (text[:40] or "no output") + ", host " + native_result
        return text[:120] or "no output"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--tool", nargs=3, action="append", required=True, metavar=("ID", "PATH", "VERSION")
    )
    args = parser.parse_args()
    output = Path(os.environ["CHECKS_OUT"])
    output.parent.mkdir(parents=True, exist_ok=True)
    results = []
    ids = set()
    for tool, binary, version in args.tool:
        if tool in ids or tool not in ENGINES | RUNTIMES or not version.strip():
            parser.error("invalid or duplicate host " + tool)
        ids.add(tool)
        exe = shutil.which(binary)
        if not exe:
            parser.error("missing host " + tool)
        exe = str(Path(exe).resolve())
        before = len(results)
        with tempfile.TemporaryDirectory(prefix="host-build-") as tmp:
            driver = build_host(tool, exe, Path(tmp).resolve())
            for track, case in checks(tool):
                actual = [trial(tool, exe, case, driver) for _ in range(2)]
                result = dict(
                    id=tool,
                    track=track,
                    name=case.name,
                    version=version,
                    scenario=case.scenario,
                    expected=case.expected,
                    actual=actual,
                )
                results.append(result)
                if actual != [case.expected] * 2:
                    print(
                        "Observed",
                        tool,
                        track,
                        case.name,
                        actual,
                        "expected",
                        case.expected,
                        flush=True,
                    )
        print(tool, len(results) - before, "checks", flush=True)
        output.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if len(results) != len({(i["id"], i["track"], i["name"]) for i in results}):
        raise RuntimeError("duplicate results")
    print(
        len(results),
        "checks,",
        sum(r["actual"] == [r["expected"]] * 2 for r in results),
        "matched twice",
    )


if __name__ == "__main__":
    main()
