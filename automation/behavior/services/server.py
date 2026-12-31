"""Each suite starts two independent instances of each application on ephemeral loopback ports."""

from pathlib import Path
import contextlib
import gzip
import http.client
import json
import os
import selectors
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
OUT = Path(os.environ["CHECKS_OUT"]).resolve()
BIN = Path(os.environ.get("TOOLS", ".")).resolve()
NODE = shutil.which("node")
VERSIONS = {
    "go-net-http": "Go 1.26.12",
    "gin": "1.13.0 · Go 1.26.12",
    "actix-web": "4.25.2",
    "axum": "0.8.9",
}


def write(trials):
    if len(trials) != 2:
        raise ValueError("expected two runs")
    left, right = trials
    if set(left) != set(right):
        raise ValueError("different features across trials")
    rows = []
    for key, (version, scenario, expected, actual) in left.items():
        if right[key][:3] != (version, scenario, expected):
            raise ValueError("different checks across trials")
        vals = [actual, right[key][3]]
        if vals != [expected, expected]:
            print("Observed:", key, vals, "expected", expected)
        rows.append(
            dict(
                id=key[0],
                track=key[1],
                name=key[2],
                version=version,
                scenario=scenario,
                expected=expected,
                actual=vals,
            )
        )
    print(len(rows), "checks,", sum(x["actual"] == 2 * [x["expected"]] for x in rows), "matched twice")
    OUT.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n")


def record(t, id, version, track="server"):
    def add(name, scenario, expected, actual):
        key = (id, track, name)
        if key in t:
            raise ValueError("duplicate " + str(key))
        try:
            v = actual() if callable(actual) else actual
        except Exception as e:
            v = type(e).__name__
        t[key] = (version, scenario, str(expected), str(v)[:110] or "empty")

    return add


@contextlib.contextmanager
def serving(id, d):
    (d / "files").mkdir()
    (d / "files/tree.txt").write_text("Cedar")
    if id in ("gin", "go-net-http"):
        cmd = [BIN / "records-go", id]
    elif id in ("axum", "actix-web"):
        cmd = [BIN / "records-rust", id]
    else:
        cmd = [
            *([BIN / "bun", "run", "--no-install"] if id == "elysia" else [NODE]),
            ROOT / "js" / (id + ".mjs"),
        ]
    env = {
        "HOME": str(d),
        "TMPDIR": str(d),
        "PATH": os.defpath,
        "TZ": "UTC",
        "BUN_DISABLE_TELEMETRY": "1",
        "LANG": "C",
        "NO_COLOR": "1",
    }
    env.update(
        OTEL_METRICS_EXPORTER="none",
        OTEL_LOGS_EXPORTER="none",
        OTEL_TRACES_EXPORTER="none",
        OTEL_NODE_RESOURCE_DETECTORS="none",
    )
    if id == "express":
        env["DEBUG"] = "express:application"
    with (d / "diagnostic.log").open("wb") as log:
        p = subprocess.Popen(
            cmd, cwd=d, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=log
        )
        try:
            with selectors.DefaultSelector() as s:
                s.register(p.stdout, selectors.EVENT_READ)
                if not s.select(timeout=18):
                    raise TimeoutError("application startup " + id)
                line = p.stdout.readline()
            if not line:
                raise RuntimeError("no port: " + id)
            info = json.loads(line)
            if not 0 < int(info["port"]) < 65536:
                raise ValueError("port")
            yield info
        except Exception:
            print((d / "diagnostic.log").read_text(errors="replace")[-1450:], file=sys.stderr)
            raise
        finally:
            if p.poll() is None:
                p.terminate()
            try:
                p.wait(timeout=3)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait()


class Response:
    def __init__(self, raw):
        self.n = raw.status
        self.h = raw.headers
        data = raw.read(65536)
        if self.h.get("Content-Encoding") == "gzip":
            data = gzip.decompress(data)
        self.body = data.decode(errors="replace")

    def header(self, key):
        return self.h.get(key, "missing")

    def cookies(self):
        return "; ".join(i.split(";")[0] for i in self.h.get_all("Set-Cookie", []))

    def status(self):
        return str(self.n) + " " + self.body


