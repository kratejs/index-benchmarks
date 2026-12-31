// Keep Node subprocesses on numeric loopback. Internal Node IPC uses local pipes.
const net = require("node:net");
const connect = net.Socket.prototype.connect;
net.Socket.prototype.connect = function (...args) {
  const opts = Array.isArray(args[0]) ? args[0][0] : args[0];
  if (opts && typeof opts === "object") {
    if (opts.port && !["127.0.0.1", "::1"].includes(opts.host))
      throw new Error("Only loopback allowed");
  } else if (!["127.0.0.1", "::1"].includes(args[1])) {
    throw new Error("Only loopback allowed");
  }
  return connect.apply(this, args);
};
