"""In-process, loopback-only protocol counterparts for runtime client examples."""

import base64
import hashlib
import http.server
import io
import json
import socketserver
import struct
import tarfile
import threading
from contextlib import contextmanager

from checks import yes


@contextmanager
def listener(handler, kind=http.server.ThreadingHTTPServer):
    with kind(("127.0.0.1", 0), handler) as server:
        th = threading.Thread(target=server.serve_forever, args=(0.05,), daemon=True)
        th.start()
        try:
            yield server.server_address[1]
        finally:
            server.shutdown()
            th.join()


class HTTP(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, data, mime="text/plain"):
        self.send_response(200)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def object_store(t, bun):
    saved = {}

    class S3(HTTP):
        def do_PUT(self):
            saved[self.path] = self.rfile.read(
                int(self.headers.get("Content-Length", 0))
            )
            self.send(b"")

        def do_GET(self):
            self.send(saved.get(self.path, b""))

    with listener(S3) as port:
        t.file(
            "client.mjs",
            f"""
   const client=new Bun.S3Client({{endpoint:"http://127.0.0.1:{port}",
     region:"us-east-1",bucket:"demo",accessKeyId:"example",secretAccessKey:"fixture"}});
   const f=client.file("sample.txt");
   await f.write("hello");
   console.log(await f.text());
  """,
        )
        output = t.run(bun, "client.mjs", timeout=10)
        return yes(saved.get("/demo/sample.txt") == b"hello") + ":" + output


def redis(t, bun):
    saved = {}

    class Redis(socketserver.StreamRequestHandler):
        def handle(self):
            self.connection.settimeout(4)
            while line := self.rfile.readline():
                if not line.startswith(b"*"):
                    break
                args = []
                for _ in range(int(line[1:])):
                    n = int(self.rfile.readline()[1:])
                    args.append(self.rfile.read(n))
                    self.rfile.read(2)
                cmd = args[0].upper()
                if cmd == b"SET":
                    saved[args[1]] = args[2]
                    out = b"+OK\r\n"
                elif cmd == b"GET":
                    data = saved[args[1]]
                    out = b"$%d\r\n" % len(data) + data + b"\r\n"
                elif cmd == b"PING":
                    out = b"+PONG\r\n"
                elif cmd == b"CLIENT":
                    out = b"+OK\r\n"
                elif cmd == b"HELLO":
                    out = b"%2\r\n+server\r\n+redis\r\n+proto\r\n:3\r\n"
                else:
                    break
                self.wfile.write(out)

    with listener(Redis, socketserver.ThreadingTCPServer) as port:
        t.file(
            "client.mjs",
            f"""
   const client=new Bun.RedisClient("redis://127.0.0.1:{port}",{{autoReconnect:false}});
   await client.set("question","answer");
   console.log(await client.get("question"));client.close()
  """,
        )
        output = t.run(bun, "client.mjs", timeout=8)
        return yes(saved.get(b"question") == b"answer") + ":" + output


def resolve(t, deno):
    questions = []

    class DNS(socketserver.BaseRequestHandler):
        def handle(self):
            request, sock = self.request
            name = b"\x05plant\x04test\x00\x00\x01\x00\x01"
            if request[12 : 12 + len(name)].lower() != name:
                return
            questions.append(True)
            header = request[:2] + struct.pack("!5H", 0x8180, 1, 1, 0, 0)
            reply = (
                b"\xc0\x0c" + struct.pack("!2HIH", 1, 1, 30, 4) + bytes([192, 0, 2, 42])
            )
            sock.sendto(
                header + request[12 : 12 + len(name)] + reply, self.client_address
            )

    with listener(DNS, socketserver.UDPServer) as port:
        t.file(
            "client.mjs",
            f'console.log((await Deno.resolveDns("plant.test","A",{{nameServer:{{ipAddr:"127.0.0.1",port:{port}}}}}))[0])',
        )
        return (
            t.run(
                deno,
                "run",
                "--no-config",
                "--no-prompt",
                f"--allow-net=127.0.0.1:{port}",
                "client.mjs",
                timeout=7,
            )
            + ":"
            + yes(questions)
        )


def audit(t, deno):
    # Install one in-memory fixture package from a private registry, then use
    # the actual audit client against an empty local advisory feed.
    package = {"name": "sample-install", "version": "1.0.0", "main": "index.js"}
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as archive:
        for file, raw in [
            ("package/package.json", json.dumps(package).encode()),
            ("package/index.js", b"module.exports = 42;"),
        ]:
            meta = tarfile.TarInfo(file)
            meta.size = len(raw)
            archive.addfile(meta, io.BytesIO(raw))
    content = buffer.getvalue()
    submitted = []

    class Registry(HTTP):
        def do_GET(self):
            if self.path == "/sample-install":
                dist = {
                    "integrity": "sha512-"
                    + base64.b64encode(hashlib.sha512(content).digest()).decode(),
                    "tarball": f"http://127.0.0.1:{self.server.server_port}/sample.tgz",
                }
                meta = {
                    "name": package["name"],
                    "dist-tags": {"latest": "1.0.0"},
                    "versions": {"1.0.0": {**package, "dist": dist}},
                }
                self.send(json.dumps(meta).encode(), "application/json")
            elif self.path == "/sample.tgz":
                self.send(content, "application/octet-stream")
            else:
                self.send_error(404)

        def do_POST(self):
            if self.path != "/-/npm/v1/security/advisories/bulk":
                self.send_error(404)
                return
            submitted.append(
                json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            )
            self.send(b"{}", "application/json")

    with listener(Registry) as port:
        registry = f"http://127.0.0.1:{port}/"
        env = {"NPM_CONFIG_REGISTRY": registry, "npm_config_registry": registry}
        t.file(".npmrc", "registry=" + registry + "\n")
        t.file("deno.json", {"imports": {"sample-install": "npm:sample-install@1.0.0"}})
        t.run(deno, "install", env=env)
        text = t.run(deno, "audit", env=env)
        return (
            yes({"sample-install": ["1.0.0"]} in submitted)
            + ":"
            + yes("No known vulnerabilities found" in text)
        )
