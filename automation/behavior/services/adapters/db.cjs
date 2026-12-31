const Fastify = require("fastify");
const dynalite = require("dynalite");
const { once } = require("node:events");
const { default: plugin } = require("@blastorg/fastify-aws-dynamodb-cache");
const {
  DynamoDBClient,
  CreateTableCommand,
  GetItemCommand,
} = require("@aws-sdk/client-dynamodb");
async function main() {
  const local = dynalite({ createTableMs: 0 });
  local.listen(0, "127.0.0.1");
  await once(local, "listening");
  const endpoint = "http://127.0.0.1:" + local.address().port;
  const region = "us-east-1";
  const client = new DynamoDBClient({ region, endpoint, maxAttempts: 1 });
  const host = Fastify();
  try {
    const TableName = "garden";
    await client.send(
      new CreateTableCommand({
        TableName,
        KeySchema: [{ AttributeName: "path", KeyType: "HASH" }],
        AttributeDefinitions: [{ AttributeName: "path", AttributeType: "S" }],
        ProvisionedThroughput: { ReadCapacityUnits: 2, WriteCapacityUnits: 2 },
      }),
    );
    await host.register(plugin, {
      dynamoDbAddress: endpoint,
      dynamoDbRegion: region,
      tableName: TableName,
      defaultTTLSeconds: 90,
    });
    let requests = 0;
    host.get(
      "/tree/:name",
      { config: { cache: { cacheEnabled: true } } },
      async (req) => ({ label: req.params.name + ++requests }),
    );
    const values = [];
    for (const name of ["Pine", "Pine", "Oak"]) {
      const r = await host.inject({ method: "GET", url: "/tree/" + name });
      values.push(r.json().label);
    }
    const { Item } = await client.send(
      new GetItemCommand({ TableName, Key: { path: { S: "/tree/Pine" } } }),
    );
    console.log(
      values.join(", ") +
        (Item?.data?.S.includes("Pine1") ? ", stored" : ", no item"),
    );
  } finally {
    await host.close();
    client.destroy();
    local.close();
  }
}
main().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
