"""Short, valid examples for pinned shells, compilers and embedders."""

import functools
import http.server
import os
import sys
import threading

from checks import HERE, batch, finish, one, pairs, repl, yes
from checks import TOOLS as T

OP = "1afc85aa53c4002c6ee5ad22c98072c0c5811ce7"
JSVER = os.environ.get("JS115_VERSION", "115.10.0esr")
Q = T / "src/quickjs-2026-06-04"
CASE = "built-ins/Array/prototype/map/length.js"


def hermes():
    batch(
        "hermes",
        "0.13.0 source build with JSI",
        {
            "eval": (
                "Embedding API",
                "Evaluate 6 × 7 using makeHermesRuntime and return a number through JSI.",
                "42",
            ),
            "memory": (
                "Memory limits",
                "Set 8 MiB initial and 64 MiB maximum GC hints and read back both byte counts from the runtime configuration used for evaluation. No pressure test.",
                "8388608:67108864",
            ),
            "stack": (
                "Stack limit",
                "Set and read a register capacity of 65,536 and sum 1 through 6 recursively. This exercises configuration only.",
                "65536:21",
            ),
            "global": (
                "Runtime identification",
                "Check whether this standalone JSI runtime exposes HermesInternal as an object. React Native is outside this example.",
                "1",
            ),
            "native": (
                "Native extensions",
                "Invoke a C++ function created with JSI from JavaScript. Only the JSI host function path is exercised.",
                "42",
            ),
            "host": (
                "Host object bridge",
                "Expose a JSI HostObject with a numeric property and multiply it by six from JavaScript.",
                "42",
            ),
            "gc": (
                "GC instrumentation",
                "Use a GCConfig callback to observe collection start and end around an explicit collection.",
                "1:1",
            ),
            "weak": (
                "Weak references",
                "Lock a JSI WeakObject while its target is still strongly held. Check identity and read the host property after collection.",
                "1:7",
            ),
        },
        lambda t: pairs(t.run(T / "hermesprobe")),
    )


def shell(product, version, cmd):
    one(
        product,
        version,
        "REPL",
        "Feed 6 × 7 to the interactive prompt through standard input and read the computed value.",
        "42",
        lambda t: repl(t, cmd),
        "runtime" if product == "opon" else "engine",
    )


def child(product, version, cmd):
    one(
        product,
        version,
        "Subprocesses",
        "Call os.exec to run a local printf executable and observe its text and exit status.",
        "child0",
        lambda t: t.run(
            cmd, "--std", "-e", 'print(os.exec(["/usr/bin/printf","%s","child"]))'
        ),
        "runtime" if product == "opon" else "engine",
    )


