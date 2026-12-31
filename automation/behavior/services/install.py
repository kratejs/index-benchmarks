"""Install verified release binaries locally before any behavioral checks."""

import hashlib
import json
import platform
import subprocess
from pathlib import Path
import sys


def install(dir, group):
    mac = platform.system() == "Darwin"
    os = "mac" if mac else "linux"
    tools = json.loads(Path(__file__).with_name("tools.json").read_text())[os]
    dir.mkdir(exist_ok=True, parents=True)
    for k, (url, hash) in tools.items():
        if (
            group
            != {"bun": "js", "go": "compiled", "hu": "static", "zo": "static", "sass": "static"}[k]
        ):
            continue
        p = dir / url.split("/")[-1]
        if not p.exists():
            subprocess.run(["curl", "-fsSL", "--retry", "2", url, "-o", p], check=True)
        if hashlib.new("sha512" if k == "bun" else "sha256", p.read_bytes()).hexdigest() != hash:
            raise ValueError("Bad digest " + k)
        if k == "bun":
            import tarfile

            with tarfile.open(p, "r:gz") as archive:
                (member,) = [
                    m for m in archive if m.isfile() and m.name in ["package/bin/bun", "package/bun"]
                ]
                (dir / "bun").write_bytes(archive.extractfile(member).read())
                (dir / "bun").chmod(0o700)
        elif k == "hu" and mac:
            import shutil

            out = dir / "hugo-unpacked"
            subprocess.run(["pkgutil", "--expand-full", p, out], check=True)
            shutil.copy(next(f for f in out.rglob("hugo") if f.is_file()), dir / "hugo")
        else:
            subprocess.run(
                [
                    "tar",
                    "xzf",
                    p,
                    "-C",
                    dir,
                    *([{"zo": "zola", "hu": "hugo"}[k]] if k not in ("go", "sass") else []),
                ],
                check=True,
            )


if __name__ == "__main__":
    install(Path(sys.argv[1]), sys.argv[2])
