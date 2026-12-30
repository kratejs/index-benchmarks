"""Loopback-only deployment and a verified concurrent SSR burst."""

from __future__ import annotations

import socket
import subprocess
import sys
import threading
import time
import urllib.request
from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from tools.collect import stop_tree
from tools.drivers.instruments import ProcessSamples
from tools.protocol import digest, loads, require, sha
from tools.study import file_hash, write

from .apps import articles, environment, release
from .http_client import personalized

HOST = "127.0.0.1"


class Static(SimpleHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def handle_one_request(self):
        # Browsers may abandon a keep-alive connection on context teardown.
        # Page errors and incomplete responses remain subject to the normal checks.
        try:
            super().handle_one_request()
        except (ConnectionResetError, BrokenPipeError):
            self.close_connection = True

    def log_message(self, *args):
        pass

    def list_directory(self, path):
        return self.send_error(404)


@contextmanager
def static_server(root, handler=Static):
    with ThreadingHTTPServer((HOST, 0), partial(handler, directory=str(root))) as server:
        thread = threading.Thread(target=server.serve_forever, args=(0.05,), daemon=True)
        thread.start()
        try:
            yield f"http://{HOST}:{server.server_port}/"
        finally:
            server.shutdown()
            thread.join()


def manifest(root, tool, dynamic, inventory=None):
    """Count runtime dependencies as well as HTML, including the Vite SSR host."""
    base = release(root, tool, dynamic)
    require(base.is_dir(), "missing deployment")
    files = {}
    boundary = base.resolve()
    for path in sorted(base.rglob("*")):
        require(path.resolve().is_relative_to(boundary), "deployment link escapes release")
        name = path.relative_to(base).as_posix()
        if path.is_file() and path.suffix != ".map" and ".next/cache/" not in name:
            files[name] = [path.stat().st_size, file_hash(path)]
    if inventory:
        write(inventory, files)
    return deployment(files, dynamic)


def corpus(config):
    """All expected deep links. Each production file must preserve its fixture bytes."""
    from hashlib import sha256

    entries = {}
    articles(entries, "public", config)
    return {
        name.removeprefix("public/"): [len(body), sha256(body).hexdigest()] for name, body in entries.items()
    }


def deployment(files, dynamic, config=None):
    """Recompute the deployment score from the per-file manifest."""
    from pathlib import PurePosixPath

    require(files and (dynamic or "index.html" in files), "missing release files")
    if config and not dynamic:
        for path, entry in corpus(config).items():
            require(files.get(path) == entry, f"incomplete or altered static page {path}")
    for name, (size, checksum) in files.items():
        path = PurePosixPath(name)
        require(
            name == str(path)
            and not path.is_absolute()
            and ".." not in path.parts
            and type(size) is int
            and size >= 0
            and sha(checksum),
            "invalid release entry",
        )
    return dict(sha256=digest(files), bytes=sum(size for size, _ in files.values()), files=len(files))


@contextmanager
def serve(root, tool, dynamic):
    base = release(root, tool, dynamic)
    if not dynamic:
        with static_server(base) as url:
            yield url, None
        return
    with socket.socket() as sock:
        sock.bind((HOST, 0))
        port = sock.getsockname()[1]
    env = dict(
        environment(base),
        PORT=str(port),
        HOST=HOST,
        HOSTNAME=HOST,
        NITRO_HOST=HOST,
        NITRO_PORT=str(port),
        NODE_ENV="production",
    )
    url = f"http://{HOST}:{port}/"
    script = {
        "nuxt": "server/index.mjs",
        "next-js": "server.js",
        "vite-react": "serve.mjs",
        "astro": "dist/server/entry.mjs",
        "react-router": "node_modules/@react-router/serve/bin.cjs",
        "sveltekit": "build/index.js",
        "krate": ".krate/server/server.mjs",
    }[tool]
    args = [script] + (["build/server/index.js"] if tool == "react-router" else [])
    with (root / "server.log").open("ab") as log:
        proc = subprocess.Popen(
            ["node", *args], cwd=base, env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT
        )
        try:
            for _ in range(200):
                require(proc.poll() is None, "server exited during startup")
                try:
                    with urllib.request.urlopen(url + "?user=71", timeout=2) as r:
                        require(personalized(r.read(), 71), "missing server-rendered user")
                        break
                except OSError:
                    time.sleep(0.05)
            else:
                raise ValueError("server did not become ready")
            yield url, proc.pid
            require(proc.poll() is None, "server exited unexpectedly")
        finally:
            if proc.poll() is None:
                stop_tree(proc)


def burst(url, pid, count):
    target = urlsplit(url)
    require(target.hostname == HOST and 1 <= count <= 1000, "invalid local load target")
    args = [
        sys.executable,
        "-I",
        "-B",
        str(Path(__file__).with_name("http_client.py")),
        str(target.port),
        str(count),
    ]
    server = ProcessSamples()
    with subprocess.Popen(
        args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE
    ) as client:
        try:
            if client.stdout.readline() != b"ready\n":
                _, error = client.communicate(timeout=5)
                raise ValueError("local clients failed to connect: " + error.decode(errors="replace")[-250:])
            server.attach(pid, existing=True)
            payload, error = client.communicate(b"send\n", timeout=95)
            server.close()
            require(client.returncode == 0, "SSR burst failed: " + error.decode(errors="replace")[-160:])
            data = loads(payload)
        finally:
            server.stop()
            if client.poll() is None:
                client.terminate()
    return dict(
        data,
        cpu_samples_ms=[r["cpu_ms"] for r in server.records],
        rss_mib=[r["rss_mib"] for r in server.records],
        sample_work_ms=[r["sample_work_ms"] for r in server.records],
        sample_ms=[(r["t_ns"] - server.records[0]["t_ns"]) / 1e6 for r in server.records],
    )
