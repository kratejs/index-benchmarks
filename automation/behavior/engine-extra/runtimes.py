"""Offline runtime checks. Only synthetic data, loopback listeners and private trial folders."""

import base64
import json
import re
import shutil
import subprocess
import sys
import tarfile
import time
from pathlib import Path

import local_services as local
from checks import HERE, batch, finish, one, pairs, repl, until, yes
from checks import TOOLS as T

N = Path(shutil.which("node")).resolve()
B = T / "bun-cli"
D = T / "deno-cli"
NVER = subprocess.check_output([N, "-v"], text=True).strip()
V8 = (
    subprocess.check_output([N, "-p", "process.versions.v8"], text=True).strip()
    + " via Node "
    + NVER
)
ADD = T / ("add.dylib" if sys.platform == "darwin" else "add.so")
VERS = {N: NVER, B: "1.5.0", D: "2.9.10"}
IDS = {N: "node-js", B: "bun", D: "deno"}


def cli(c, *args):
    if c == D:
        return [
            c,
            "run",
            "--no-config",
            "--cached-only",
            "--no-remote",
            "--no-prompt",
            *args,
        ]
    return [c, *args]


def runtime(c, name, scenario, expected, observe, version=None):
    one(IDS[c], version or VERS[c], name, scenario, expected, observe, "runtime")


def script(t, c, code, *flags):
    t.file("main.mjs", code)
    return t.run(*cli(c, *flags, "main.mjs"))


def packages(t, c):
    t.file(
        "package.json",
        {
            "private": True,
            "type": "module",
            "workspaces": ["packages/*"],
            "dependencies": {
                "local-lib": "file:./lib",
                "local-shared": "1.0.0" if c == N else "workspace:*",
            },
        },
    )
    for sub, name, num in [
        ("lib", "local-lib", 6),
        ("packages/shared", "local-shared", 7),
    ]:
        t.file(
            sub + "/package.json",
            {"type": "module", "name": name, "version": "1.0.0", "main": "index.js"},
        )
        t.file(sub + "/index.js", f"export default {num}")
    if c == N:
        t.run(
            N,
            N.parent.parent / "lib/node_modules/npm/bin/npm-cli.js",
            "install",
            "--offline",
            "--ignore-scripts",
        )
    elif c == D:
        t.run(D, "install", "--cached-only", "--no-remote")
    else:
        t.run(c, "install", "--ignore-scripts", "--no-progress")
    t.file(
        "main.mjs",
        'import x from "local-lib";import y from "local-shared";console.log("lib="+x+"\\nshared="+y)',
    )
    text = (
        t.run(c, "run", "--no-remote", "--cached-only", "main.mjs")
        if c == D
        else t.run(c, "main.mjs")
    )
    p = pairs(text)
    for item, key in [("local-lib", "lib"), ("local-shared", "shared")]:
        folder = t.path / "node_modules" / item
        p[key] = (
            yes(
                folder.is_dir()
                and (key == "lib" or folder.resolve() == t.path / "packages/shared")
            )
            + ":"
            + str(p.get(key))
        )
    return p


def inspect(t, c):
    t.file("server.js", "setTimeout(()=>{},12000)")
    with t.process(*cli(c, "--inspect=127.0.0.1:0", "server.js")) as proc:
        pattern = r"ws://127\.0\.0\.1:\d+/[0-9a-zA-Z-]+"
        found = re.search(pattern, until(proc, pattern))
        if not found:
            return "no endpoint"
        return t.run(N, HERE / "inspect.mjs", found[0])


def watch(t, c):
    p = t.file("app.js", 'console.log("first");setInterval(()=>{},1000)')
    with t.process(*cli(c, "--watch", "app.js")) as proc:
        a = until(proc, "first")
        if "first" not in a:
            return "no initial output"
        time.sleep(0.35)
        p.write_text('console.log("second");setInterval(()=>{},1000)')
        b = until(proc, "second")
        return "first:second" if "second" in b else "first only"


