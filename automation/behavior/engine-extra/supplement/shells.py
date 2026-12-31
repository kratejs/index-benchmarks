"""Exercises for developer shells and opt-in builds. Shared runner is in the parent folder."""

import os
import re
import sys
from pathlib import Path

from checks import TOOLS as T
from checks import batch, finish, one, pairs, yes

HERE = Path(__file__).resolve().parent
JSC = "WebKitGTK 2.52.6-0ubuntu0.24.04.2 jsc"
MOZ = "115.10.0-1 Ubuntu libmozjs-115"
QUICK = "56499f410f593162fe2b64c782ca684fe0a3617d with QJS_ENABLE_NAPI"
HERMES = "0eb9b94e72438fa29e298f1756b96e38cfa3e033 with HERMESVM_ALLOW_JIT=1"
LIB = T / "root/usr/lib/x86_64-linux-gnu"
JS = T / "root/usr/bin/jsc"


def shells():
    def d8(t):
        t.file("helper.js", "function triple(n){return n*3}")
        t.file(
            "main.js", 'd8.file.execute("helper.js");print(version()+":"+triple(14))'
        )
        return t.run(T / "d8/d8", "main.js")

    one(
        "v8",
        "16.2.100 d8",
        "Developer shell",
        "Load a second local script with d8.file.execute, call its function in the original context and print the shell version with the result.",
        "16.2.100:42",
        d8,
    )

    def addon(t):
        suffix = "dylib" if sys.platform == "darwin" else "so"
        name = "binding." + suffix
        t.file(name, (T / name).read_bytes())
        return t.run(T / "ngdev/qjs", "--napi", "-e", f'print(napi("./{name}").answer)')

    one(
        "quickjs-ng",
        QUICK,
        "Native extensions",
        "Enable experimental Node-API in a pinned development build. Load a local C addon with --napi and read its numeric export. This option is absent from the 0.19.0 release.",
        "42",
        addon,
    )

    def debug(t):
        data = t.run(
            sys.executable, "-B", HERE / "jerry.py", T / "jerryscript-3.0.0", timeout=10
        )
        d = pairs(data)
        return ":".join(str(d.get(k)) for k in ["version", "evaluated", "output"])

    one(
        "jerryscript",
        "3.0.0 with debugger",
        "Debug protocol",
        "Connect the bundled Python debugger over a private pseudo-terminal. Negotiate protocol version 9, evaluate 6 × 7, resume and compare the target output.",
        "9:42:42",
        debug,
    )
    if sys.platform != "linux":
        return
    if os.environ.get("ARM64_EXAMPLE") == "1":

        def cross(t):
            t.file("sum.js", "print(6*7)")
            return t.run(
                "qemu-aarch64",
                "-L",
                "/usr/aarch64-linux-gnu",
                T / "jerryscript-3.0.0/arm64/bin/jerry",
                "sum.js",
            )

        one(
            "jerryscript",
            "3.0.0 Linux AArch64 es.next",
            "Cross-compilation",
            "Run a JerryScript CLI cross-compiled with its Linux AArch64 toolchain under qemu-aarch64 on x86-64. Confirm the arithmetic result. No hardware claim.",
            "42",
            cross,
        )

    def embed(t):
        d = pairs(t.run(T / "mozprobe", env={"LD_LIBRARY_PATH": str(LIB)}))
        return dict(d, stack=d.get("eval"))

    batch(
        "spidermonkey",
        MOZ,
        {
            "eval": (
                "Embedding API",
                "Initialize SpiderMonkey in C++, create a global and a realm, and evaluate an arithmetic script through JS::Evaluate.",
                "42",
            ),
            "stack": (
                "Stack limit",
                "Call JS_SetNativeStackQuota with 1 MiB before evaluation. Run a six-step recursive sum and double it without approaching the quota.",
                "42",
            ),
            "events": (
                "GC instrumentation",
                "Set a host GC callback, request one explicit collection through JS_GC and observe start and end notifications.",
                "1:1",
            ),
        },
        embed,
    )

    def module(t, dynamic=False):
        t.file("helper.mjs", "export const answer=42")
        t.file(
            "main.mjs",
            'import("./helper.mjs").then(m=>print(m.answer))'
            if dynamic
            else 'import {answer} from "./helper.mjs";print(answer)',
        )
        return t.run(JS, "--module-file=main.mjs", env={"LD_LIBRARY_PATH": str(LIB)})

    one(
        "javascriptcore",
        JSC,
        "Module loading",
        "Use the WebKitGTK developer shell to load an ECMAScript module and resolve a local static import in a second file.",
        "42",
        module,
    )
    one(
        "javascriptcore",
        JSC,
        "Dynamic imports",
        "Use import() in the WebKitGTK developer shell and print the resolved local module’s export from its promise callback.",
        "42",
        lambda t: module(t, True),
    )

    def baseline(t):
        t.file(
            "main.js",
            "function triple(n){return n*3} let out;for(let i=0;i<100;i++)out=triple(14);print(out)",
        )
        data = t.run(
            JS,
            "-s",
            "--reportTotalCompileTimes=true",
            "--thresholdForJITAfterWarmUp=8",
            "main.js",
            env={"LD_LIBRARY_PATH": str(LIB)},
        )
        match = re.search(r"Baseline Compile Time:\s*([0-9.]+) ms", data)
        return yes(match and float(match[1]) > 0) + ":" + yes("42" in data.splitlines())

    one(
        "javascriptcore",
        JSC,
        "JIT compilation",
        "Enable synchronous compilation in the WebKitGTK shell and lower the warm-up threshold for a small loop. Verify that the baseline compiler ran and the result is 42. No timing is retained.",
        "yes:yes",
        baseline,
    )


def modern():
    def native(t):
        t.file("main.js", "print(6*7)")
        t.run(T / "hdev/bin/shermes", "-O", "-o", "answer", "main.js", timeout=40)
        (t.path / "main.js").unlink()
        return t.run(t.path / "answer")

    one(
        "hermes",
        HERMES,
        "Standalone binary",
        "Compile a local JavaScript file with shermes, remove its source and run the resulting native executable using the same build’s runtime libraries.",
        "42",
        native,
    )

    def compile_jit(t):
        t.file(
            "main.js",
            "function triple(n){return 3*n} let result;for(let n=1;n<=14;n++)result=triple(n);print(result)",
        )
        text = t.run(
            T / "hdev/bin/hermes",
            "-Xjit=on",
            "-Xjit-threshold=2",
            "-Xdump-jitcode=2",
            "main.js",
        )
        return (
            yes(
                any(
                    "JIT successfully compiled" in line and "triple" in line
                    for line in text.splitlines()
                )
            )
            + ":"
            + yes("42" in text.splitlines())
        )

    one(
        "hermes",
        HERMES,
        "JIT compilation",
        "Enable the optional JIT on this pinned source revision, use a threshold of two calls and verify the compiler reports the tripling function and the script prints 42.",
        "yes:yes",
        compile_jit,
    )


if __name__ == "__main__":
    if "--modern" in sys.argv:
        modern()
    else:
        shells()
    finish()