TYPES = {
    "fastify": (
        """import Fastify from 'fastify'
Fastify().get<{Params:{n:string}}>('/unit/:n', async req => {
 const value: CHECK = req.params.n
 return value
})""",
        "Check the declared Fastify path parameter as a string, then require an incompatible number.",
    ),
    "hono": (
        """import { Hono } from 'hono'
new Hono().get('/unit/:n', c => {
 const value: CHECK = c.req.param('n')
 return c.text(String(value))
})""",
        "Check Hono’s inferred type for a named path parameter against string and number assignments.",
    ),
    "elysia": (
        """import { Elysia, t } from 'elysia'
new Elysia().post('/unit', ({body}) => {
 const value: CHECK = body.n
 return value
},{body:t.Object({n:t.String()})})""",
        "Check Elysia’s inferred type for a string-valued body field against string and number assignments.",
    ),
}


def tls(id, d):
    import socket
    import ssl
    import time

    openssl = shutil.which("openssl")
    subprocess.run(
        [
            openssl,
            "req",
            "-x509",
            "-newkey",
            "rsa:2048",
            "-nodes",
            "-days",
            "1",
            "-subj",
            "/CN=127.0.0.1",
            "-addext",
            "subjectAltName=IP:127.0.0.1",
            "-keyout",
            "key.pem",
            "-out",
            "cert.pem",
        ],
        cwd=d,
        check=True,
        capture_output=True,
        timeout=12,
    )
    ctx = ssl.create_default_context(cafile=str(d / "cert.pem"))
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    cmd = (
        [NODE, ROOT / "js" / "tls.mjs"]
        if id == "fastify"
        else [BIN / ("records-rust" if id == "actix-web" else "records-go"), id]
    )
    p = subprocess.Popen(
        cmd + ["--tls", str(port)],
        cwd=d,
        env={"HOME": str(d), "PATH": os.defpath},
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )
    try:
        for _ in range(100):
            if p.poll() is not None:
                return "listener exit " + str(p.returncode)
            h = http.client.HTTPSConnection("127.0.0.1", port, timeout=2, context=ctx)
            try:
                h.request("GET", "/tls")
                return Response(h.getresponse()).status()
            except ConnectionRefusedError:
                time.sleep(0.03)
            finally:
                h.close()
        return "startup timeout"
    finally:
        if p.poll() is None:
            p.terminate()
        try:
            p.wait(timeout=3)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait()


def diagnostics(d):
    # Build a single-file example in a scratch copy of the locked package.
    pkg = d / "diagnostic"
    shutil.copytree(ROOT / "native", pkg, ignore=shutil.ignore_patterns("target"))
    result = []
    for code in ("async fn", "fn"):
        (pkg / "src/main.rs").write_text(
            "#[axum::debug_handler]\n"
            + code
            + ' sample() -> String {String::from("hello")}\nfn main(){}\n'
        )
        r = subprocess.run(
            ["cargo", "check", "--quiet", "--locked", "--offline"],
            cwd=pkg,
            capture_output=True,
            text=True,
            timeout=100,
        )
        result.append(
            "accepted"
            if not r.returncode
            else "async diagnostic"
            if ("must be `async fn`" in r.stderr or "is not a future" in r.stderr)
            and "debug_handler" in r.stderr
            else "compile failure"
        )
    return ", ".join(result)