def fswatch(t, c):
    t.file("input.txt", "one")
    if c == D:
        return script(
            t,
            c,
            """
 const watcher=Deno.watchFs('input.txt');
 setTimeout(()=>Deno.writeTextFileSync('input.txt','two'),100);
 for await(const e of watcher)if(e.paths.some(p=>p.endsWith('/input.txt'))){console.log(Deno.readTextFileSync('input.txt'));break}
 """,
            "--allow-read=.",
            "--allow-write=.",
        )
    return script(
        t,
        c,
        """
 import fs from 'node:fs';
 const watcher=fs.watch('input.txt',()=>{watcher.close();console.log(fs.readFileSync('input.txt','utf8'))});
 setTimeout(()=>fs.writeFileSync('input.txt','two'),100);
 """,
    )


def addon(t, c):
    t.file("node_modules/local-addon/answer.node", (T / "answer.node").read_bytes())
    t.file(
        "node_modules/local-addon/package.json",
        {"main": "answer.node", "version": "1.0.0", "name": "local-addon"},
    )
    return script(
        t,
        c,
        "import {createRequire} from 'node:module';console.log(createRequire(import.meta.url)('local-addon').answer)",
        *(["--allow-ffi=./node_modules", "--allow-read=."] if c == D else []),
    )


def standalone(t, c, aot=False):
    t.file("main.js", "console.log(6*7)")
    if c == N:
        t.file(
            "sea.json",
            {"main": "main.js", "output": "app", "disableExperimentalSEAWarning": True},
        )
        t.run(T / "node26", "--build-sea", "sea.json")
        if sys.platform == "darwin":
            t.run("/usr/bin/codesign", "--sign", "-", "--force", "app")
    elif c == D:
        t.run(
            D,
            "compile",
            "--no-config",
            "--no-remote",
            "--cached-only",
            "--output",
            "app",
            "main.js",
            env={"DENORT_BIN": str(T / "denort")},
        )
    else:
        t.run(
            B,
            *(["compile"] if aot else ["build", "--compile"]),
            "main.js",
            "--outfile",
            "app",
        )
    (t.path / "main.js").unlink()
    return t.run(t.path / "app")


def common(c):
    cmd = {B: [B, "repl"], D: [D, "repl", "--quiet", "--no-config"], N: [N, "-i"]}[c]
    runtime(
        c,
        "REPL",
        "Send 6 × 7 to the interactive prompt and read the computed value.",
        "42",
        lambda t: repl(t, cmd),
    )
    runtime(
        c,
        "File watching",
        "Observe a change to one private text file and read its updated contents in the file event handler.",
        "two",
        lambda t: fswatch(t, c),
    )
    runtime(
        c,
        "Watch mode",
        "Start a local app under --watch, edit its source once and observe both generations print their distinct markers.",
        "first:second",
        lambda t: watch(t, c),
    )
    runtime(
        c,
        "Debugger interface",
        "Open the inspector on an ephemeral loopback port. Connect locally over WebSocket and use Runtime.evaluate to compute 6 × 7.",
        "42",
        lambda t: inspect(t, c),
    )
    runtime(
        c,
        "Native extensions",
        "Load a tiny C addon from the local node_modules using Node-API and read a numeric export.",
        "42",
        lambda t: addon(t, c),
    )
    package_version = VERS[c]
    if c == N:
        package_version += (
            " with npm "
            + subprocess.check_output(
                [
                    N,
                    N.parent.parent / "lib/node_modules/npm/bin/npm-cli.js",
                    "--version",
                ],
                text=True,
            ).strip()
        )
    batch(
        IDS[c],
        package_version,
        {
            "lib": (
                "Package installation",
                "Install a local file dependency into an empty project with lifecycle scripts disabled. Confirm the directory exists and import its exported value.",
                "yes:6",
            ),
            "shared": (
                "Package workspaces",
                "Install a package.json workspace and verify the linked package resolves to its source folder and exports the expected number.",
                "yes:7",
            ),
        },
        lambda t: packages(t, c),
        "runtime",
    )
    name = {
        N: "node --build-sea",
        B: "bun build --compile",
        D: "deno compile with a matching local denort",
    }[c]
    runtime(
        c,
        "Standalone binary",
        f"Build a local application with {name}, delete its script and run the executable on the build host.",
        "42",
        lambda t: standalone(t, c),
        "v26.15.1" if c == N else None,
    )
    if c != N:
        code = (
            """import {dlopen} from 'bun:ffi';const lib=dlopen('./LIB',{add:{args:['i32','i32'],returns:'i32'}});"""
            if c == B
            else """const lib=Deno.dlopen('./LIB',{add:{parameters:['i32','i32'],result:'i32'}});"""
        )

        def ffi(t):
            t.file(ADD.name, ADD.read_bytes())
            return script(
                t,
                c,
                code.replace("LIB", ADD.name)
                + "console.log(lib.symbols.add(19,23));lib.close()",
                *(["--allow-ffi=."] if c == D else []),
            )

        runtime(
            c,
            "Foreign function interface",
            "Load a local C library, call its signed integer addition function and close the library.",
            "42",
            ffi,
        )


