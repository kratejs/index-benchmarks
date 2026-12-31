const Fastify = require("fastify");
const adapter = require("@fastify/nextjs");
async function probe() {
  const host = Fastify();
  await host.register(adapter, { dev: false });
  host.next("/plant");
  try {
    const result = await host.inject({
      url: "/plant?name=GreenCedar",
      method: "GET",
    });
    console.log(
      result.statusCode +
        " " +
        (result.body.includes("<main>GreenCedar</main>")
          ? "GreenCedar"
          : "missing"),
    );
  } finally {
    await host.close();
  }
}
probe().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
