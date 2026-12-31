import Fastify from "fastify";
import { request } from "node:http";
export async function timeoutSample() {
  const unit = Fastify({
    requestTimeout: 90,
    http: { connectionsCheckingInterval: 40, headersTimeout: 80 },
  });
  unit.post("/two", async (r) => r.body);
  await unit.listen({ host: "127.0.0.1", port: 0 });
  try {
    return await new Promise((resolve) => {
      const q = request(
        {
          host: "127.0.0.1",
          port: unit.server.address().port,
          path: "/two",
          method: "POST",
          headers: { "Content-Type": "text/plain", "Content-Length": 2 },
        },
        (r) => {
          r.resume();
          resolve(String(r.statusCode));
        },
      );
      q.setTimeout(1800, () => {
        q.destroy();
        resolve("no response");
      });
      q.on("error", (e) => resolve(e.code));
      q.write("a");
      q.on("close", () => clearTimeout(timer));
      const timer = setTimeout(() => q.end("b"), 800);
    });
  } finally {
    await unit.close();
  }
}