def node():
    def cpu(t):
        script(
            t, N, "console.log(6*7)", "--cpu-prof", "--cpu-prof-name=local.cpuprofile"
        )
        data = json.loads((t.path / "local.cpuprofile").read_text())
        return yes(
            len(data.get("nodes", [])) > 0 and data["endTime"] >= data["startTime"]
        )

    runtime(
        N,
        "CPU profiler",
        "Run a tiny program with --cpu-prof and verify the generated profile contains call nodes and ordered timestamps.",
        "yes",
        cpu,
    )

    def report(t):
        script(t, N, "process.report.writeReport('report.json')")
        d = json.loads((t.path / "report.json").read_text())
        return yes(
            d.get("header", {}).get("nodejsVersion") == NVER
            and d.get("javascriptStack")
            and d.get("nativeStack")
        )

    runtime(
        N,
        "Diagnostic reports",
        "Write a diagnostic report from an isolated process and check the runtime version and both stack sections. Discard the file.",
        "yes",
        report,
    )

    def heap(t):
        script(
            t,
            N,
            "process.kill(process.pid,'SIGUSR2'); setTimeout(()=>{},400)",
            "--heapsnapshot-signal=SIGUSR2",
        )
        files = list(t.path.glob("*.heapsnapshot"))
        if len(files) != 1:
            return "no snapshot"
        d = json.loads(files[0].read_text())
        return yes(d["snapshot"]["node_count"] > 0 and d["nodes"] and d["edges"])

    runtime(
        N,
        "Heap snapshots",
        "Have the example process request a heap snapshot from itself with the configured signal. Check for graph nodes and edges, then discard the snapshot.",
        "yes",
        heap,
    )

    def sourcemap(t):
        encoded = base64.b64encode(
            json.dumps(
                {
                    "version": 3,
                    "sources": ["source.ts"],
                    "names": [],
                    "mappings": "AAAA",
                }
            ).encode()
        ).decode()
        return script(
            t,
            N,
            'console.log(new Error().stack.includes("source.ts:1:"))\n//# sourceMappingURL=data:application/json;base64,'
            + encoded,
            "--enable-source-maps",
        )

    runtime(
        N,
        "Source maps",
        "Supply an inline source map, construct an Error without throwing it and look for the original TypeScript location in its stack.",
        "true",
        sourcemap,
    )
    runtime(
        N,
        "DNS resolution",
        "Use dns.lookup for the local host entry and confirm it resolves to an IPv4 or IPv6 loopback address.",
        "true",
        lambda t: script(
            t,
            N,
            "import {lookup} from 'node:dns/promises';const {address}=await lookup('localhost');console.log(address==='::1'||address==='127.0.0.1')",
        ),
    )


