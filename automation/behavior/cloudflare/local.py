"""Serve production output on loopback with Wrangler or the Cloudflare Vite plugin. Never create a cloud resource."""

import contextlib
import http.client
import json
import os
from pathlib import Path
import signal
import socket
import subprocess as sp
import time


def run(command, directory, env, timeout=240):
    p = sp.run(command, cwd=directory, env=env, timeout=timeout, stdout=sp.PIPE, stderr=sp.STDOUT, text=True)
    if p.returncode:
        print(p.stdout[-2100:], flush=True)
        p.check_returncode()
    return p.stdout


def environment(base):
    home = base / "home"
    home.mkdir(exist_ok=True)
    # Do not pass through saved cloud credentials, Wrangler profiles, Git or CI settings.
    return dict(
        PATH=os.environ["PATH"],
        HOME=str(home),
        XDG_CONFIG_HOME=str(home / "config"),
        XDG_CACHE_HOME=str(home / "cache"),
        WRANGLER_SEND_METRICS="false",
        CI="true",
        LANG="en_US.UTF-8",
        ASTRO_TELEMETRY_DISABLED="1",
        NUXT_TELEMETRY_DISABLED="1",
    )


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def get(port, path):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=4)
    try:
        c.request("GET", path, headers={"Accept-Encoding": "identity"})
        r = c.getresponse()
        return r.status, r.getheader("Content-Type", "").split(";")[0], r.read()
    finally:
        c.close()


@contextlib.contextmanager
def preview(cli, root, args, env):
    port = free_port()
    cmd = [str(cli), *args]
    if cli.name == "wrangler":
        cmd += ["--ip", "127.0.0.1", "--port", str(port), "--inspector-port", "0"]
    elif cli.name in ("astro", "vite") and args == ["preview"]:
        cmd += ["--host", "127.0.0.1", "--port", str(port)]
    else:
        raise ValueError("Unknown local preview")
    log = root / "wrangler.log"
    with log.open("wb") as out:
        p = sp.Popen(cmd, cwd=root, env=env, stdout=out, stderr=sp.STDOUT, start_new_session=True)
        try:
            end = time.monotonic() + 50
            while p.poll() is None and time.monotonic() < end:
                try:
                    with socket.create_connection(("127.0.0.1", port), timeout=1):
                        break
                except OSError:
                    time.sleep(0.2)
            else:
                raise RuntimeError("Local preview unavailable")
            yield port
        except Exception:
            print(log.read_text(errors="replace")[-1700:], flush=True)
            raise
        finally:
            if p.poll() is None:
                os.killpg(p.pid, signal.SIGTERM)
                try:
                    p.wait(timeout=8)
                except sp.TimeoutExpired:
                    os.killpg(p.pid, signal.SIGKILL)
                    p.wait(timeout=5)


def write(root, files):
    for key, value in files.items():
        file = root / key
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(value, encoding="utf-8")


def observation(tool, version, scenario, expected, readings):
    if len(readings) != 2:
        raise ValueError("Two independent trials required")
    return dict(
        id=tool,
        track="tooling",
        name="Cloudflare deployment",
        version=version,
        scenario=scenario
        + " Local preview only. Account provisioning, Git integration and public hosting were outside this check.",
        expected=expected,
        actual=readings,
    )


def save(rows):
    Path(os.environ["CHECKS_OUT"]).write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n")
    for r in rows:
        print(r["id"], r["version"], r["actual"], flush=True)
