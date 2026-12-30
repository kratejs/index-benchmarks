"""Browser process boundaries and isolated Playwright profiles on macOS."""

import os
import sys
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.drivers.instruments import ProcessSamples
from tools.protocol import require


@contextmanager
def launch_options(engine):
    if sys.platform == "darwin" and engine == "firefox":
        # Firefox needs a profile root even for Playwright's disposable profile
        # on a Mac which has never run it. Leave the operator's profiles alone.
        with TemporaryDirectory(prefix="index-firefox-") as home:
            for directory in (
                "Library/Application Support/Firefox/Profiles",
                "Library/Caches/Firefox",
                "Downloads",
                "Desktop",
                "Documents",
            ):
                (Path(home) / directory).mkdir(parents=True)
            yield {
                "env": dict(os.environ, HOME=home, CFFIXED_USER_HOME=home),
                "firefox_user_prefs": {"layout.frame_rate": 60},
            }
    else:
        yield (
            {"channel": "msedge"}
            if engine == "edge"
            else {"firefox_user_prefs": {"layout.frame_rate": 60}}
            if engine == "firefox"
            else {}
        )


class WebKitServices:
    """Include launchd-owned processes of this Playwright WebKit build only.

    Capture PIDs before starting the browser. Refuse concurrent users of the
    same binary. Never select by a substring of a process name or include
    System WebKit/Safari. Stop on an ambiguous boundary.
    """

    def __init__(self, script):
        import psutil

        self.base = Path(script).resolve().parent
        self.host = self.base / "Playwright.app/Contents/MacOS/Playwright"
        require(self.host.is_file(), "unexpected WebKit distribution")
        self.seen = set(psutil.pids())
        self.services = {}
        for pid in self.seen:
            try:
                p = psutil.Process(pid)
                if p.name() == "Playwright":
                    require(Path(p.exe()) != self.host, "WebKit build already in use")
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue

    def bind(self, launcher):
        import psutil

        hosts = [p for p in psutil.Process(launcher).children(recursive=True) if Path(p.exe()) == self.host]
        require(len(hosts) == 1, "missing WebKit browser")
        self.owner = hosts[0]

    def __call__(self):
        import psutil

        require(self.owner.is_running(), "WebKit browser exited")
        live = set(psutil.pids())
        for pid in live - self.seen:
            try:
                process = psutil.Process(pid)
                binary = Path(process.exe())
                if not binary.is_relative_to(self.base):
                    continue
                if binary == self.host:
                    require(process == self.owner, "concurrent WebKit browser")
                elif (
                    binary.name.startswith("com.apple.WebKit.")
                    and binary.name.endswith(".Development")
                    and binary.parent.parent.parent.suffix == ".xpc"
                    and process.ppid() == 1
                ):
                    self.services[pid] = process
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue
        self.seen = live
        self.services = {pid: p for pid, p in self.services.items() if pid in live and p.is_running()}
        return list(self.services.values())


class BrowserProcess:
    def __init__(self, pid, services=None):
        self.pid = pid
        self.services = services
        if services:
            services.bind(pid)

    def sample(self, *, window=None):
        from collections import deque

        recorder = ProcessSamples()
        if window:
            recorder.records = deque(maxlen=window)
        recorder.attach(self.pid, existing=True, related=self.services)
        return recorder