def bun():
    runtime(
        B,
        "Object storage",
        "Use Bun.S3Client to write and read a local text object through a loopback S3-compatible PUT/GET fixture with disposable example credentials.",
        "yes:hello",
        lambda t: local.object_store(t, B),
    )
    runtime(
        B,
        "Redis client",
        "Send SET and GET through Bun.RedisClient to a minimal loopback Redis protocol fixture. Confirm the stored bytes and returned text.",
        "yes:answer",
        lambda t: local.redis(t, B),
    )
    runtime(
        B,
        "Ahead-of-time compilation",
        "Compile a local script with bun compile, remove its source and run the experimental AOT executable on the same host.",
        "42",
        lambda t: standalone(t, B, True),
    )
    runtime(
        B,
        "Scheduled tasks",
        "Parse a daily UTC schedule after a fixed timestamp. Register a callback and stop the job before its first tick.",
        "2024-01-02T00:00:00.000Z",
        lambda t: script(
            t,
            B,
            "const date=Bun.cron.parse('0 0 * * *',new Date('2024-01-01T01:00:00Z'));const job=Bun.cron('0 0 1 1 *',()=>{});job.stop();console.log(date.toISOString())",
        ),
    )
    runtime(
        B,
        "DNS resolution",
        "Resolve localhost through Bun.dns.lookup and check the returned list for a loopback address.",
        "true",
        lambda t: script(
            t,
            B,
            "const r=await Bun.dns.lookup('localhost');console.log(r.some(x=>['::1','127.0.0.1'].includes(x.address)))",
        ),
    )


def deno():
    runtime(
        D,
        "Language server",
        "Initialize a local deno lsp subprocess over stdio and check that it advertises hover, completion and definition providers.",
        "true",
        lambda t: t.run(N, HERE / "lsp.mjs", D, timeout=10),
    )
    runtime(
        D,
        "DNS resolution",
        "Resolve an A record using a temporary UDP nameserver on loopback. Verify both the address and receipt of the local question.",
        "192.0.2.42:yes",
        lambda t: local.resolve(t, D),
    )
    runtime(
        D,
        "Dependency auditing",
        "Install a fixture from a loopback registry. Verify deno audit sends the package name and version and parses a local empty advisory response. No live feeds are used.",
        "yes:yes",
        lambda t: local.audit(t, D),
    )

    def package(t, pack):
        t.file(
            "deno.json",
            {
                "name": "@local/tiny",
                "version": "1.0.0",
                "license": "MIT",
                "exports": "./mod.ts",
            },
        )
        t.file("mod.ts", "export const four: number = 4")
        env = {"JSR_BIN_PATH": str(T / "jsr"), "JSR_URL": "http://127.0.0.1:1/"}
        if pack:
            t.run(D, "pack", "--allow-dirty", "--output", "packed.tgz", env=env)
            with tarfile.open(t.path / "packed.tgz") as archive:
                members = set(archive.getnames())
                return yes(
                    {"package/package.json", "package/mod.js", "package/_dist/mod.d.ts"}
                    <= members
                )
        data = t.run(D, "publish", "--allow-dirty", "--dry-run", env=env)
        return yes(
            "Simulating publish of @local/tiny@1.0.0" in data
            and "mod.ts" in data
            and "Dry run complete" in data
        )

    runtime(
        D,
        "Package archives",
        "Use deno pack with the pinned JSR CLI and inspect the local tarball for an npm manifest, JavaScript and declarations.",
        "yes",
        lambda t: package(t, True),
        "2.9.10 with JSR CLI 0.16.1",
    )
    runtime(
        D,
        "Package publishing",
        "Run deno publish --dry-run on a local package. Confirm the simulated name, version and file list without uploading anything.",
        "yes",
        lambda t: package(t, False),
        "2.9.10 with JSR CLI 0.16.1",
    )
    runtime(
        D,
        "Scheduled tasks",
        "Register an annual callback with --unstable-cron and abort via its signal. Confirm the schedule promise settles before any tick.",
        "closed",
        lambda t: script(
            t,
            D,
            "const c=new AbortController();const p=Deno.cron('sample','0 0 1 1 *',{signal:c.signal},()=>{});c.abort();await p;console.log('closed')",
            "--unstable-cron",
        ),
    )

    def bench(t):
        t.file(
            "sample_bench.js",
            'Deno.bench({name:"arithmetic",n:1,warmup:1,fn(){return 6*7}})',
        )
        data = json.loads(
            t.run(
                D,
                "bench",
                "--no-config",
                "--no-check",
                "--no-remote",
                "--cached-only",
                "--json",
                "sample_bench.js",
            )
        )
        item = data["benches"][0]
        return yes(
            item["name"] == "arithmetic"
            and len(item["results"]) > 0
            and "ok" in item["results"][0]
        )

    runtime(
        D,
        "Benchmark runner",
        "Register a single arithmetic example with Deno.bench and verify the JSON runner result by name and completion status. No timing is retained.",
        "yes",
        bench,
    )


