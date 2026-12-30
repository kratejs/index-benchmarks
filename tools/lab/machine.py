"""Non-identifying host readings. Never change power mode, priority or device settings."""

from __future__ import annotations

import ctypes
import platform
import re
import shutil
import subprocess
import sys
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from importlib.metadata import version

from tools.protocol import number, require

from .spec import SPEC


def utc():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def output(*args):
    try:
        return subprocess.check_output(args, text=True, timeout=4, stderr=subprocess.DEVNULL).strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def darwin_state(selector):
    """NSProcessInfo thermalState or isLowPowerModeEnabled. No shell or device identifiers."""
    ctypes.CDLL("/System/Library/Frameworks/Foundation.framework/Foundation")
    objc = ctypes.CDLL("/usr/lib/libobjc.A.dylib")
    pointer = ctypes.c_void_p
    objc.objc_getClass.argtypes = [ctypes.c_char_p]
    objc.objc_getClass.restype = pointer
    objc.sel_registerName.argtypes = [ctypes.c_char_p]
    objc.sel_registerName.restype = pointer
    send = ctypes.CFUNCTYPE(pointer, pointer, pointer)(("objc_msgSend", objc))
    info = send(objc.objc_getClass(b"NSProcessInfo"), objc.sel_registerName(b"processInfo"))
    key = objc.sel_registerName(selector)
    responds = ctypes.CFUNCTYPE(ctypes.c_bool, pointer, pointer, pointer)(("objc_msgSend", objc))
    if not responds(info, objc.sel_registerName(b"respondsToSelector:"), key):
        return None
    return ctypes.CFUNCTYPE(ctypes.c_long, pointer, pointer)(("objc_msgSend", objc))(info, key)


def thermal():
    import psutil

    if sys.platform == "darwin":
        level = darwin_state(b"thermalState")
        return None if level is None else ["nominal", "fair", "serious", "critical"][level]
    if hasattr(psutil, "sensors_temperatures"):
        readings = [
            s
            for group in psutil.sensors_temperatures().values()
            for s in group
            if s.current is not None and s.high is not None and s.high > 0
        ]
        if readings:
            return "serious" if any(s.current >= s.high for s in readings) else "nominal"
    return None


def graphics(browser):
    """Ask the browser, before sampling. Keep renderer labels, never device identifiers."""
    page = browser.new_page()
    try:
        info = page.evaluate("""() => {
          const canvas=document.createElement('canvas');
          const gl=canvas.getContext('webgl2') || canvas.getContext('webgl');
          if (!gl) return {api:'unavailable',renderer:'no WebGL context'};
          const ext=gl.getExtension('WEBGL_debug_renderer_info');
          const renderer=gl.getParameter(ext ? ext.UNMASKED_RENDERER_WEBGL : gl.RENDERER);
          return {api:gl.getParameter(gl.VERSION),renderer:String(renderer||'masked')};
        }""")
    finally:
        page.close()
    # WebGL can differ from the compositor. Report exactly what was observed.
    info.update(compositing=None, rasterization=None)
    if browser.browser_type.name == "chromium":
        cdp = browser.new_browser_cdp_session()
        try:
            gpu = cdp.send("SystemInfo.getInfo")["gpu"]
            features = gpu.get("featureStatus", {})
            info.update(
                compositing=features.get("gpu_compositing"), rasterization=features.get("rasterization")
            )
        finally:
            cdp.detach()
    return info


def energy_snapshot():
    """Optional system-wide CPU package meters. Never request access or infer missing readings."""
    if not sys.platform.startswith("linux"):
        return None
    from pathlib import Path

    meters = {}
    try:
        for zone in Path("/sys/class/powercap").glob("*:*"):
            if zone.name.count(":") != 1 or not (zone / "name").read_text().strip().startswith("package-"):
                continue
            meters[zone.name] = [
                int((zone / "energy_uj").read_text()),
                int((zone / "max_energy_range_uj").read_text()),
            ]
    except (OSError, ValueError):
        return None
    return meters or None


def package_joules(samples):
    """Diagnostic only. Include all packages or omit the estimate completely."""
    previous = None
    total = 0
    for sample in samples:
        readings = sample.get("package_energy_uj")
        if not readings or (previous and readings.keys() != previous.keys()):
            return None
        for k, (value, maximum) in readings.items():
            require(
                type(value) is int and type(maximum) is int and 0 <= value < maximum, "invalid energy reading"
            )
            if previous:
                prior, limit = previous[k]
                if maximum != limit:
                    return None
                total += (value - prior) % maximum
        previous = readings
    return total / 1e6 if previous and len(samples) > 1 else None


