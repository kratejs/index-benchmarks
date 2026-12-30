"""Portable method identity. No discovery of arbitrary files on the operator's host."""

import shutil

from tools.protocol import ROOT, digest, read, require
from tools.study import file_hash

from .spec import LAB, PACKAGES, PINS, SUITE


def method_files():
    for name in (
        "spec.py",
        "checks.py",
        "analysis.py",
        "machine.py",
        "browser.py",
        "probe.js",
        "calibration.py",
        "measurement.py",
        "study.py",
        "conformance.py",
        "visual.py",
        "apps.py",
        "hosting.py",
        "platforms.py",
        "evidence.py",
        "external.py",
        "http_client.py",
    ):
        yield LAB / name
    for name in (
        "protocol.py",
        "study.py",
        "drivers/instruments.py",
        "collect.py",
        "references/profiles.json",
    ):
        yield ROOT / "tools" / name
    for name in (
        "protocol.json",
        "calibration.html",
        "trace/package.json",
        "trace/package-lock.json",
        "trace/trace.mjs",
    ):
        yield SUITE / name
    for name in (
        "buckets.js",
        "commerce.js",
        "content.js",
        "dashboard.js",
        "data.js",
        "dynamic.js",
        "generate.mjs",
        "messages.js",
        "notes.js",
        "nuxt.vue",
        "react.jsx",
        "serve.mjs",
        "shared.js",
        "stream.jsx",
        "style.css",
        "svelte.svelte",
        "workspace.js",
    ):
        yield SUITE / "app" / name


def method():
    """Release pins change between releases. The compiler recipe and protocol may not."""
    return digest({path.relative_to(ROOT).as_posix(): file_hash(path) for path in method_files()})


def releases(pins=PINS, ids=PACKAGES):
    return {
        tool: {name: file_hash(pins / tool / name) for name in ("package.json", "package-lock.json")}
        for tool in ids
    }


def contract():
    return digest(dict(method=method(), releases=releases()))


def inventory(root, plan):
    """Precise export list, shared by pilot capture and reproduction ZIPs."""
    from .apps import sources
    from .study import slot_order

    yield root / "plan.json"
    for tool in plan["ids"]:
        for name in sources(tool, plan["config"], root / "implementations"):
            yield root / "implementations" / tool / name
        yield root / "releases" / (tool + ".json")
        for name in ("initial.png", "changed.png", "narrow.png", "checks.json"):
            yield root / "conformance" / tool / name
    for i in range(len(plan["schedule"]["orders"])):
        base = root / f"session-{i + 1}"
        yield base / "receipt.json"
        yield base / "evidence" / "calibration.json"
        yield base / "evidence" / "warmup.json"
        for name, _ in slot_order(plan, i):
            yield base / "evidence" / name
    if plan["adapter"] != "local":
        yield root / "adapter.json"
    if plan["mode"] == "study":
        pilot = read(root / "pilot/plan.json")
        require(pilot["mode"] == "pilot", "invalid pilot evidence")
        yield from inventory(root / "pilot", pilot)


def retain(root, plan, dest):
    root = root.resolve()
    for path in inventory(root, plan):
        target = dest / path.relative_to(root)
        require(
            path.resolve() == path.absolute() and path.is_file() and not target.exists(),
            "unsafe evidence entry",
        )
        target.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(path, target)
