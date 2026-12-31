"""Exercise the actual dev servers on loopback and distinguish HMR from a document reload."""

from contextlib import contextmanager
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
import json
import os
import signal
import sys
import socket
import subprocess
import time
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "comparisons" / "web"))
import adapter

HOST = "127.0.0.1"
TOOLS = [
    "remix",
    "next-js",
    "astro",
    "react-router",
    "solidstart",
    "qwik-city",
    "tanstack-start",
    "krate",
    "angular",
    "gatsby",
    "fresh",
]
PROXY = {"krate", "angular", "gatsby"}
STYLE = {"astro", "react-router", "solidstart", "qwik-city", "tanstack-start", "krate", "fresh"}


class Inventory(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.end_headers()
        self.wfile.write(("count=" + self.path.split("/")[-1]).encode())

    def log_message(self, *args):
        pass


@contextmanager
def inventory():
    with ThreadingHTTPServer((HOST, 0), Inventory) as httpd:
        worker = Thread(target=httpd.serve_forever, daemon=True)
        worker.start()
        try:
            yield f"http://{HOST}:{httpd.server_port}"
        finally:
            httpd.shutdown()
            worker.join(5)


def free_port():
    with socket.socket() as s:
        s.bind((HOST, 0))
        return s.getsockname()[1]


def setup(app, key, backend):
    root = app.root
    if key == "remix":
        for n in ("remix.mjs", "server.mjs"):
            (root / n).write_bytes((HERE / "development" / n).read_bytes())
        app.env["NODE_ENV"] = "development"
    if key == "angular":
        config = json.loads((root / "angular.json").read_text())
        config["cli"]["cache"] = {"enabled": True, "environment": "all"}
        before, template = app.template.split("template:`", 1)
        body, after = template.split("`", 1)
        app.entry.write_text(before + "templateUrl:'./catalogue.html'" + after)
        app.entry = root / "src/catalogue.html"
        app.template = body.replace("#field (input)", '#field [value]="query()" (input)')
        arch = config["projects"]["catalogue"]["architect"]
        arch["build"]["options"]["optimization"] = False
        arch["serve"] = {
            "builder": "@angular/build:dev-server",
            "options": {"buildTarget": "catalogue:build", "proxyConfig": "proxy.conf.json"},
        }
        (root / "angular.json").write_text(json.dumps(config))
        (root / "proxy.conf.json").write_text(json.dumps({"/inventory/**": {"target": backend}}))
    if key == "krate":
        (root / "krate.config.ts").write_text(
            "export default "
            + json.dumps(
                {
                    "devServer": {"host": HOST, "proxy": {"/inventory": backend}},
                    "site": {"url": "https://example.org"},
                }
            )
        )
    if key == "gatsby":
        (root / "gatsby-config.js").write_text(
            "module.exports={proxy:{prefix:'/inventory',url:'" + backend + "'}};"
        )
    if key == "next-js":
        (root / "next.config.mjs").write_text("export default {devIndicators:false};")
    if key == "fresh":
        app.env.pop("LD_LIBRARY_PATH", None)
        # Explicitly use the empty PostCSS config. Auto-discovery otherwise
        # looks for workspace files above this deliberately scoped fixture.
        vite = root / "vite.config.ts"
        vite.write_text(
            vite.read_text().replace("plugins:[fresh()]", "css:{postcss:{plugins:[]}},plugins:[fresh()]")
        )

    if key in STYLE:
        if key == "astro":
            app.template = app.template.replace("---\n", "---\nimport './edit.css';\n", 1)
        else:
            app.template = "import './edit.css';\n" + app.template
    app.edit(0)


def command(app, key, port):
    end = ["--host", HOST, "--port", str(port)]
    if key == "remix":
        return ["node", "remix.mjs", str(port), str(free_port())]
    if key == "fresh":
        return [*app.build[:-2], "--allow-net=127.0.0.1:" + str(port), app.build[-2], *end, "--strictPort"]
    name, mode = {
        "next-js": ("next", "dev"),
        "angular": ("ng", "serve"),
        "react-router": ("react-router", "dev"),
        "astro": ("astro", "dev"),
        "krate": ("krate", "dev"),
        "gatsby": ("gatsby", "develop"),
    }.get(key, ("vite", ""))
    if key == "next-js":
        end[0] = "--hostname"
    # Keep Astro attached to this disposable server process for reliable cleanup.
    if key == "astro":
        end.append("--ignore-lock")
    if key == "qwik-city":
        end += ["--mode", "ssr"]
    return ["node_modules/.bin/" + name, *([mode] if mode else []), *end]


@contextmanager
def server(app, key, port):
    log = app.root / "server.log"
    with log.open("wb") as f:
        p = subprocess.Popen(
            command(app, key, port),
            env=app.env,
            cwd=app.root,
            stderr=subprocess.STDOUT,
            stdout=f,
            start_new_session=True,
        )
        try:
            stop = time.monotonic() + 125
            while time.monotonic() < stop and p.poll() is None:
                try:
                    with socket.create_connection((HOST, port), timeout=1):
                        break
                except OSError:
                    time.sleep(0.2)
            else:
                raise RuntimeError("dev server unavailable")
            yield f"http://{HOST}:{port}"
        except Exception:
            print(log.read_text(errors="replace")[-1300:], file=sys.stderr)
            raise
        finally:
            try:
                os.killpg(p.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            try:
                p.wait(7)
            except subprocess.TimeoutExpired:
                os.killpg(p.pid, signal.SIGKILL)
                p.wait(5)


def trial(browser, app, key, i):
    port = free_port()
    before, after = 2 * i, 2 * i + 1

    def edit(n):
        if key in STYLE:
            (app.entry.parent / "edit.css").write_text("body{--edited:" + str(n) + ";}\n")
        else:
            app.edit(n)

    edit(before)
    values = {}

    def note(track, name, scenario, expected, observed):
        values[track, name] = dict(
            id=key,
            version=app.version,
            track=track,
            name=name,
            scenario=scenario,
            expected=expected,
            observed=observed,
        )

    with server(app, key, port) as base:
        page = browser.new_page(service_workers="block")
        page.route("**/*", lambda r: r.continue_() if r.request.url.startswith(base + "/") else r.abort())
        events = []
        page.on("response", lambda r: events.append(r.headers.get("content-type", "")))
        try:
            page.goto(base + "/", wait_until="domcontentloaded", timeout=100000)
            page.wait_for_selector("#results li", timeout=65000)
            current = (
                """n=>getComputedStyle(document.body).getPropertyValue('--edited').trim()===String(n)"""
                if key in STYLE
                else "n=>document.getElementById('results')?.dataset.round===String(n)"
            )
            page.wait_for_function(current, arg=before, timeout=30000)
            # Require the original search field to be interactive before editing.
            # Server-rendered inputs can be visible before hydration finishes.
            for attempt in range(45):
                page.fill("#query", "")
                page.fill("#query", "Product 042")
                page.wait_for_timeout(220)
                if (
                    page.locator("#results li").count() == 1
                    and page.locator("#results li").first.inner_text() == "Product 042"
                ):
                    break
            else:
                raise RuntimeError("The initial catalogue filter was never interactive")
            page.evaluate("()=>{window.originalCatalogue=true}")
            if key in PROXY:
                value = page.evaluate("n=>fetch('/inventory/'+n).then(r=>r.text())", after)
                note(
                    "tooling",
                    "Development proxy",
                    "Configure the development server to proxy the inventory route to a second loopback port. Fetch a variable order count from that route in the page.",
                    "count returned",
                    "count returned" if value == "count=" + str(after) else "wrong response",
                )
            if key == "angular":
                manifests = list((app.root / ".angular/cache").rglob("deps/_metadata.json"))
                packages = {k for m in manifests for k in json.loads(m.read_text()).get("optimized", {})}
                note(
                    "tooling",
                    "Dependency prebundling",
                    "Enable the Angular CLI cache, serve the catalogue and verify that Vite has prebundled the imports of Angular core.",
                    "core prebundled",
                    "core prebundled" if "@angular/core" in packages else "not prebundled",
                )
            if key == "gatsby":
                explorer = page.request.get(base + "/___graphql")
                response = page.request.post(base + "/___graphql", data={"query": "{site {id}}"})
                ok = (
                    explorer.ok
                    and "graphiql" in explorer.text().lower()
                    and response.ok
                    and response.json().get("data", {}).get("site", {}).get("id")
                )
                note(
                    "web",
                    "GraphQL explorer",
                    "Open the GraphiQL route and submit a site query on the local Gatsby server.",
                    "explorer and site id",
                    "explorer and site id" if ok else "missing explorer or query",
                )
            edit(after)
            page.wait_for_function(current, arg=after, timeout=35000)
            # A server can apply the style and immediately request a full
            # document reload. Check the settled page, including its identity.
            page.wait_for_timeout(1250)
            page.wait_for_function(current, arg=after, timeout=35000)
            state = page.evaluate(
                "()=>[window.originalCatalogue===true,document.querySelector('#query')?.value,document.querySelectorAll('#results li').length]"
            )
            retained = state == [True, "Product 042", 1]
            observed = (
                "updated in place"
                if retained
                else "updated after document reload"
                if not state[0]
                else "updated but the filter was lost"
            )
            if not retained:
                print("After edit", key, state, flush=True)
            if key == "krate":
                note(
                    "web",
                    "Hot update protocol",
                    "Observe an event stream and a new computed CSS value after editing the imported stylesheet without a page reload.",
                    "event stream and new style",
                    "event stream and new style"
                    if state[0] and any("text/event-stream" in s for s in events)
                    else "missing stream or reload",
                )
                note(
                    "tooling",
                    "Watch mode",
                    "Edit an imported stylesheet while the development server is running. Wait for a new computed value in the browser.",
                    "style changed",
                    "style changed",
                )
            else:
                subject = "imported stylesheet" if key in STYLE else "component template"
                if key == "angular":
                    subject = "external Angular component template (the inline bootstrap module triggered a reload in a separate local check)"
                note(
                    "tooling",
                    "Hot module updates",
                    "Filter the catalogue, edit the "
                    + subject
                    + " and observe the new value while preserving the document, entered query and one matching result.",
                    "updated in place",
                    observed,
                )
            if key == "remix":
                note(
                    "tooling",
                    "Watch mode",
                    "Save an imported component with the asset server watching, and read the new marker from the running browser.",
                    "marker updated",
                    "marker updated",
                )
            if key == "gatsby":
                note(
                    "tooling",
                    "Development server",
                    "Open the catalogue on gatsby develop, filter the list and observe a saved component edit.",
                    "rendered, filtered, updated",
                    "rendered, filtered, updated",
                )
            return values
        finally:
            page.close()


def run(browser, key, work):
    app = adapter.prepare(key, work)
    with inventory() as backend:
        setup(app, key, backend)
        first, second = [trial(browser, app, key, i) for i in (1, 2)]
    if set(first) != set(second):
        raise ValueError("Inconsistent suite")
    output = []
    for k, row in first.items():
        observations = [row.pop("observed"), second[k].pop("observed")]
        if row != second[k]:
            raise ValueError("Mismatched trials")
        output.append(dict(**row, actual=observations))
        print(key, row["name"], observations, flush=True)
    return output


def main():
    result = []
    work = Path(os.environ.get("CHECKS_WORK", "dev-fixtures")).resolve()
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        try:
            for key in sys.argv[1:] or TOOLS:
                if key not in TOOLS:
                    raise ValueError(key)
                result.extend(run(browser, key, work))
        finally:
            browser.close()
    if len(sys.argv) == 1 and len(result) != 19:
        raise ValueError("Incomplete development suite")
    Path(os.environ["CHECKS_OUT"]).write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
