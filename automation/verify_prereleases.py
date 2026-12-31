"""Replay the standalone browser checks with their own release locks.

Only JSON dependency pins come from the evidence package. All Python and
browser collector sources are from this checkout. No packages are installed.
"""

import json
from pathlib import Path
from shutil import copyfile
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from tools.lab.package import source_files
from tools.protocol import ROOT, digest, read, require
from tools.study import file_hash


def compare(bundle, target):
    # Imported after activating the isolated collector and versioned locks.
    from tools.lab.package import verify_package
    from tools.lab.checks import audit
    from tools.lab.measurement import reduce_record
    from tools.lab.spec import configuration, WORKLOADS

    data = read(target)
    manifest, summary = verify_package(bundle, data["package_sha256"])
    require(summary["ranked"] is False and summary["visual_comparisons"] == 0, "Unexpected ranking")
    require(
        all(data[k] == v for k, v in summary.items()) and data["replay"] == digest(summary), "Summary changed"
    )
    require(manifest == {"kind": "checks", "pins": [data["pins"][0]["pin"]]}, "Wrong standalone run")
    require(
        len(data["rows"]) == len(WORKLOADS) == summary["full_traces"]
        and {row["workload"] for row in data["rows"]} == set(WORKLOADS),
        "Missing workload",
    )
    with ZipFile(bundle) as source, TemporaryDirectory() as folder:
        for name in source.namelist():
            if name.startswith("grid/0001/"):
                source.extract(name, folder)
        grid = Path(folder) / "grid/0001"
        report = audit(grid, manifest["pins"][0])
        seed = read(grid / "checks.json")["seed"]
        for row in data["rows"]:
            key = row["workload"]
            (actual,) = [r for r in report["rows"] if r["workload"] == key]
            raw = read(grid / (key + ".small.standard.krate") / "chromium/raw.json")
            replay = reduce_record(raw, configuration(key), seed, actual["release"]["bytes"], smoke=False)
            actual.update(device=report["machines"]["chromium"]["device"], metrics=replay["metrics"])
            require(all(value == actual[field] for field, value in row.items()), "Invalid " + key)
            require(
                row["version"] == "0.7.0-beta.1"
                and row["tool"] == "krate"
                and row["metrics"]
                and row["trace"] == "full"
                and row["warnings"] == [],
                "Invalid version, trace or warnings",
            )
    print("Krate", row["version"], summary["measurements"], "unranked checks verified")


def verify():
    bundle = ROOT / "evidence/Krate-0.7.0-beta.1.zip"
    target = ROOT / "results/prereleases/krate-0.7.0-beta.1.json"
    checks = {s[66:]: s[:64] for s in (ROOT / "evidence/SHA256SUMS.txt").read_text().splitlines()}
    require(
        file_hash(bundle) == checks[bundle.name] == read(target)["package_sha256"], "Wrong release package"
    )
    with TemporaryDirectory() as folder, ZipFile(bundle) as source:
        isolated = Path(folder)
        locks = {"suites/web/pins/krate/" + f for f in ("package.json", "package-lock.json")}
        for src in source_files():
            rel = src.relative_to(ROOT)
            dest = isolated / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            if rel.as_posix() in locks:
                contents = source.read(rel.as_posix())
                json.loads(contents)
                dest.write_bytes(contents)
            else:
                copyfile(src, dest)
        # Run only this trusted verifier and the checkout's replay sources.
        copyfile(Path(__file__), isolated / "check_release.py")
        subprocess.run(
            [
                sys.executable,
                "-IB",
                "-c",
                "import sys; sys.path.insert(0,sys.argv[1]); from check_release import compare, Path; "
                "compare(Path(sys.argv[2]),Path(sys.argv[3]))",
                folder,
                str(bundle),
                str(target),
            ],
            check=True,
            cwd=folder,
        )


if __name__ == "__main__":
    verify()
