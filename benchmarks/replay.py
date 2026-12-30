"""Offline replay. No browser launches, dependency installs or execution of archived code."""
import argparse
import hashlib
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from tools.lab import package, study
from tools.lab.validation import pilot_matrix
from tools.protocol import ROOT, digest, loads, read, require
from tools.study import file_hash

from .pilot import dashboard

EVIDENCE = ROOT / "evidence"
RESULTS = ROOT / "results"
BUNDLES = {
    "catalogue": "Index-reproduction.zip",
    "server": "Server-evidence.zip",
    "commerce": "Commerce-evidence.zip",
    "install": "Install-evidence.zip",
    "network": "Network-evidence.zip",
    "notebook": "Notebook-evidence.zip",
    "implementation": "Implementation-evidence.zip",
    "initial": "Initial-pilots.zip",
    "pilot": "Pilot-evidence.zip",
}


def join_parts(temp, checks):
    manifest = read(EVIDENCE / "parts.json")
    require(file_hash(EVIDENCE / "parts.json") == checks["parts.json"], "invalid part manifest")
    dest = temp / BUNDLES["implementation"]
    with dest.open("xb") as stream:
        for i, part in enumerate(manifest["parts"], 1):
            name = f"Implementation-{i:02d}.bin"
            path = EVIDENCE / name
            require(name == part["file"] and path.stat().st_size == part["bytes"]
                    and file_hash(path) == checks[name] == part["sha256"], "bad part " + name)
            with path.open("rb") as source:
                shutil.copyfileobj(source, stream)
    return dest, manifest["sha256"]


def collection(archive, pin, temp, full):
    require(file_hash(archive) == pin, "wrong collection checksum")
    with ZipFile(archive) as z:
        refs = loads(z.read("references.json"))
        require(len(refs) == (6 if full else 2), "missing studies")
        for ref in refs:
            package.safe_name(ref["study"])
            require(ref["study"].startswith("records/") and ref["study"].endswith("/study"), "invalid study")
        prefixes = tuple(r["study"] + "/" for r in refs)
        sums = loads(z.read("checksums.json"))
        require(set(sums) == set(z.namelist()) - {"checksums.json"}, "collection inventory mismatch")
        require(sum(e.file_size for e in z.infolist()) < 2**30, "unexpected collection size")
        for name, checksum in sums.items():
            package.safe_name(name)
            data = z.read(name)
            require(hashlib.sha256(data).hexdigest() == checksum, "damaged entry " + name)
            if name.startswith(prefixes):
                dest = temp / name
                dest.parent.mkdir(parents=True, exist_ok=True)
                with dest.open("xb") as stream:
                    stream.write(data)
        studies = [study.verify(temp / r["study"], r["pin"], r["receipts"]) for r in refs]
        report = pilot_matrix(studies)
        require(digest(report) == digest(loads(z.read("result.json"))), "pilot validation mismatch")
    if full:
        data, table = dashboard(studies)
        require(digest(data) == digest(read(RESULTS / "pilot.json")), "dashboard score mismatch")
        require(table.splitlines() == (RESULTS / "turns.csv").read_text().splitlines(), "turns mismatch")
    return report


def replay(args):
    parser = argparse.ArgumentParser(prog="python3 -m benchmarks replay", description=__doc__)
    parser.add_argument("study", choices=["all", *BUNDLES], default="all", nargs="?")
    selected = parser.parse_args(args).study
    checks = {line[66:]: line[:64] for line in (EVIDENCE / "SHA256SUMS.txt").read_text().splitlines()}
    for key, name in BUNDLES.items():
        if selected not in ("all", key):
            continue
        with TemporaryDirectory() as folder:
            temp = Path(folder)
            if key == "implementation":
                archive, pin = join_parts(temp, checks)
            else:
                archive, pin = EVIDENCE / name, checks[name]
            if key in ("pilot", "initial"):
                result = collection(archive, pin, temp, key == "pilot")
            else:
                _, result = package.verify_package(archive, pin)
            raw = RESULTS / "raw" / (name.removesuffix(".zip").removesuffix("-evidence") + ".json")
            require(digest(result) == digest(read(raw)), "stored result mismatch for " + key)
            print("Verified", key, digest(result), flush=True)
