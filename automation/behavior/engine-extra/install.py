"""Verify source archives, small public fixtures, and prebuilt releases before extraction."""

import concurrent.futures
import hashlib
import json
import os
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path

pins = json.loads(Path(__file__).with_name("downloads.json").read_text())
out = Path(os.environ["FEATURE_TOOLS"])
source = out / "src"
source.mkdir(parents=True, exist_ok=True)


def extract(name):
    url, digest = pins[name]
    p = out / name
    p.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["curl", "-fsSL", "--retry", "3", "--max-time", "180", url, "-o", p], check=True
    )
    if hashlib.sha256(p.read_bytes()).hexdigest() != digest:
        raise ValueError("Digest mismatch for " + name)
    if name == "node26.tar.xz":
        with tarfile.open(p) as archive:
            (out / "node26").write_bytes(
                archive.extractfile("node-v26.15.1-linux-x64/bin/node").read()
            )
    elif name.endswith(".zip"):
        with zipfile.ZipFile(p) as archive:
            archive.extractall(out)
    elif name.endswith((".tgz", ".xz")):
        with tarfile.open(p) as archive:
            archive.extractall(source, filter="data")
    print("Verified", name, flush=True)


mode = sys.argv[1]
runtime = {
    "node26.tar.xz",
    "denort-x86_64-unknown-linux-gnu.zip",
    "jsr-x86_64-unknown-linux-gnu.zip",
}
hermes = {"hermes.tgz"}
selected = {
    "runtimes-extra": runtime,
    "engines-extra": set(pins) - runtime - hermes,
    "engines-hermes": hermes,
}[mode]
with concurrent.futures.ThreadPoolExecutor(4) as pool:
    list(pool.map(extract, sorted(selected)))
if mode == "runtimes-extra":
    # Same pinned, integrity-checked Linux npm binaries as the main CLI matrix.
    repo = Path(os.environ["GITHUB_WORKSPACE"])
    sys.path.insert(0, str(repo))
    from automation.cli_matrix import binary

    for n in ["bun", "deno"]:
        Path(binary(out, n)).rename(out / (n + "-cli"))
    for n in ["denort", "jsr", "node26"]:
        (out / n).chmod(0o700)
elif mode == "engines-extra":
    (out / "qjsc-linux-x86_64").rename(out / "qjsc-ng")
    for n in ["ng", "boa", "qjsc-ng"]:
        (out / n).chmod(0o700)
