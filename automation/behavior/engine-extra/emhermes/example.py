from checks import TOOLS, finish, one


def demo(t):
    shell = TOOLS / "wasm-hermes/bin/hermes.js"
    if shell.with_suffix(".wasm").read_bytes()[:4] != b"\x00asm":
        return "no Wasm module"
    t.file("answer.js", "print(6*7)")
    return t.run("node", shell, "answer.js")


one(
    "hermes",
    "0eb9b94e72438fa29e298f1756b96e38cfa3e033 with Emscripten 7.0.5 and pthreads",
    "WebAssembly target",
    "Compile the Hermes shell to WebAssembly with Emscripten and a two-worker pthread pool. Run a local arithmetic script through that shell in Node and require a clean exit.",
    "42",
    demo,
)
finish()
