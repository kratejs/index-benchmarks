import { spawn } from "node:child_process";
import { pathToFileURL } from "node:url";
const p = spawn(process.argv[2], ["lsp"], {
  stdio: ["pipe", "pipe", "ignore"],
});
let bytes = Buffer.alloc(0);
const timeout = setTimeout(() => {
  p.kill();
  process.exitCode = 2;
}, 7000);
function send(message) {
  const data = JSON.stringify({ jsonrpc: "2.0", ...message });
  p.stdin.write(
    "Content-Length: " + Buffer.byteLength(data) + "\r\n\r\n" + data,
  );
}
p.stdout.on("data", (chunk) => {
  bytes = Buffer.concat([bytes, chunk]);
  while (true) {
    const i = bytes.indexOf("\r\n\r\n");
    if (i === -1) return;
    const n = Number(
      /Content-Length: (\d+)/i.exec(bytes.subarray(0, i).toString())[1],
    );
    if (bytes.length < i + 4 + n) return;
    const obj = JSON.parse(bytes.subarray(i + 4, i + 4 + n));
    bytes = bytes.subarray(i + 4 + n);
    if (obj.method && obj.id !== undefined) send({ id: obj.id, result: null });
    else if (obj.id === 1) {
      const c = obj.result.capabilities;
      console.log(
        Boolean(
          c.hoverProvider && c.completionProvider && c.definitionProvider,
        ),
      );
      send({ method: "initialized", params: {} });
      send({ id: 2, method: "shutdown", params: null });
    } else if (obj.id === 2) {
      clearTimeout(timeout);
      send({ method: "exit", params: null });
      p.stdin.end();
    }
  }
});
send({
  id: 1,
  method: "initialize",
  params: {
    processId: process.pid,
    rootUri: pathToFileURL(process.cwd()).href,
    capabilities: {},
    initializationOptions: { enable: true },
  },
});
