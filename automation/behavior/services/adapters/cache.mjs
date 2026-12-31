import { Hono } from "./node_modules/hono/dist/index.js";
import { cache } from "./node_modules/hono/dist/middleware/cache/index.js";
const app = new Hono();
let n = 0;
app.get(
  "/color/:name",
  cache({ cacheName: "garden", wait: true, cacheControl: "max-age=60" }),
  (c) => c.text(c.req.param("name") + ++n),
);
const results = [];
for (const name of ["red", "red", "blue"]) {
  const r = await app.request("http://127.0.0.1/color/" + name);
  results.push(await r.text());
}
console.log(results.join(", "));
