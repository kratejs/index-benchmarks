const url = new URL(process.argv[2]);
if (url.protocol !== "ws:" || url.hostname !== "127.0.0.1")
  throw new Error("Local process required");
const sock = new WebSocket(url);
const timer = setTimeout(() => process.exit(2), 4500);
sock.onopen = () =>
  sock.send(
    JSON.stringify({
      id: 1,
      method: "Runtime.evaluate",
      params: { expression: "6*7", returnByValue: true },
    }),
  );
sock.onmessage = (event) => {
  const data = JSON.parse(event.data);
  if (data.id === 1) {
    clearTimeout(timer);
    console.log(data.result?.result?.value);
    sock.close();
  }
};