def identity(browser, engine, root):
    import psutil

    system, arch = platform.system(), platform.machine().lower()
    model = platform.processor()
    if sys.platform == "darwin":
        model = output("/usr/sbin/sysctl", "-n", "machdep.cpu.brand_string") or model
    elif sys.platform.startswith("linux"):
        try:
            from pathlib import Path

            match = re.search(r"^model name\s*:\s*(.+)$", Path("/proc/cpuinfo").read_text(), re.M)
            if match:
                model = match.group(1)
        except OSError:
            pass
    target = {
        ("Darwin", "arm64"): "mac-arm64",
        ("Linux", "x86_64"): "linux-x64",
        ("Linux", "aarch64"): "linux-arm64",
    }.get((system, arch))
    if system == "Windows" and arch in ("x86_64", "amd64"):
        target = (
            "windows-amd" if "amd" in model.lower() else "windows-intel" if "intel" in model.lower() else None
        )
    require(
        target and engine in SPEC["devices"][target],
        "unsupported device or browser. Use a matching external lab.",
    )
    return dict(
        device=target,
        system=system,
        os=platform.mac_ver()[0] if system == "Darwin" else platform.release(),
        architecture=arch,
        cpu=model,
        cores=psutil.cpu_count(),
        ram_mib=psutil.virtual_memory().total // 2**20,
        engine=engine,
        browser=browser.version,
        graphics=graphics(browser),
        npm=output(shutil.which("npm") or "npm", "--version"),
        python=platform.python_version(),
        node=output("node", "-v"),
        playwright=version("playwright"),
        psutil=version("psutil"),
        presentation="headless",
        viewport=[1366, 768, 1],
        locale="en-US",
        zone="UTC",
    )


def power_state(battery):
    """Differentiate AC-only systems from unavailable laptop telemetry."""
    plugged = battery.power_plugged if battery else None
    if sys.platform == "darwin":
        if plugged is None:
            text = output("/usr/bin/pmset", "-g", "batt")
            if "AC Power" in text:
                plugged = True
            elif "Battery Power" in text:
                plugged = False
        mode = darwin_state(b"isLowPowerModeEnabled")
        return plugged, None if mode is None else bool(mode)
    if sys.platform.startswith("linux"):
        from pathlib import Path

        supplies = Path("/sys/class/power_supply")
        try:
            if plugged is None and supplies.is_dir():
                kinds = {(s / "type").read_text().strip() for s in supplies.iterdir()}
                if "Battery" not in kinds:
                    plugged = True
            profile = Path("/sys/firmware/acpi/platform_profile")
            if profile.is_file():
                name = profile.read_text().strip()
                if name in {"low-power", "quiet", "cool", "balanced", "balanced-performance", "performance"}:
                    return plugged, name in {"low-power", "quiet", "cool"}
            prefs = {
                p.read_text().strip()
                for p in Path("/sys/devices/system/cpu/cpufreq").glob("policy*/energy_performance_preference")
            }
            if prefs and prefs <= {"performance", "balance_performance", "balance_power", "power"}:
                return plugged, bool(prefs & {"power", "balance_power"})
        except OSError:
            pass
    return plugged, None


def snapshot(root, interval=None):
    import psutil

    plugged, low_power = power_state(psutil.sensors_battery())
    return dict(
        at=utc(),
        cpu_pct=psutil.cpu_percent(interval=interval),
        available_mib=psutil.virtual_memory().available // 2**20,
        disk_mib=shutil.disk_usage(root).free // 2**20,
        package_energy_uj=energy_snapshot(),
        plugged_in=plugged,
        low_power=low_power,
        thermal=thermal(),
    )


@contextmanager
def monitor(root):
    samples = [snapshot(root, 0.15)]
    stop = threading.Event()
    error = []

    def sample():
        try:
            snapshot(root)
            while not stop.wait(1):
                samples.append(snapshot(root))
        except Exception as exc:
            error.append(exc)

    watcher = threading.Thread(target=sample, daemon=True)
    watcher.start()
    try:
        yield samples
    finally:
        stop.set()
        watcher.join()
        samples.append(snapshot(root, 0.15))
        if error:
            raise error[0]


def quality(samples, limits, *, idle=False):
    require(len(samples) >= 2, "missing environmental readings")
    issues = set()
    for s in samples:
        require(
            all(s[k] is None or type(s[k]) is bool for k in ("plugged_in", "low_power")),
            "invalid power reading",
        )
        require(
            all(number(s[k]) for k in ("available_mib", "disk_mib", "cpu_pct")) and s["cpu_pct"] <= 100,
            "invalid environmental reading",
        )
        if s["available_mib"] < limits["memory_mib"]:
            issues.add("memory pressure")
        if s["disk_mib"] < limits["free_mib"]:
            issues.add("storage pressure")
        if s["plugged_in"] is None or s["low_power"] is None:
            issues.add("power status unavailable")
        if s["plugged_in"] is False or s["low_power"] is True:
            issues.add("power mode")
        if s["thermal"] is None:
            issues.add("thermal status unavailable")
        elif s["thermal"] not in ("nominal", "fair"):
            issues.add("thermal pressure")
        if idle and s["cpu_pct"] > limits["idle_cpu_pct"]:
            issues.add("background activity")
    if len({(s["plugged_in"], s["low_power"]) for s in samples}) != 1:
        issues.add("power changed")
    return sorted(issues)