def extra_checks(id, d, c):
    if id in ("gin", "actix-web", "fastify"):
        c(
            "TLS server",
            "Start an HTTPS listener with a temporary certificate and verify a local request using that certificate.",
            "200 Cedar",
            lambda: tls(id, d),
        )
    if id == "axum":
        c(
            "Handler diagnostics",
            "Compile an async handler with debug_handler, then remove async and inspect the compiler diagnostic.",
            "accepted, async diagnostic",
            lambda: diagnostics(d),
        )
    if id not in TYPES:
        return
    (d / "node_modules").symlink_to(ROOT / "node_modules", target_is_directory=True)
    env = {
        "HOME": str(d),
        "TMPDIR": str(d),
        "PATH": str(Path(NODE).parent) + os.pathsep + os.defpath,
        "TZ": "UTC",
        "BUN_DISABLE_TELEMETRY": "1",
        "LANG": "C",
        "NO_COLOR": "1",
    }

    def types():
        outputs = []
        for target in ("string", "number"):
            (d / "verify.ts").write_text(TYPES[id][0].replace("CHECK", target))
            proc = subprocess.run(
                [
                    NODE,
                    ROOT / "node_modules/typescript/bin/tsc",
                    "--noEmit",
                    "--skipLibCheck",
                    "--strict",
                    "--target",
                    "es2022",
                    "--module",
                    "nodenext",
                    "--types",
                    "node,bun",
                    "verify.ts",
                ],
                cwd=d,
                env=env,
                capture_output=True,
                text=True,
                timeout=30,
            )
            outputs.append(
                "accepted"
                if proc.returncode == 0
                else "rejected type"
                if "TS2322" in proc.stdout
                else "compiler failure " + proc.stdout[:60]
            )
        return ", ".join(outputs)

    c("TypeScript definitions", TYPES[id][1], "accepted, rejected type", types)
    if id == "elysia":

        def compile_service():
            f = d / "single.mjs"
            f.write_text("""import {Elysia} from 'elysia'
const app=new Elysia().get('/unit/:n',({params})=>'tree-'+params.n)
console.log(await(await app.handle(new Request('http://127.0.0.1/unit/42'))).text())""")
            p = subprocess.run(
                [BIN / "bun", "build", "--compile", "--no-install", f, "--outfile", d / "run"],
                env=env,
                cwd=d,
                capture_output=True,
                text=True,
                timeout=35,
            )
            if p.returncode:
                return "build exit " + str(p.returncode)
            f.unlink()
            (d / "node_modules").unlink()
            return subprocess.check_output([d / "run"], env=env, cwd=d, text=True, timeout=10).strip()

        c(
            "Standalone binary",
            "Compile an Elysia service with Bun, remove its source and package link, then dispatch a local request through the executable.",
            "tree-42",
            compile_service,
        )


