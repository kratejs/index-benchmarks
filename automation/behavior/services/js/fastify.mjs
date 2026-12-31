import Fastify from "fastify";
import { Readable, Writable } from "node:stream";
import { resolve } from "node:path";
import { connect } from "node:http2";
import form from "@fastify/formbody";
import multipart from "@fastify/multipart";
import files from "@fastify/static";
import cookie from "@fastify/cookie";
import session from "@fastify/session";
import compress from "@fastify/compress";
import websocket from "@fastify/websocket";
import swagger from "@fastify/swagger";
import sse from "@fastify/sse";
import { timeoutSample } from "./timeout.mjs";
const extras = [];
extras.push([
  "Request timeouts",
  "Pause a two-byte local POST between bytes beyond the configured request timeout.",
  "408",
  await timeoutSample(),
]);
let log = "";
const inject = Fastify({
  logger: {
    stream: new Writable({
      write(b, e, cb) {
        log += b;
        cb();
      },
    }),
  },
});
let closed = false;
inject.get("/example", async () => "Cedar");
inject.addHook("onClose", async () => {
  closed = true;
});
const result = await inject.inject({ method: "GET", url: "/example" });
extras.push([
  "HTTP request testing",
  "Dispatch an in-process request using inject.",
  "200 Cedar",
  result.statusCode + " " + result.payload,
]);
extras.push([
  "Logging",
  "Capture a request record emitted by the server logger.",
  "true",
  String(log.includes("/example")),
]);
await inject.close();
extras.push([
  "Graceful shutdown",
  "Close the temporary app and verify the onClose hook ran.",
  "true",
  String(closed),
]);
const opts = { host: "127.0.0.1", port: 0 };
const h2 = Fastify({ http2: true });
h2.get("/", async (r) => r.raw.httpVersion);
await h2.listen(opts);
const client = connect("http://127.0.0.1:" + h2.server.address().port);
const stream = client.request({ ":path": "/" });
stream.end();
let version = "";
for await (const b of stream) version += b;
client.close();
await h2.close();
extras.push([
  "HTTP/2",
  "Send an HTTP/2 request to an unencrypted loopback listener and read the version seen by the server.",
  "2.0",
  version,
]);
let id = 0;
const app = Fastify({ trustProxy: "127.0.0.1", genReqId: () => String(++id) });
await app.register(swagger, {
  openapi: { info: { title: "Garden", version: "1" } },
});
await app.register(form);
await app.register(multipart);
await app.register(files, { root: resolve("files"), prefix: "/files/" });
await app.register(cookie);
await app.register(session, {
  secret: "local-plant-sample-123456789012345678",
  cookie: { secure: false },
});
await app.register(compress, { global: false });
await app.register(websocket);
await app.register(sse);
app.register(async (s) => s.get("/leaf", async () => "green"), {
  prefix: "/group",
});
app.post("/method", async () => "posted");
app.post("/form", async (q) => q.body.name);
app.post("/multi", async (q) => (await q.file()).toBuffer());
app.get("/redirect", async (q, r) => r.redirect("/dest"));
app.get("/input", async (q) => q.headers["x-plant"]);
app.get("/output", async (q, r) => r.header("X-Tree", "Cedar").send("OK"));
app.get("/cookie", async (q) => q.cookies.plant);
app.get("/head", async (q, r) => r.header("X-Head", "yes").send("body"));
app.get("/html", async (q, r) => r.type("text/html").send("<b>Cedar</b>"));
app.post("/limit", { bodyLimit: 4 }, async (q) => q.body);
app.get("/stream", async () => Readable.from(["pine", "tree"]));
app.get("/events", { sse: true }, async (q, r) => {
  await r.sse.send({ data: "Cedar" });
});
app.get("/compress", { compress: { threshold: 16 } }, async (q, r) =>
  r.type("text/plain").send("tree".repeat(512)),
);
app.setNotFoundHandler((q, r) => r.code(404).send("lost"));
app.setErrorHandler((e, q, r) => {
  if (e.validation) return r.code(400).send("invalid");
  if (e.statusCode) return r.code(e.statusCode).send(e.message);
  return r.code(418).send("handled");
});
app.get("/error", async () => {
  throw new Error("demo");
});
app.get("/ws", { websocket: true }, (socket) => {
  socket.on("message", (message) =>
    socket.send(message.toString().toUpperCase()),
  );
});
app.get("/wild/*", async () => "matched");
app.get("/proxy", async (q) => q.ip);
app.get("/download", async (q, r) => r.download("tree.txt"));
app.get("/session", async (q) => {
  if (q.session.plant) return q.session.plant;
  q.session.plant = "Cedar";
  return "saved";
});
app.get("/id", async (q) => String(q.id));
app.post(
  "/validate",
  {
    schema: {
      body: {
        type: "object",
        properties: { n: { type: "integer" } },
        required: ["n"],
      },
    },
  },
  async (q) => "ok",
);
app.get(
  "/shape",
  {
    schema: {
      response: {
        200: { type: "object", properties: { name: { type: "string" } } },
      },
    },
  },
  async () => ({ name: "Cedar", more: 42 }),
);
app.decorate("tree", () => "Cedar");
app.get("/decorate", async () => app.tree());
for (const [version, name] of [
  ["1.0.0", "one"],
  ["2.0.0", "two"],
])
  app.get("/version", { constraints: { version } }, async () => name);
app.addContentTypeParser("text/plant", { parseAs: "string" }, (q, body, done) =>
  done(null, body.toUpperCase()),
);
app.post("/custom", async (q) => q.body);
app.get(
  "/hook",
  {
    preHandler: async (q) => {
      q.marker = "before";
    },
  },
  async (q) => q.marker,
);
app.get(
  "/life",
  {
    onRequest: async (q) => {
      q.marker = "a";
    },
    preHandler: async (q) => {
      q.marker += "b";
    },
  },
  async (q) => q.marker,
);
app.register(async (s) => {
  s.decorate("inner", "plugin");
  s.get("/plugin", async () => s.inner);
});
app.get("/spec", async () => app.swagger());
await app.listen(opts);
console.log(JSON.stringify({ port: app.server.address().port, extras }));
