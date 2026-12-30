"""Portable, deterministic evidence bundles. Recalculation never executes an included app."""

from __future__ import annotations

import hashlib
import json
import re
import zipfile
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory

from tools.protocol import ROOT, digest, loads, require, sha
from tools.study import file_hash, private_target

from .evidence import inventory, method_files
from .history import HISTORIC, historical_report, numeric_traces, verify_traces
from .spec import PACKAGES, SUITE
from .study import verify


def encoded(value):
    return (
        json.dumps(value, allow_nan=False, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
    ).encode()


HISTORICAL_EXPORT = "dbf892671ebc8f3fcdfa4115fab964ad8662934e40bdde9464e08e5000186971"
HISTORY_DIRS = ("original/", "evidence/", "implementations/", "fixtures/")


def source_files():
    """Export only the necessary trusted source files, never a recursive checkout."""
    yield from method_files()
    for name in (
        "__init__.py",
        "assets.py",
        "build.py",
        "diagnostics.py",
        "drivers/__init__.py",
        "drivers/oracle.py",
        "mac_study.py",
        "matrix.py",
        "results.py",
        "requirements.txt",
        "references/catalog.json",
        "references/hardware.json",
        "references/context.json",
    ):
        yield ROOT / "tools" / name
    for name in (
        "__init__.py",
        "__main__.py",
        "campaign.py",
        "cli.py",
        "governance.py",
        "history.py",
        "package.py",
        "report.py",
        "scheduler.py",
        "validation.py",
        "overview.html",
        "overview.js",
        "README.md",
    ):
        yield ROOT / "tools/lab" / name
    for tool in PACKAGES:
        for name in ("package.json", "package-lock.json"):
            yield SUITE / "pins" / tool / name
    yield ROOT / "data/observations/web/2026-12-29-seven.json"
    yield ROOT / "index"
    yield ROOT / "data/roster.json"
    for asset in ("lab.html", "lab.css", "lab.js", "theme.js"):
        yield ROOT / "docs" / asset


def safe_name(name):
    posix = PurePosixPath(name)
    require(
        name
        and posix.parts
        and posix.as_posix() == name
        and "\\" not in name
        and not posix.is_absolute()
        and all(
            p not in (".", "..")
            and not re.fullmatch(r"(?i:con|prn|nul|aux|lpt[0-9]|com[0-9])", p.split(".")[0])
            and not p.endswith((" ", "."))
            and re.fullmatch(r"[a-zA-Z0-9_@.+\[\] -]+", p)
            for p in posix.parts
        ),
        "unsafe bundle entry",
    )


def clean(path):
    require(
        path.is_file() and not path.is_symlink() and path.resolve() == path.absolute(), "unsafe evidence file"
    )
    data = path.read_bytes()
    if path.suffix != ".png":
        raw = data.decode("utf-8")
        require(
            not re.search(
                r"(?i)(?:/U[s]ers/|/h[o]me/[^/]+/|/pr[i]vate/var/|[a-z]:\\Users\\|_auth[T]oken=|"
                r"BEGIN [A-Z ]+PRIVATE KEY|gh[pousr]_[a-z0-9]{30,})",
                raw,
            ),
            "review private content",
        )
    return data


def historical_files(archive):
    """Explicit offline export of public-facing app sources and allowlisted readings."""
    yield "evidence/traces.json", encoded(numeric_traces(archive))
    shared = archive / "seven"
    for name in ("fixture.json", "spec.json", "verify.py", "catalogue.jsx", "shop.css"):
        yield "fixtures/" + name, clean(shared / name)
    for tool in PACKAGES:
        folder = shared / ("next" if tool == "next-js" else tool)
        for path in sorted(folder.rglob("*")):
            relative = path.relative_to(folder)
            if not path.is_file() or relative.parts[0] in (
                "build",
                "dist",
                ".output",
                "out",
                "server",
                "node_modules",
            ):
                continue
            if len(relative.parts) > 1 and relative.parts[0] not in {"src", "app", "public", "static"}:
                continue
            if path.suffix in {
                ".jsx",
                ".js",
                ".ts",
                ".tsx",
                ".css",
                ".json",
                ".mjs",
                ".html",
                ".vue",
                ".astro",
                ".svelte",
            }:
                yield f"implementations/{tool}/{relative.as_posix()}", clean(path)
    for name in ("protocol.py", "drivers/browser.py", "drivers/instruments.py", "references/profiles.json"):
        yield "original/" + name, clean(archive / "frozen/tools" / name)


def check_inventory(group):
    """Export only the evidence just audited. Never recurse through private run folders."""
    yield "checks.json"
    emitted = set()
    for row in group["rows"]:
        build = ".".join(row[key] for key in ("workload", "scale", "track", "tool"))
        if build not in emitted:
            yield build + "/release.json"
            emitted.add(build)
        folder = build + "/" + row["engine"] + "/"
        for name in ("initial.png", "changed.png", "narrow.png", "checks.json"):
            yield folder + name
        if "diagnostics" in row:
            yield folder + "raw.json"
            yield folder + "diagnostics.json"


def bundle_files(root, pin, receipts, archive, groups=None):
    for src in source_files():
        yield src.relative_to(ROOT).as_posix(), clean(src)
    if groups:
        from .report import integration

        result = integration(groups)
        meta = dict(kind="checks", pins=[g["pin"] for _, g in groups])
        parts = []
        for i, (folder, group) in enumerate(groups, 1):
            name = f"grid/{i:04d}"
            parts.extend(["--run", name, group["pin"]])
            for entry in check_inventory(group):
                yield name + "/" + entry, clean(folder.resolve() / entry)
        cmd = "python3 -B -m tools.lab verify-apps " + " ".join(parts)
        scope = "Production application checks and optional instrument traces. Unranked."
    elif root is None:
        result = historical_report()
        if archive:
            yield from historical_files(archive.resolve())
        meta = dict(kind=HISTORIC, pin=result["input_pin"], raw=bool(archive))
        cmd = "python3 -B -m tools.lab reproduce " + HISTORIC
        scope = "Original 0.7.0 collection. One Mac, seven static builds, no independent review."
    else:
        require(not archive and receipts, "explicit session receipts required")
        root = root.resolve()
        plan, result = verify(root, pin, receipts)
        meta = dict(kind="lab", pin=pin, receipts=receipts)
        for path in inventory(root, plan):
            yield "study/" + path.relative_to(root).as_posix(), clean(path)
        cmd = f"python3 -B -m tools.lab verify study --pin {pin} --receipts " + " ".join(receipts)
        scope = (
            f"{plan['mode'].title()} run. {len(receipts)} sessions. Review all disclosures before sharing."
        )
    yield "manifest.json", encoded(meta)
    yield "results.json", encoded(result)
    yield (
        "README.md",
        (
            "# Index reproduction package\n\n" + scope + "\n\n"
            "Verify the original ZIP and its independently retained SHA-256 with a trusted Index checkout. "
            "Inspect the source before running it. After unpacking a trusted package, use Python 3.10+ "
            "from this directory for offline replay. No framework installation or browser is needed.\n\n"
            "```sh\n" + cmd + "\n```\n\n"
            "Keep this evidence unchanged. A fresh collection requires a new directory, a reviewed dependency "
            "installation and a new registration. Historical data cannot qualify a new protocol.\n"
        ).encode(),
    )


def pack(dest, root=None, pin=None, receipts=None, archive=None, *, groups=None):
    private_target(dest)
    require(dest.suffix == ".zip" and not dest.exists(), "select a new ZIP path")
    if groups is not None:
        require(groups and not any((root, pin, receipts, archive)), "select only implementation checks")
        require(
            all(not dest.resolve().is_relative_to(folder.resolve()) for folder, _ in groups),
            "place bundle outside evidence",
        )
    if root:
        require(not dest.resolve().is_relative_to(root.resolve()), "place bundle outside evidence")
    dest.parent.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(dir=dest.parent) as temp:
        scratch = Path(temp) / "bundle.zip"
        with zipfile.ZipFile(scratch, "x") as out:
            checks = {}

            def add(name, data):
                safe_name(name)
                require(name not in checks, "duplicate archive path")
                entry = zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0))
                entry.create_system = 3
                entry.external_attr = (0o100755 if name == "index" else 0o100644) << 16
                out.writestr(entry, data, compress_type=zipfile.ZIP_DEFLATED)
                checks[name] = hashlib.sha256(data).hexdigest()

            for name, data in bundle_files(root, pin, receipts, archive, groups):
                add(name, data)
            add("checksums.json", encoded(checks))
        pin = file_hash(scratch)
        verify_package(scratch, pin)
        with dest.open("xb") as output:
            with scratch.open("rb") as source:
                import shutil

                shutil.copyfileobj(source, output)
    return pin