def probe(id, t):
    with tempfile.TemporaryDirectory(prefix="service-") as dn:
        d = Path(dn)
        with serving(id, d) as info:
            port = info["port"]
            ver = VERSIONS.get(id)
            if not ver:
                ver = json.loads((ROOT / "node_modules" / id / "package.json").read_text())["version"]
                ver += " · " + (
                    "Bun 1.5.0"
                    if id == "elysia"
                    else "Node " + subprocess.check_output([NODE, "-v"], text=True).strip()
                )
            c = record(t, id, ver)
            for extra in info.get("extras") or []:
                c(*extra)
            extra_checks(id, d, c)

            def request(path, method="GET", body=None, headers=None):
                h = http.client.HTTPConnection("127.0.0.1", port, timeout=4)
                try:
                    h.request(method, "/" + path, body, headers or {})
                    return Response(h.getresponse())
                finally:
                    h.close()

            def post(p, v, m="application/x-www-form-urlencoded", **h):
                return request(p, "POST", v, {"Content-Type": m, **h})

            def upload():
                r = post(
                    "multi",
                    '--sample42\r\nContent-Disposition: form-data; name="sample"; filename="tree.txt"\r\nContent-Type: text/plain\r\n\r\nCedar\r\n--sample42--\r\n',
                    "multipart/form-data; boundary=sample42",
                )
                return r.body

            def cookie(p):
                return request(p, headers={"Cookie": request(p).cookies()}).body

            def status(p):
                return request(p).n

            def mime(p, token):
                r = request(p, headers={"Accept": ("text/event-stream" if p == "events" else "*/*")})
                return str(r.header("Content-Type").split(";")[0]) + " " + str(token in r.body)

            def redir():
                r = request("redirect")
                return str(r.n) + " " + r.header("Location")

            def gz():
                r = request("compress", headers={"Accept-Encoding": "gzip"})
                return r.header("Content-Encoding") + " " + str(r.body == "tree" * 512)

            def head():
                r = request("head", "HEAD")
                return " ".join([str(r.n), r.header("X-Head"), str(len(r.body))])

            def size():
                def one(s):
                    return post("limit", json.dumps(s), "application/json").n

                return f"{one('a')} {one('abcde')}"

            def auth():
                return (
                    f"{status('auth')} "
                    + request("auth", headers={"Authorization": "Basic bGVhZjpkZW1v"}).body
                )

            def ws():
                return subprocess.check_output(
                    [NODE, ROOT / "js" / "ws.mjs", str(port)], cwd=d, timeout=7, text=True
                ).strip()

            def download():
                r = request("download")
                v = r.header("Content-Disposition")
                return ("attachment " if "attachment" in v and "tree.txt" in v else "unknown ") + r.body

            def route():
                return request("param/Pine").body

            def preflight():
                r = request(
                    "method",
                    "OPTIONS",
                    headers={"Origin": "https://site.example", "Access-Control-Request-Method": "POST"},
                )
                return str(200 <= r.n < 300 and "POST" in r.header("Access-Control-Allow-Methods"))

            if id not in ("express", "fastify", "hono"):
                c("Route parameters", "Read Pine from a named path segment.", "Pine", route)
                c(
                    "Query decoding",
                    "Decode a plus sign and a space from the URL query.",
                    "Pine+ Cone",
                    lambda: request("query?name=Pine%2B+Cone").body,
                )
                c(
                    "Custom status codes",
                    "Return a 202 Accepted status from a route.",
                    202,
                    lambda: status("status"),
                )
                if id != "go-net-http":
                    c(
                        "JSON request binding",
                        "Read the name property of an incoming JSON object.",
                        "Cedar",
                        lambda: post("json", '{"name":"Cedar"}', "application/json").body,
                    )
                    if id != "elysia":
                        c(
                            "JSON response helper",
                            "Check the JSON media type and serialized name property.",
                            "application/json True",
                            lambda: mime("object", '"name":"Cedar"'),
                        )
            if id != "go-net-http":
                c(
                    "Route groups",
                    "Dispatch a route mounted under a shared group prefix.",
                    "green",
                    lambda: request("group/leaf").body,
                )
            c(
                "Method routing",
                "Send a POST to its registered handler.",
                "posted",
                lambda: post("method", "").body,
            )
            c(
                "URL-encoded forms",
                "Decode a percent-encoded plus sign inside a form field.",
                "Pine+Cone",
                lambda: post("form", "name=Pine%2BCone").body,
            )
            c(
                "Multipart form parsing",
                "Read the contents of a single uploaded text file from a multipart body.",
                "Cedar",
                upload,
            )
            c(
                "Redirects",
                "Inspect the redirect status and relative Location without following it.",
                ("307" if id in ("actix-web", "axum") else "302") + " /dest",
                redir,
            )
            c(
                "Request headers",
                "Read the incoming X-Plant header.",
                "Pine",
                lambda: request("input", headers={"X-Plant": "Pine"}).body,
            )
            c(
                "Response headers",
                "Return an application-defined X-Tree header.",
                "Cedar",
                lambda: request("output").header("X-Tree"),
            )
            c(
                "Request cookies",
                "Read the plant cookie from a request.",
                "Cedar",
                lambda: request("cookie", headers={"Cookie": "plant=Cedar"}).body,
            )
            if id != "fastify":
                c(
                    "Cookie writing",
                    "Set a plant cookie and inspect the Set-Cookie field.",
                    "plant=Cedar",
                    lambda: request("set").cookies(),
                )
            if id not in ("fastify", "elysia"):
                c(
                    "Raw request body",
                    "Read a non-JSON request body without interpreting the bytes.",
                    "pine=42",
                    lambda: post("raw", "pine=42", "application/octet-stream").body,
                )
            if id not in ("hono", "elysia"):
                c(
                    "HEAD requests",
                    "Check the status, identifying header and body length of a HEAD response.",
                    "200 yes 0",
                    head,
                )
            if id != "hono":
                c(
                    "Static file serving",
                    "Serve a known file from a temporary static directory.",
                    "Cedar",
                    lambda: request("files/tree.txt").body,
                )
            if id not in ("actix-web", "go-net-http"):
                c(
                    "HTML responses",
                    "Verify the HTML media type and the rendered element.",
                    "text/html True",
                    lambda: mime("html", "<b>Cedar</b>"),
                )
            if id not in ("fastify", "elysia", "go-net-http"):
                c(
                    "Request middleware",
                    "Run middleware before the handler and observe its marker.",
                    "Cedar",
                    lambda: request("middleware").body,
                )
            if id not in ("elysia", "gin"):
                c(
                    "Body size limits",
                    "Compare a small JSON string with one over the four-byte limit.",
                    "200 413",
                    size,
                )
            if id not in ("express",):
                c(
                    "Streaming responses",
                    "Read two body writes in order from a streaming handler.",
                    "pinetree",
                    lambda: request("stream").body,
                )
            if id not in ("express", "go-net-http", "actix-web"):
                c(
                    "Server-sent events",
                    "Read a finite event stream and check its data field.",
                    "text/event-stream True",
                    lambda: mime("events", "Cedar"),
                )
            if id not in ("go-net-http", "elysia"):
                c(
                    "Response compression",
                    "Request gzip, decompress the response and compare all 2,048 bytes.",
                    "gzip True",
                    gz,
                )
            if id in ("gin", "actix-web", "axum", "elysia"):
                c(
                    "Cross-origin requests",
                    "Send an allowed browser origin to the configured local endpoint.",
                    "https://site.example",
                    lambda: request("group/leaf", headers={"Origin": "https://site.example"}).header(
                        "Access-Control-Allow-Origin"
                    ),
                )
            if id == "actix-web":
                c(
                    "CORS preflight",
                    "Request a POST preflight and inspect the allowed methods.",
                    "True",
                    preflight,
                )
            if id in ("gin", "fastify", "hono", "actix-web", "axum"):
                c(
                    "Custom 404 handler",
                    "Resolve an unknown address with the configured fallback message.",
                    "404 lost",
                    lambda: request("lost").status(),
                )
            if id in ("express", "fastify", "hono", "elysia", "actix-web"):
                c(
                    "Custom error handler",
                    "Trigger the application error handler and read its replacement response.",
                    "418 handled",
                    lambda: request("error").status(),
                )
            if id in ("hono", "axum", "go-net-http"):
                c(
                    "Request timeouts",
                    "Limit a stalled local handler with the request timeout helper.",
                    {"hono": 504, "axum": 408, "go-net-http": 503}[id],
                    lambda: status("timeout"),
                )
            if id in ("gin", "hono", "actix-web", "go-net-http"):
                c(
                    "Basic authentication",
                    "Compare a request without a credential with a known synthetic Basic credential.",
                    "401 leaf",
                    auth,
                )
            if id in ("actix-web", "elysia"):
                c(
                    "Bearer token extraction",
                    "Read a synthetic bearer value from the Authorization header.",
                    "sample",
                    lambda: request("bearer", headers={"Authorization": "Bearer sample"}).body,
                )
            if id in ("fastify", "elysia", "hono", "actix-web", "axum"):
                c(
                    "WebSocket upgrade",
                    "Exchange one text message through a loopback WebSocket and read the uppercase reply.",
                    "CEDAR",
                    ws,
                )
            if id in ("express", "fastify", "elysia", "hono", "axum"):
                c(
                    "Wildcard routes",
                    "Match a path with two trailing segments using a wildcard.",
                    "matched",
                    lambda: request("wild/green/leaf").body,
                )
            if id in ("gin", "express", "fastify"):
                c(
                    "Proxy headers",
                    "Configure a trusted loopback proxy and read the forwarded client address.",
                    "192.0.2.19",
                    lambda: request("proxy", headers={"X-Forwarded-For": "192.0.2.19"}).body,
                )
                c(
                    "File downloads",
                    "Check the attachment filename and downloaded bytes.",
                    "attachment Cedar",
                    download,
                )
            if id in ("express", "axum", "hono", "elysia"):
                c(
                    "Signed cookies",
                    "Write a signed cookie and verify its value on a second request.",
                    "Cedar",
                    lambda: cookie("signed"),
                )
            if id in ("gin", "fastify", "actix-web"):
                c(
                    "Session management",
                    "Store a session value and fetch it with the issued session cookie.",
                    "Cedar",
                    lambda: cookie("session"),
                )
            if id in ("express", "actix-web"):
                c(
                    "Cookie sessions",
                    "Send back the client-side session cookie to recover a stored value.",
                    "Cedar",
                    lambda: cookie("session" if id == "express" else "cookiesession"),
                )
            if id in ("gin", "axum"):
                c(
                    "Method fallback",
                    "Try GET on a POST-only route and inspect the custom method fallback.",
                    "405 method",
                    lambda: request("method").status(),
                )
            if id in ("actix-web", "axum", "elysia"):
                c(
                    "Shared state",
                    "Read the same application value from two handlers.",
                    "Cedar Cedar",
                    lambda: request("state").body + " " + request("state2").body,
                )
            if id in ("hono", "fastify"):
                c(
                    "Request IDs",
                    "Compare two generated identifiers on separate requests.",
                    "True",
                    lambda: len(set([request("id").body, request("id").body]) - {""}) == 2,
                )
            if id in ("hono", "elysia", "fastify", "express"):
                c(
                    "Schema validation" if id in ("hono", "express") else "Request validation",
                    "Validate an integer in JSON, then submit a string for the same field.",
                    "200 " + ("422" if id == "elysia" else "400"),
                    lambda: " ".join(
                        str(post("validate", s, "application/json").n)
                        for s in ['{"n":4}', '{"n":"oops"}']
                    ),
                )
            if id in ("hono", "elysia"):
                c(
                    "GraphQL integration",
                    "Run a local GraphQL query that resolves a field from a schema.",
                    "Cedar",
                    lambda: json.loads(
                        post("graphql", '{"query":"{ plant }"}', "application/json").body
                    )["data"]["plant"],
                )
                c(
                    "JWT integration",
                    "Issue a local sample token and read its claim after verification.",
                    "Cedar",
                    lambda: request(
                        "token", headers={"Authorization": "Bearer " + request("issue").body}
                    ).body,
                )
            if id in ("hono", "go-net-http"):
                c(
                    "CSRF protection",
                    "Compare form submissions marked same-origin and cross-site.",
                    "200 403",
                    lambda: " ".join(
                        str(post("csrf", "a=b", **{"Sec-Fetch-Site": s}).n)
                        for s in ("same-origin", "cross-site")
                    ),
                )
            if id in ("go-net-http", "express"):
                c(
                    "Range requests",
                    "Read the requested byte range from a ten-byte resource.",
                    "206 234",
                    lambda: request("bytes", headers={"Range": "bytes=2-4"}).status(),
                )
            if id in ("go-net-http", "express", "hono"):
                c(
                    "Cache validators" if id == "hono" else "Conditional GET",
                    "Replay the returned ETag in If-None-Match.",
                    "304",
                    lambda: request(
                        "bytes", headers={"If-None-Match": request("bytes").header("ETag")}
                    ).n,
                )
            if id == "go-net-http":
                c(
                    "Content type detection",
                    "Detect the media type of an HTML byte prefix.",
                    "text/html",
                    lambda: request("detect").body.split(";")[0],
                )
            if id == "gin":
                for token, body in [
                    ("XML", "<item><name>Cedar</name></item>"),
                    ("YAML", "name: Cedar"),
                ]:
                    c(
                        token + " request binding",
                        "Bind a name field from " + token + " into a Go struct.",
                        "Cedar",
                        lambda: post(token.lower(), body, "application/" + token.lower()).body,
                    )
                c(
                    "Panic recovery",
                    "Raise a test panic, then use a different route on the same server.",
                    "500 Pine",
                    lambda: str(status("panic")) + " " + route(),
                )
            if id == "actix-web":
                c(
                    "Path normalization",
                    "Match a registered route after trimming its trailing slash.",
                    "green",
                    lambda: request("group/leaf/").body,
                )
            if id == "axum":
                c(
                    "Error handling",
                    "Map a failed Tower service to an explicit response.",
                    "502 mapped",
                    lambda: request("failure").status(),
                )
            if id == "express":
                c(
                    "Async error handling",
                    "Throw inside an async handler after an await and catch it in error middleware.",
                    "409 async",
                    lambda: request("async").status(),
                )
                c(
                    "Text request bodies",
                    "Decode a plain text request through express.text.",
                    "Pine",
                    lambda: post("text", "Pine", "text/plain").body,
                )
                c(
                    "Debug logging",
                    "Capture the application debug namespace during startup.",
                    "True",
                    lambda: "express:application" in (d / "diagnostic.log").read_text(),
                )
                c(
                    "Content negotiation",
                    "Select a response using Accept: text/plain.",
                    "plain",
                    lambda: request("format", headers={"Accept": "text/plain"}).body,
                )
                c(
                    "Content type detection",
                    "Match the media type of a posted text body.",
                    "text/plain",
                    lambda: post("detect", "test", "text/plain").body,
                )
                c(
                    "Link headers",
                    "Return the next page as a Link header.",
                    '</page2>; rel="next"',
                    lambda: request("links").header("Link"),
                )
                c(
                    "Rate limiting",
                    "Allow one local request and return 429 for the next.",
                    "200 429",
                    lambda: f"{status('rate')} {status('rate')}",
                )
                c(
                    "Router middleware",
                    "Attach a value to a mounted router before dispatch.",
                    "branch",
                    lambda: request("group/middleware").body,
                )
            if id == "fastify":
                c(
                    "Response serialization",
                    "Apply a schema that retains name and removes the extra field.",
                    '{"name":"Cedar"}',
                    lambda: request("shape").body,
                )
                c(
                    "Server decorators",
                    "Call a method attached to the server.",
                    "Cedar",
                    lambda: request("decorate").body,
                )
                c(
                    "Route versioning",
                    "Select major version 2 through Accept-Version.",
                    "two",
                    lambda: request("version", headers={"Accept-Version": "2.x"}).body,
                )
                c(
                    "Content type parsers",
                    "Parse a custom request media type.",
                    "CEDAR",
                    lambda: post("custom", "Cedar", "text/plant").body,
                )
                c(
                    "Per-route hooks",
                    "Run a preHandler callback on just one route.",
                    "before",
                    lambda: request("hook").body,
                )
                c(
                    "Error handling",
                    "Customize the response for a schema validation error.",
                    "invalid",
                    lambda: post("validate", "{}", "application/json").body,
                )
            if id in ("fastify", "elysia"):
                c(
                    "Lifecycle hooks",
                    "Read changes made by two successive request hooks.",
                    "ab",
                    lambda: request("life").body,
                )
                c(
                    "Plugins",
                    "Call a route registered by a plugin.",
                    "plugin",
                    lambda: request("plugin").body,
                )
                c(
                    "OpenAPI generation",
                    "Locate the GET operation for a test route in the generated OpenAPI document.",
                    "True",
                    lambda: "get" in json.loads(request("spec").body)["paths"]["/plugin"],
                )
            if id == "elysia":
                c(
                    "Request body access",
                    "Read a parsed text/plain body through the handler context.",
                    "Cedar",
                    lambda: post("text", "Cedar", "text/plain").body,
                )
            if id == "hono":
                c(
                    "Node deployment adapter",
                    "Serve a response through @hono/node-server on loopback.",
                    "node",
                    lambda: request("node").body,
                )
                c(
                    "Content Security Policy",
                    "Inspect the configured default source in the policy header.",
                    "True",
                    lambda: "default-src 'self'" in request("policy").header("Content-Security-Policy"),
                )
                c(
                    "Bearer authentication",
                    "Apply bearer authentication with a local demonstration token.",
                    "401 allowed",
                    lambda: str(status("bearer"))
                    + " "
                    + request("bearer", headers={"Authorization": "Bearer sample"}).body,
                )
            print(id, sum(k[0] == id for k in t), "checks", flush=True)


if __name__ == "__main__":
    trials = []
    for _ in range(2):
        t = {}
        for id in sys.argv[1:]:
            probe(id, t)
        trials.append(t)
    write(trials)
