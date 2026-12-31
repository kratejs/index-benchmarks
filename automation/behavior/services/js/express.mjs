import express from "express";
import multer from "multer";
import parser from "cookie-parser";
import session from "cookie-session";
import compress from "compression";
import { rateLimit } from "express-rate-limit";
import { checkSchema, validationResult } from "express-validator";
const app = express(),
  secret = "local-plant-sample-123456789012345678";
app.set("trust proxy", "loopback");
app.use((q, r, n) => {
  q.plant = "Cedar";
  n();
});
app.get("/middleware", (q, r) => r.send(q.plant));
const group = express.Router();
group.use((q, r, n) => {
  q.branch = "branch";
  n();
});
group.get("/leaf", (q, r) => r.send("green"));
group.get("/middleware", (q, r) => r.send(q.branch));
app.use("/group", group);
app.post("/method", (q, r) => r.send("posted"));
app.post("/form", express.urlencoded({ extended: false }), (q, r) =>
  r.send(q.body.name),
);
app.post("/multi", multer().single("sample"), (q, r) => r.send(q.file.buffer));
app.get("/redirect", (q, r) => r.redirect("/dest"));
app.get("/input", (q, r) => r.send(q.get("X-Plant")));
app.get("/output", (q, r) => r.set("X-Tree", "Cedar").end());
app.get("/cookie", parser(), (q, r) => r.send(q.cookies.plant));
app.get("/set", (q, r) => r.cookie("plant", "Cedar").end());
app.post("/raw", express.raw(), (q, r) => r.send(q.body));
app.get("/head", (q, r) => r.set("X-Head", "yes").send("body"));
app.use("/files", express.static("files"));
app.get("/html", (q, r) => r.type("html").send("<b>Cedar</b>"));
app.post("/limit", express.json({ limit: 4, strict: false }), (q, r) =>
  r.send(q.body),
);
app.get("/compress", compress(), (q, r) =>
  r.type("text").send("tree".repeat(512)),
);
app.get("/error", (q, r, n) => n(new Error("handled")));
app.get("/wild/*rest", (q, r) => r.send("matched"));
app.get("/proxy", (q, r) => r.send(q.ip));
app.get("/download", (q, r) => r.download("files/tree.txt"));
app.get("/signed", parser(secret), (q, r) =>
  q.signedCookies.plant
    ? r.send(q.signedCookies.plant)
    : r.cookie("plant", "Cedar", { signed: true }).end(),
);
app.get(
  "/session",
  session({ name: "testsession", keys: [secret] }),
  (q, r) => {
    if (q.session.plant) return r.send(q.session.plant);
    q.session.plant = "Cedar";
    r.send("saved");
  },
);
app.post(
  "/validate",
  express.json(),
  checkSchema({ n: { isInt: true } }, ["body"]),
  (q, r) => r.sendStatus(validationResult(q).isEmpty() ? 200 : 400),
);
app.get("/bytes", (q, r) => {
  const s = "0123456789",
    range = q.range(s.length);
  if (Array.isArray(range))
    return r.status(206).send(s.slice(range[0].start, range[0].end + 1));
  r.send(s);
});
app.get("/async", async () => {
  await Promise.resolve();
  throw new Error("async");
});
app.post("/text", express.text(), (q, r) => r.send(q.body));
app.get("/format", (q, r) =>
  r.format({
    "text/plain": () => r.send("plain"),
    "text/html": () => r.send("<b>HTML</b>"),
  }),
);
app.post("/detect", (q, r) => r.send(q.is("text/plain")));
app.get("/links", (q, r) => r.links({ next: "/page2" }).end());
app.get("/rate", rateLimit({ limit: 1, windowMs: 60000 }), (q, r) =>
  r.send("ok"),
);
app.use((e, q, r, n) =>
  r.status(e.status ?? (e.message === "async" ? 409 : 418)).send(e.message),
);
const srv = app.listen(0, "127.0.0.1", () =>
  console.log(JSON.stringify({ port: srv.address().port })),
);
