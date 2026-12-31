from checks import HERE, TOOLS, finish, one

one(
    "spidermonkey",
    "mozilla-release 6adea71a4273defa0fa5ffd899e91a01f730df13, build 20261211005322",
    "WASI target",
    "Instantiate Mozilla’s published js.wasm shell with the Node WASI preview1 host and no preopened directories. Read the result of a JavaScript expression.",
    "42",
    lambda t: t.run("node", "--no-warnings", HERE / "wasm.mjs", TOOLS / "spider.wasm"),
)
finish()
