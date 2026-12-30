"""Install or verify Krate's static entry point. Run via the site npm scripts."""

import argparse
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.protocol import ROOT, require


def compiled_page():
    output = ROOT / "tools/renderer/.krate/rendered"
    files = {
        path.relative_to(output).as_posix()
        for path in output.rglob("*")
        if path.is_file() and ".krate" not in path.relative_to(output).parts
    }
    # Only the entry point is installed. Don't silently lose a future runtime chunk.
    require(files == {"index.html"}, f"Unexpected Krate output files: {sorted(files)}")
    page = (output / "index.html").read_bytes()
    require(b'name="krate-build"' in page and b'id="sheets"' in page, "Incomplete Krate build")
    return page


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--local", action="store_true")
    args = parser.parse_args()
    html = compiled_page()
    if args.local:
        from tools.local_site import build_local

        build_local(html=html)
        return
    destination = ROOT / "docs/index.html"
    if args.check:
        require(destination.read_bytes() == html, "Rebuild docs/index.html with npm --prefix tools/renderer run build")
    else:
        destination.write_bytes(html)
    print(destination)


if __name__ == "__main__":
    main()
