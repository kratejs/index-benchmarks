"""Build a separate Linux verifier for native screenshot metadata. Keep all image bytes."""
from pathlib import Path
import shutil
import sys

source, dest = (Path(x).resolve() for x in sys.argv[1:])
sys.path.insert(0, str(source))
from tools.lab.package import source_files
from tools.lab.evidence import contract

if contract() != "e9d35d28b184b887ccd9e57343ed6502cfa4c5efc475274f16a9b036f27a52d1":
    raise SystemExit("Unexpected source contract. Review any update first.")
dest.mkdir(mode=0o700)
for path in source_files():
    target = dest / path.relative_to(source)
    target.parent.mkdir(exist_ok=True, parents=True)
    shutil.copyfile(path, target)

target = dest / "tools/lab/visual.py"
text = target.read_text()
anchor = '''                "unexpected PNG metadata",'''
replacement = '''                or (kind == b"bKGD" and length == 6 and max(struct.unpack(">HHH", value)) <= 255)
                or (kind == b"sBIT" and length == channels and all(1 <= v <= 8 for v in value)),
                f"unexpected PNG metadata {kind!r} ({length} bytes)",'''
anchor = 'b"cICP"),\n' + anchor
if text.count(anchor) != 1:
    raise SystemExit("Unexpected visual decoder layout")
target.write_text(text.replace(anchor, 'b"cICP")\n' + replacement))
