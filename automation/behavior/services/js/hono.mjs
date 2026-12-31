import { Hono } from "hono";
import { serve, upgradeWebSocket } from "@hono/node-server";
import { WebSocketServer } from "ws";
import {
  setCookie,
  getCookie,
  setSignedCookie,
  getSignedCookie,
} from "hono/cookie";
import { streamText, streamSSE } from "hono/streaming";
import { basicAuth } from "hono/basic-auth";
import { bearerAuth } from "hono/bearer-auth";
import { etag } from "hono/etag";
import { compress } from "hono/compress";
import { csrf } from "hono/csrf";
import { secureHeaders } from "hono/secure-headers";
import { requestId } from "hono/request-id";
import { bodyLimit } from "hono/body-limit";
import { timeout } from "hono/timeout";
import { logger } from "hono/logger";
import { jwt, sign } from "hono/jwt";
import { hc } from "hono/client";
import { zValidator } from "@hono/zod-validator";
import { z } from "zod";
import { graphqlServer } from "@hono/graphql-server";
import { buildSchema } from "graphql";
const app = new Hono(),
  secret = "local-plant-sample-123456789012345678";
const records = [],
  extras = [];
app.get(
  "/node",
  logger((line) => records.push(line)),
  (c) => c.text("node"),
);
app.route(
  "/group",
  new Hono().get("/leaf", (c) => c.text("green")),
);
app.post("/method", (c) => c.text("posted"));
app.post("/form", async (c) => c.text((await c.req.parseBody()).name));
app.post("/multi", async (c) =>
  c.text(await (await c.req.parseBody()).sample.text()),
);
app.get("/redirect", (c) => c.redirect("/dest"));
app.get("/input", (c) => c.text(c.req.header("X-Plant")));
app.get("/output", (c) => {
  c.header("X-Tree", "Cedar");
  return c.text("ok");
});
app.get("/cookie", (c) => c.text(getCookie(c, "plant")));
app.get("/set", (c) => {
  setCookie(c, "plant", "Cedar");
  return c.text("ok");
});
app.post("/raw", async (c) => c.body(await c.req.arrayBuffer()));
app.get("/html", (c) => c.html("<b>Cedar</b>"));
app.get(
  "/middleware",
  async (c, next) => {
    c.set("plant", "Cedar");
    await next();
  },
  (c) => c.text(c.get("plant")),
);
app.post("/limit", bodyLimit({ maxSize: 4 }), (c) => c.text("ok"));
app.get("/stream", (c) =>
  streamText(c, async (s) => {
    await s.write("pine");
    await s.write("tree");
  }),
);
app.get("/events", (c) =>
  streamSSE(c, async (s) => s.writeSSE({ data: "Cedar" })),
);
app.get("/compress", compress(), (c) => c.text("tree".repeat(512)));
app.notFound((c) => c.text("lost", 404));
app.onError((e, c) =>
  e.getResponse ? e.getResponse() : c.text("handled", 418),
);
app.get("/error", () => {
  throw new Error("sample");
});
app.get("/timeout", timeout(15), async (c) => {
  await new Promise((r) => setTimeout(r, 100));
  return c.text("late");
});
app.get("/auth", basicAuth({ username: "leaf", password: "demo" }), (c) =>
  c.text("leaf"),
);
app.get(
  "/ws",
  upgradeWebSocket(() => ({
    onMessage(e, ws) {
      ws.send(e.data.toUpperCase());
    },
  })),
);
app.get("/wild/*", (c) => c.text("matched"));
app.get("/signed", async (c) => {
  const name = await getSignedCookie(c, secret, "plant");
  if (name) return c.text(name);
  await setSignedCookie(c, "plant", "Cedar", secret);
  return c.text("saved");
});
app.get("/id", requestId(), (c) => c.text(c.get("requestId")));
app.post(
  "/validate",
  zValidator("json", z.object({ n: z.number().int() })),
  (c) => c.text("ok"),
);
app.post(
  "/graphql",
  graphqlServer({
    schema: buildSchema("type Query{plant:String}"),
    rootResolver: () => ({ plant: () => "Cedar" }),
  }),
);
app.get("/issue", async (c) =>
  c.text(await sign({ name: "Cedar" }, secret, "HS256")),
);
app.get("/token", jwt({ secret, alg: "HS256" }), (c) =>
  c.text(c.get("jwtPayload").name),
);
app.post("/csrf", csrf(), (c) => c.text("ok"));
app.get("/bytes", etag(), (c) => c.text("0123456789"));
app.get(
  "/policy",
  secureHeaders({ contentSecurityPolicy: { defaultSrc: ["'self'"] } }),
  (c) => c.text("ok"),
);
app.get("/bearer", bearerAuth({ token: "sample" }), (c) => c.text("allowed"));
const r = await app.request("/node");
extras.push([
  "HTTP request testing",
  "Dispatch an in-process request with app.request.",
  "200 node",
  r.status + " " + (await r.text()),
]);
extras.push([
  "Logging",
  "Collect both incoming and outgoing log records for a local route.",
  "2",
  String(records.filter((v) => v.includes("/node")).length),
]);
const client = hc("http://127.0.0.1", { fetch: app.request.bind(app) });
extras.push([
  "Typed client",
  "Dispatch a request through the hc client with an in-process transport.",
  "green",
  await (await client.group.leaf.$get()).text(),
]);
const server = serve(
  {
    fetch: app.fetch,
    hostname: "127.0.0.1",
    port: 0,
    websocket: { server: new WebSocketServer({ noServer: true }) },
  },
  (s) => console.log(JSON.stringify({ port: s.port, extras })),
);
