import { Elysia, t, sse } from "elysia";
import { treaty } from "@elysiajs/eden";
import { openapi } from "@elysiajs/openapi";
import { cors } from "@elysiajs/cors";
import { yoga } from "@elysiajs/graphql-yoga";
import { html } from "@elysiajs/html";
import { jwt } from "@elysiajs/jwt";
import { bearer } from "@elysiajs/bearer";
import { serverTiming } from "@elysiajs/server-timing";
import { staticPlugin } from "@elysiajs/static";
import { cron } from "@elysiajs/cron";
import { opentelemetry } from "@elysiajs/opentelemetry";
import {
  InMemorySpanExporter,
  SimpleSpanProcessor,
} from "@opentelemetry/sdk-trace-base";
const extras = [],
  secret = "local-plant-sample-123456789012345678";
const exporter = new InMemorySpanExporter();
const test = new Elysia()
  .use(
    opentelemetry({
      serviceName: "fixture",
      autoDetectResources: false,
      instrumentations: [],
      spanProcessors: [new SimpleSpanProcessor(exporter)],
    }),
  )
  .get("/probe", () => "Cedar");
const r = await test.handle(new Request("http://127.0.0.1/probe"));
extras.push([
  "HTTP request testing",
  "Pass a request to app.handle and read the response in memory.",
  "200 Cedar",
  r.status + " " + (await r.text()),
]);
const { data } = await treaty(test).probe.get();
extras.push([
  "Typed client",
  "Call a local route through the Eden treaty client.",
  "Cedar",
  String(data),
]);
await Bun.sleep(70);
extras.push([
  "Distributed tracing",
  "Capture a completed request span with the OpenTelemetry plugin and an in-memory exporter.",
  "true",
  String(exporter.getFinishedSpans().some((s) => s.name.includes("probe"))),
]);
let tick = false;
const timer = new Elysia().use(
  cron({
    name: "garden",
    pattern: "* * * * * *",
    run() {
      tick = true;
    },
  }),
);
for (let i = 0; i < 40 && !tick; i++) await Bun.sleep(50);
timer.store.cron.garden.stop();
extras.push([
  "Scheduled jobs",
  "Run a Cron plugin callback on a one-second schedule, then stop it.",
  "true",
  String(tick),
]);

const timed = new Elysia()
  .use(serverTiming({ enabled: true }))
  .get("/timed", () => "ok");
const timing = await timed.handle(new Request("http://127.0.0.1/timed"));
extras.push([
  "Server timing",
  "Inspect the request timing header for a duration.",
  "true",
  String(timing.headers.get("server-timing")?.includes("dur=")),
]);
const app = new Elysia({ cookie: { secrets: secret, sign: ["signedPlant"] } })
  .use(cors({ origin: "https://site.example" }))
  .use(html())
  .use(openapi({ path: "/docs", specPath: "/spec" }))
  .use(
    yoga({
      typeDefs: "type Query{plant:String}",
      resolvers: { Query: { plant: () => "Cedar" } },
    }),
  )
  .use(jwt({ name: "token", secret }))
  .use(bearer())
  .use(await staticPlugin({ assets: "files", prefix: "/files" }))
  .use(new Elysia().get("/plugin", () => "plugin"))
  .state("gardenPlant", "Cedar")
  .get("/state", ({ store }) => store.gardenPlant)
  .get("/state2", ({ store }) => store.gardenPlant)
  .get("/param/:name", ({ params }) => params.name)
  .group("/group", (g) => g.get("/leaf", () => "green"))
  .get("/query", ({ query }) => query.name)
  .get("/wild/*", () => "matched")
  .post("/method", () => "posted")
  .post("/json", ({ body }) => body.name)
  .post("/text", ({ body }) => body)
  .post("/validate", () => "ok", { body: t.Object({ n: t.Integer() }) })
  .post("/form", ({ body }) => body.name)
  .post("/multi", async ({ body }) => body.sample.text())
  .get("/input", ({ headers }) => headers["x-plant"])
  .get("/output", ({ set }) => {
    set.headers["X-Tree"] = "Cedar";
    return "ok";
  })
  .get("/redirect", ({ redirect }) => redirect("/dest", 302))
  .get("/status", ({ status }) => status(202, "queued"))
  .get("/cookie", ({ cookie: { plant } }) => plant.value)
  .get("/set", ({ cookie: { plant } }) => {
    plant.value = "Cedar";
    return "saved";
  })
  .get("/signed", ({ cookie: { signedPlant } }) => {
    if (signedPlant.value) return signedPlant.value;
    signedPlant.value = "Cedar";
    return "saved";
  })
  .get("/issue", ({ token }) => token.sign({ name: "Cedar" }))
  .get("/token", async ({ token, bearer }) => (await token.verify(bearer)).name)
  .get("/bearer", ({ bearer }) => bearer)
  .get("/stream", function* () {
    yield "pine";
    yield "tree";
  })
  .get("/events", function* () {
    yield sse({ data: "Cedar" });
  })
  .get("/life", ({ set }) => set.headers["x-marker"], {
    transform: ({ set }) => {
      set.headers["x-marker"] = "a";
    },
    beforeHandle: ({ set }) => {
      set.headers["x-marker"] += "b";
    },
  })
  .ws("/ws", {
    message(ws, message) {
      ws.send(message.toUpperCase());
    },
  })
  .use(
    new Elysia()
      .onError(({ status }) => status(418, "handled"))
      .get("/error", () => {
        throw new Error("fixture");
      }),
  )
  .get("/html", () => "<html><body><b>Cedar</b></body></html>")
  .listen({ hostname: "127.0.0.1", port: 0 });
console.log(JSON.stringify({ port: app.server.port, extras }));
