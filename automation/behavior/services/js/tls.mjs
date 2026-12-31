import Fastify from "fastify";
import { readFileSync } from "node:fs";
const app = Fastify({
  https: { key: readFileSync("key.pem"), cert: readFileSync("cert.pem") },
});
app.get("/tls", async () => "Cedar");
await app.listen({ host: "127.0.0.1", port: Number(process.argv[3]) });
