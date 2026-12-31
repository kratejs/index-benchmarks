"""Portable engine build and vendor conformance runner examples."""

import json
import sys

from checks import TOOLS as T
from checks import finish, one, yes


def boa(t):
    t.file(
        "host.cjs",
        f'const api=require({json.dumps(str(T / "wasm/boa_wasm_example.js"))});console.log(api.evaluate("6 * 7"))',
    )
    return t.run("node", "host.cjs")


def moz(t):
    case = "test262/built-ins/Array/prototype/map/length.js"
    platform = (
        "x86_64-gcc3:Linux:false"
        if sys.platform == "linux"
        else "aarch64-gcc3:Darwin:false"
    )
    env = (
        {"LD_LIBRARY_PATH": str(T / "root/usr/lib/x86_64-linux-gnu")}
        if sys.platform == "linux"
        else {}
    )
    result = t.run(
        "/usr/bin/python3",
        "-B",
        T / "firefox-115.10.0/js/src/tests/jstests.py",
        "--xul-info",
        platform,
        "-j1",
        "--no-progress",
        "-s",
        T / "root/usr/bin/js115",
        case,
        env=env,
    )
    return yes(case in result and "PASS" in result.splitlines())


one(
    "boa",
    "0.22.0 with wasm-bindgen 0.2.132",
    "WebAssembly target",
    "Build boa_engine for wasm32-unknown-unknown with its js feature and wasm_js randomness backend. Instantiate the generated WebAssembly in Node and evaluate 6 × 7 through its Rust context.",
    "42",
    boa,
)
one(
    "spidermonkey",
    "115.10.0-1 Ubuntu js115" if sys.platform == "linux" else "115.10.0esr",
    "Language conformance suite",
    "Run Mozilla’s jstests.py with one bundled Test262 case for the length property of Array.prototype.map. Verify that the named case ran and the harness reported a pass.",
    "yes",
    moz,
)
finish()
