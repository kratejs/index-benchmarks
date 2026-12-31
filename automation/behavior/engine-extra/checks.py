"""Each evaluation uses a fresh directory and child processes with a minimal environment."""

import json
import os
import re
import select
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = Path.cwd()
TOOLS = Path(os.environ.get("FEATURE_TOOLS", ROOT)).resolve()
ROWS = []


def clean(s):
    return re.sub(r"\x1b\[[0-9;?]*[a-zA-Z]", "", s.replace("\r", "")).strip()


def yes(test):
    return "yes" if test else "no"


def pairs(data):
    return dict(line.split("=", 1) for line in data.splitlines() if "=" in line)


class Trial:
    def __init__(self, p):
        self.path = Path(p)
        self.env = {
            "HOME": p,
            "TMPDIR": p,
            "PATH": str(Path(shutil.which("node")).parent) + ":/usr/bin:/bin",
            "TZ": "UTC",
            "LANG": "C",
            "NO_COLOR": "1",
            "TERM": "dumb",
            "DENO_DIR": p + "/denocache",
            "DENO_NO_UPDATE_CHECK": "1",
            "BUN_DISABLE_TELEMETRY": "1",
            "BUN_INSTALL_CACHE_DIR": p + "/buncache",
            "BUN_CONFIG_REGISTRY": "http://127.0.0.1:1",
            "npm_config_registry": "http://127.0.0.1:1",
            "NPM_CONFIG_REGISTRY": "http://127.0.0.1:1",
            "npm_config_cache": p + "/npmcache",
            "npm_config_offline": "true",
            "npm_config_audit": "false",
            "npm_config_fund": "false",
            "npm_config_ignore_scripts": "true",
            "npm_config_update_notifier": "false",
        }

    def file(self, name, contents):
        target = self.path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(contents, bytes):
            target.write_bytes(contents)
        else:
            target.write_text(
                contents if isinstance(contents, str) else json.dumps(contents)
            )
        return target

    def run(self, *args, stdin="", env=None, timeout=20):
        cp = subprocess.run(
            args,
            cwd=self.path,
            input=stdin.encode(),
            capture_output=True,
            env={**self.env, **(env or {})},
            timeout=timeout,
        )
        data = clean((cp.stdout + b"\n" + cp.stderr).decode(errors="replace"))
        if cp.returncode:
            print(data[:500], file=sys.stderr)
            raise RuntimeError("exit " + str(cp.returncode))
        return data

    @contextmanager
    def process(self, *args):
        proc = subprocess.Popen(
            args,
            cwd=self.path,
            env=self.env,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        try:
            yield proc
        finally:
            if proc.poll() is None:
                try:
                    os.killpg(proc.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
            try:
                proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait()
            proc.stdin.close()
            proc.stdout.close()


def until(proc, pattern, timeout=8):
    start = time.monotonic()
    data = b""
    while time.monotonic() - start < timeout:
        if not select.select([proc.stdout], [], [], 0.2)[0]:
            continue
        chunk = os.read(proc.stdout.fileno(), 8192)
        if not chunk:
            break
        data += chunk
        if re.search(pattern, clean(data.decode(errors="replace"))):
            break
    return clean(data.decode(errors="replace"))


def repl(trial, command):
    with trial.process(*command) as proc:
        proc.stdin.write(b"6 * 7\n")
        proc.stdin.close()
        data = until(proc, r"\b42\b")
        if not re.search(r"\b42\b", data):
            print(repr(data[:350]), file=sys.stderr)
        return "42" if re.search(r"\b42\b", data) else "no result"


def batch(product, version, tests, observe, track="engine"):
    records = {
        key: dict(
            id=product,
            version=version,
            track=track,
            name=name,
            scenario=scenario,
            expected=expected,
            actual=[],
        )
        for key, (name, scenario, expected) in tests.items()
    }
    for _ in range(2):
        with tempfile.TemporaryDirectory(prefix="example-", dir=ROOT) as folder:
            try:
                result = observe(Trial(folder))
            except (
                RuntimeError,
                subprocess.TimeoutExpired,
                OSError,
                ValueError,
            ) as exc:
                print(product, list(tests), str(exc)[:300], file=sys.stderr)
                value = (
                    str(exc) if isinstance(exc, RuntimeError) else type(exc).__name__
                )
                result = {key: value for key in tests}
            for key, r in records.items():
                r["actual"].append(str(result.get(key, "no observation")))
    for r in records.values():
        print(
            product,
            r["name"],
            r["actual"],
            "" if r["actual"] == [r["expected"]] * 2 else "expected " + r["expected"],
            flush=True,
        )
        ROWS.append(r)


def one(product, version, name, scenario, expected, observe, track="engine"):
    batch(
        product,
        version,
        {"observation": (name, scenario, expected)},
        lambda t: {"observation": observe(t)},
        track,
    )


def finish():
    Path(os.environ["CHECKS_OUT"]).write_text(
        json.dumps(ROWS, indent=2, ensure_ascii=False) + "\n"
    )