def v8():
    batch(
        "v8",
        V8,
        {
            "context": (
                "Embedding API",
                "Use a C++ addon to allocate a separate V8 isolate on the Node platform and evaluate 6 × 7 in a fresh context.",
                "1:42",
            ),
            "object": (
                "Host object bridge",
                "Bind a C++ tripling function through ObjectTemplate and FunctionTemplate and call it on a JavaScript object.",
                "42",
            ),
            "memory": (
                "Memory limits",
                "Configure 8 MiB initial and 128 MiB maximum heap targets before isolate initialization. Check the reported heap limit is in the 64–160 MiB range.",
                "1",
            ),
            "stack": (
                "Stack limit",
                "Set a 512 KiB native stack boundary below the host call frame. Run a six-step recursive sum in that separate isolate.",
                "21",
            ),
            "cpu": (
                "CPU profiler",
                "Start a CpuProfiler session, call a native function and stop profiling. Verify a profile root exists and the function computed 42.",
                "1:42",
            ),
            "profiler": (
                "Heap profiling",
                "Get the newly initialized isolate’s heap profiler from C++ and verify the interface is available.",
                "1",
            ),
            "snapshot": (
                "Heap snapshots",
                "Call TakeHeapSnapshot on the small isolate. Confirm a root and graph nodes exist, then delete the snapshot in memory.",
                "1:1",
            ),
            "gc": (
                "GC instrumentation",
                "Register a GC prologue callback and check that the collection during snapshot capture invokes it.",
                "1",
            ),
        },
        lambda t: pairs(
            t.run(N, "-e", f"require({json.dumps(str(T / 'example.node'))})")
        ),
    )

    def snapshot(t):
        t.file(
            "build.cjs",
            'globalThis.demo=42;require("node:v8").startupSnapshot.setDeserializeMainFunction(()=>console.log(globalThis.demo))',
        )
        t.run(N, "--snapshot-blob=startup.blob", "--build-snapshot", "build.cjs")
        (t.path / "build.cjs").unlink()
        return t.run(N, "--snapshot-blob=startup.blob")

    one(
        "v8",
        V8,
        "Binary snapshots",
        "Create a V8 startup snapshot through Node. Restore the saved value from the blob in another process after deleting its builder.",
        "42",
        snapshot,
    )
    one(
        "v8",
        V8,
        "Debug protocol",
        "Use an in-process Inspector session and read the result of a Runtime.evaluate message.",
        "42",
        lambda t: script(
            t,
            N,
            "import {Session} from 'node:inspector/promises';let s=new Session();s.connect();console.log((await s.post('Runtime.evaluate',{expression:'7*6'})).result.value);s.disconnect()",
        ),
    )
    one(
        "v8",
        V8,
        "Worker isolation",
        "Set different values for the same global in the main Node isolate and an independent Worker. Compare the values after a message.",
        "other:main",
        lambda t: script(
            t,
            N,
            """import {Worker} from 'node:worker_threads';globalThis.label='main';let w=new Worker("globalThis.label='other';require('node:worker_threads').parentPort.postMessage(globalThis.label)",{eval:true});w.on('message',val=>console.log(val+':'+globalThis.label))""",
        ),
    )

    def jit(t):
        data = t.run(
            N,
            "--always-sparkplug",
            "--trace-baseline",
            "-e",
            "function sampleTriple(n){return n*3} console.log(sampleTriple(14))",
        )
        return yes(
            any(
                "sampleTriple" in line and "BASELINE" in line.upper()
                for line in data.splitlines()
            )
            and "42" in data.splitlines()
        )

    one(
        "v8",
        V8,
        "JIT compilation",
        "Request eager Sparkplug compilation and confirm the baseline trace names the function whose call returned 42. This exercises the baseline tier.",
        "yes",
        jit,
    )


if __name__ == "__main__":
    for c, fn in [(N, node), (B, bun), (D, deno)]:
        if len(sys.argv) == 1 or IDS[c] in sys.argv:
            common(c)
            fn()
    if len(sys.argv) == 1 or "v8" in sys.argv:
        v8()
    finish()
