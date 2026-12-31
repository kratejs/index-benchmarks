import { WASI } from "node:wasi";
import { readFileSync } from "node:fs";
const wasi = new WASI({
  version: "preview1",
  args: ["qjs", "-e", "print(6*7)"],
  env: {},
  preopens: {},
});
const { instance } = await WebAssembly.instantiate(
  readFileSync(process.argv[2]),
  wasi.getImportObject(),
);
process.exitCode = wasi.start(instance);
