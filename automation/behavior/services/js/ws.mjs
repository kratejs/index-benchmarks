const port = Number(process.argv[2]);
if (!Number.isInteger(port) || port < 1 || port > 65535)
  throw Error("invalid port");
const ws = new WebSocket("ws://127.0.0.1:" + port + "/ws");
const deadline = setTimeout(() => process.exit(2), 4000);
ws.onopen = () => ws.send("cedar");
ws.onmessage = (event) => {
  console.log(event.data);
  ws.close();
  clearTimeout(deadline);
};
ws.onerror = () => process.exit(3);