def verify_package(path, pin, *, directory=None):
    """Verify archive bytes, inventory and replay using only the installed collector."""
    require(sha(pin) and file_hash(path) == pin, "wrong ZIP digest")
    with zipfile.ZipFile(path) as z, TemporaryDirectory() as temp:
        names = z.namelist()
        require(
            len(names) == len(set(n.casefold() for n in names)) and "checksums.json" in names,
            "duplicate or incomplete ZIP",
        )
        require(
            sum(info.file_size for info in z.infolist()) < 2**32
            and all(
                info.file_size <= 256 * 2**20
                and info.filename == info.orig_filename
                and (info.external_attr >> 16) in (0o100644, 0o100755)
                and info.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                for info in z.infolist()
            ),
            "unsupported ZIP entries or size",
        )
        for name in names:
            safe_name(name)
        checks = loads(z.read("checksums.json"))
        require(set(checks) == set(names) - {"checksums.json"}, "archive inventory mismatch")
        required = {"manifest.json", "results.json", "README.md"}
        for src in source_files():
            relative = src.relative_to(ROOT).as_posix()
            required.add(relative)
            require(checks.get(relative) == file_hash(src), "missing or changed replay source " + relative)
        for name, checksum in checks.items():
            data = z.read(name)
            require(hashlib.sha256(data).hexdigest() == checksum, "corrupt archive entry")
            if name.startswith(("study/", "grid/")):
                dest = Path(temp) / name
                dest.parent.mkdir(parents=True, exist_ok=True)
                with dest.open("xb") as f:
                    f.write(data)
        meta = loads(z.read("manifest.json"))
        plan = None
        if meta["kind"] == "checks":
            from .checks import audit
            from .report import integration

            require(
                set(meta) == {"kind", "pins"}
                and type(meta["pins"]) is list
                and meta["pins"]
                and len(set(meta["pins"])) == len(meta["pins"])
                and all(sha(x) for x in meta["pins"]),
                "invalid integration receipt list",
            )
            groups = []
            for i, receipt in enumerate(meta["pins"], 1):
                name = f"grid/{i:04d}"
                root = Path(temp) / name
                result = audit(root, receipt)
                groups.append((root, result))
                required.update(name + "/" + item for item in check_inventory(result))
            report = integration(groups)
        elif meta["kind"] == HISTORIC:
            report = historical_report()
            require(report["input_pin"] == meta["pin"], "historical mismatch")
            require(set(meta) == {"kind", "pin", "raw"} and type(meta["raw"]) is bool, "unexpected manifest")
            if meta["raw"]:
                original = {k: v for k, v in checks.items() if k.startswith(HISTORY_DIRS)}
                require(digest(original) == HISTORICAL_EXPORT, "unexpected historical files")
                required.update(original)
                verify_traces(loads(z.read("evidence/traces.json")), report)
        else:
            require(meta["kind"] == "lab", "unsupported archive")
            require(set(meta) == {"kind", "pin", "receipts"}, "unexpected manifest")
            archive = Path(temp) / "study"
            plan, report = verify(archive, meta["pin"], meta["receipts"])
            required.update("study/" + p.relative_to(archive).as_posix() for p in inventory(archive, plan))
        require(set(checks) == required, "unexpected contents in reproduction archive")
        require(digest(report) == digest(loads(z.read("results.json"))), "summary mismatch")
        if directory:
            if meta["kind"] == "checks":
                integration(groups, directory)
            else:
                from .report import render

                render(directory, plan, report, bundle=(path, pin))
        return meta, report