def serve(t):
    t.file("answer.txt", "local42")

    class Handler(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass

    with http.server.HTTPServer(
        ("127.0.0.1", 0), functools.partial(Handler, directory=t.path)
    ) as server:
        worker = threading.Thread(
            target=server.serve_forever, args=(0.05,), daemon=True
        )
        worker.start()
        try:
            return t.run(
                T / "target/debug/opon",
                "--std",
                "-e",
                f'print(std.urlGet("http://127.0.0.1:{server.server_port}/answer.txt"))',
            )
        finally:
            server.shutdown()
            worker.join()


def opon():
    batch(
        "opon",
        OP,
        {
            "closure": (
                "Embedding API",
                "Register a Rust closure that triples a number and read its JavaScript return value back as i32.",
                "42",
            ),
            "memory": (
                "Memory limits",
                "Configure a 64 MiB runtime limit. Read the byte ceiling back and confirm a small script reports positive usage below it.",
                "67108864:true",
            ),
            "class": (
                "Host object bridge",
                "Use the macro feature to construct a Rust object from JavaScript, then read a getter and call a method.",
                "[7, 42]",
            ),
            "stack": (
                "Stack limit",
                "Set a 1 MiB maximum stack and recursively sum 1 through 6 in the resulting context. Only ordinary use under the limit is checked.",
                "21",
            ),
            "callback": (
                "Execution interruption",
                "Register a non-stopping interrupt handler. Check that the VM polls it while summing 1 through 12,000 to completion.",
                "true:72006000",
            ),
            "gc": (
                "Garbage collection",
                "Call run_gc, confirm the collection counter advances and call a still-reachable host object.",
                "true:28",
            ),
        },
        lambda t: pairs(t.run(T / "target/debug/examples/feature_checks")),
    )
    if sys.platform != "linux":
        return
    tool = T / "target/debug/opon"
    shell("opon", OP, [tool, "-i"])
    child("opon", OP, tool)
    one(
        "opon",
        OP,
        "HTTP client",
        "Read a text file through std.urlGet from a temporary plain HTTP server on 127.0.0.1.",
        "local42",
        serve,
        "runtime",
    )

    def jit(t):
        val = t.run(
            tool,
            "-e",
            "function triple(x){return 3*x};let n;for(let i=1;i<=14;i++)n=triple(i);print(n)",
            env={"OPON_JIT_MAP": str(t.path / "compiled.map"), "OPON_JIT_HOT": "2"},
        )
        text = (t.path / "compiled.map").read_text()
        return (
            val
            + ":"
            + yes(
                any("triple" in line and " base " in line for line in text.splitlines())
            )
        )

    one(
        "opon",
        OP,
        "JIT compilation",
        "Set the documented hotness threshold to two and check that the JIT map names the baseline code for a short tripling function.",
        "42:yes",
        jit,
    )

    def run_case(t):
        data = t.run(
            T / "target/debug/opon-test262",
            "--engine",
            str(tool) + " --test262-worker",
            "--test262",
            T / "test262",
            "-j",
            "1",
            CASE,
        )
        return yes("2/2 runs pass" in data and "1 tests, 0 skipped" in data)

    one(
        "opon",
        OP,
        "Language conformance suite",
        "Run one pinned Test262 case about Array.prototype.map.length in both modes using the Opon worker. Check that neither run was skipped.",
        "yes",
        run_case,
    )


def quick():
    for product, v, cmd, host, runner in [
        ("quickjs", "2026-06-04", Q / "qjs", T / "quickprobe", Q / "run-test262"),
        ("quickjs-ng", "0.19.0", T / "ng", T / "ngprobe", T / "ngbuild/run-test262"),
    ]:
        shell(product, v, [cmd, "-i"])
        child(product, v, cmd)

        def case(t):
            t.file("test/length.js", (T / "test262/test" / CASE).read_bytes())
            t.file(
                "case.conf",
                f"[config]\nharnessdir={T}/test262/harness\nmode=both\nstyle=new\n",
            )
            text = t.run(runner, "-v", "-c", "case.conf", "-d", "test")
            return "0/2 errors" if "Result: 0/2 errors" in text else text[:80]

        one(
            product,
            v,
            "Language conformance suite",
            "Use run-test262 for one pinned Array.prototype.map.length case in strict and non-strict modes.",
            "0/2 errors",
            case,
        )
        tests = {
            "stack": (
                "Stack limit",
                "Call JS_SetMaxStackSize with 1 MiB and run a six-step recursive sum. Only normal execution with the configured limit is checked.",
                "21",
            )
        }
        if product == "quickjs-ng":
            tests.update(
                {
                    "raw": (
                        "Embedding API",
                        "Create a raw context, enable base objects and evaluation, and evaluate 6 × 7.",
                        "42",
                    ),
                    "amalgam": (
                        "Single-file integration",
                        "Link the C host to the release amalgamation and evaluate a six-step recursive sum in a standard context.",
                        "21",
                    ),
                    "callback": (
                        "Execution interruption",
                        "Install an interrupt handler that always permits execution. Observe a callback and the complete sum from 1 through 12,000.",
                        "1:72006000",
                    ),
                    "rejection": (
                        "Promise rejection tracking",
                        "Observe rejection with reason 17 and subsequent handling by catch. The event mask combines rejection (1) and handling (2).",
                        "3",
                    ),
                    "buffer": (
                        "Typed array bridge",
                        "Read the byte offset, byte length, element width and data of a two-byte subarray through JS_GetTypedArrayBuffer.",
                        "1:2:1:6:7",
                    ),
                    "gc": (
                        "Garbage collection",
                        "Call JS_RunGC while retaining a typed array and its buffer. Read the subarray through the C API after collection.",
                        "1:2:1:6:7",
                    ),
                    "memory": (
                        "Memory limits",
                        "Set a 64 MiB ceiling and read the byte limit and current allocation range with JS_ComputeMemoryUsage.",
                        "67108864:1",
                    ),
                }
            )

        def embedding(t):
            d = pairs(t.run(host))
            return dict(d, amalgam=d.get("stack"), gc=d.get("buffer"))

        batch(product, v, tests, embedding)

    def standalone(t):
        t.file("answer.js", "print(6*7)")
        t.run(Q / "qjsc", "-e", "-o", "answer.c", "answer.js")
        t.run(
            "cc",
            "-I",
            Q,
            "answer.c",
            Q / "libquickjs.a",
            "-lm",
            "-lpthread",
            "-ldl",
            "-o",
            "answer",
        )
        (t.path / "answer.js").unlink()
        return t.run(t.path / "answer")

    one(
        "quickjs",
        "2026-06-04",
        "Standalone binary",
        "Generate a C entry point with qjsc, link it with libquickjs and run the executable after removing its source script.",
        "42",
        standalone,
    )

    def serialized(t):
        t.file("answer.js", "6*7")
        t.run(T / "qjsc-ng", "-C", "-b", "-o", "answer.qbc", "answer.js")
        return t.run(T / "bytecode")

    one(
        "quickjs-ng",
        "0.19.0",
        "Bytecode serialization",
        "Write raw bytecode with qjsc -b and evaluate that bytecode using JS_ReadObject and JS_EvalFunction in a separate host.",
        "42",
        serialized,
    )
    one(
        "quickjs-ng",
        "0.19.0",
        "WASI target",
        "Instantiate the release WASI executable in Node with no preopened directories. Read the result of its JavaScript expression.",
        "42",
        lambda t: t.run(
            "node", "--no-warnings", HERE / "wasm.mjs", T / "qjs-wasi.wasm"
        ),
    )


def boa():
    batch(
        "boa",
        "0.22.0",
        {
            "eval": (
                "Embedding API",
                "Evaluate an arithmetic expression with boa_engine::Context and convert the result to display text.",
                "42",
            ),
            "call": (
                "Host object bridge",
                "Register a callable Rust function on the global object and invoke it from JavaScript.",
                "42",
            ),
            "realms": (
                "Execution realms",
                "Set one global in two realms, then re-enter the first and compare their values.",
                '"second":"first"',
            ),
            "loop": (
                "Execution limits",
                "Set and read a loop limit of 1,000. Run a six-iteration sum below that limit.",
                "1000:21",
            ),
            "stack": (
                "Stack limit",
                "Set and read separate stack size and recursion limits. Recursively sum the numbers 1 through 6.",
                "65536:512:21",
            ),
            "promise": (
                "Promise bridge",
                "Create a pending JsPromise in Rust, resolve it to 42 through the host and inspect both states.",
                "true:true",
            ),
        },
        lambda t: pairs(t.run(T / "target/debug/boa_example")),
    )
    shell("boa", "0.22.0", [T / "boa", "-q"])
    one(
        "boa",
        "0.22.0",
        "Language conformance suite",
        "Enable the CLI’s Test262 host and verify that $262.global refers to the current global object. This checks the host interface only.",
        "true",
        lambda t: t.run(
            T / "boa", "--test262-object", "-e", "$262.global===globalThis"
        ),
    )


def jerry():
    def demo(t):
        d = pairs(t.run(T / "jerryprobe"))
        cache = (T / "src/jerryscript-3.0.0/build/CMakeCache.txt").read_text()
        return dict(
            d,
            stack=yes("JERRY_STACK_LIMIT:STRING=256" in cache)
            + ":"
            + str(d.get("snapshot")),
        )

    batch(
        "jerryscript",
        "3.0.0 with stats, snapshots, VM stop and promise events",
        {
            "heap": (
                "Memory limits",
                "Configure a 768 KiB engine heap and check that reported usable capacity is within 1 KiB of that size.",
                "1",
            ),
            "allocated": (
                "Memory reporting",
                "Read jerry_heap_stats and check for positive allocation and a peak at least as large.",
                "1",
            ),
            "stack": (
                "Stack limit",
                "Confirm the build records a 256 KiB stack limit and run a six-step recursive sum plus a short loop. No overflow is induced.",
                "yes:36",
            ),
            "snapshot": (
                "Binary snapshots",
                "Generate a snapshot into a memory buffer, release the parsed script, then execute the saved snapshot.",
                "36",
            ),
            "callback": (
                "Execution interruption",
                "Enable VM stop support and verify that a periodic jerry_halt_handler callback returning undefined runs.",
                "1",
            ),
            "reason": (
                "Promise rejection tracking",
                "Subscribe to rejection events from a promise with an immediate catch handler. Read its numeric reason.",
                "17",
            ),
        },
        demo,
    )


def spider():
    def examples(t):
        src = """
  print("script="+(6*7));
  const xdr=compileToStencilXDR("7*6");
  print("stencil="+evalStencilXDR(xdr));
  gcparam("maxBytes",256*1024*1024);
  print("memory="+gcparam("maxBytes"));
  const n=gcparam("majorGCNumber"); gc();
  print("gc="+(gcparam("majorGCNumber")>n));
  let called=false;
  setInterruptCallback(()=>{called=true;return true});
  invokeInterruptCallback(ok=>print("callback="+called+":"+ok));
  function marker(){return inJit()}
  print("jit="+marker());
  """
        t.file("main.js", src)
        return pairs(t.run(T / "js115", "--baseline-eager", "main.js"))

    batch(
        "spidermonkey",
        JSVER,
        {
            "script": (
                "Standalone shell",
                "Run a standalone JavaScript file with the Mozilla shell and read its printed arithmetic result.",
                "42",
            ),
            "stencil": (
                "Code caching",
                "Encode a script to a stencil XDR buffer and evaluate the encoded stencil with the shell helper.",
                "42",
            ),
            "memory": (
                "Memory limits",
                "Configure the maxBytes GC parameter to 256 MiB and read back the byte value. The limit applies to the collector.",
                "268435456",
            ),
            "gc": (
                "Garbage collection",
                "Request a collection using gc() and compare the major collection counter before and after.",
                "true",
            ),
            "callback": (
                "Execution interruption",
                "Ask the shell to invoke a registered interrupt callback which returns true. Confirm delivery and continuation.",
                "true:true",
            ),
            "jit": (
                "JIT compilation",
                "Run the shell with eager baseline compilation and check inJit() from inside a function. No optimizing tier is required.",
                "true",
            ),
        },
        examples,
    )


if __name__ == "__main__":
    if "--hermes" in sys.argv:
        hermes()
    else:
        opon()
        quick()
        boa()
        jerry()
        spider()
    finish()
