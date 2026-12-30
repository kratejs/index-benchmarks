"""Create an Intel-only working copy for diagnostics. The archived collector stays byte-identical."""
import platform
import shutil
import sys
from pathlib import Path

source, dest = (Path(x).resolve() for x in sys.argv[1:])
if (platform.system(), platform.machine()) != ("Darwin", "x86_64"):
    raise SystemExit("Expected Intel macOS")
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

for name, anchor, extra in (
    ("tools/lab/machine.py", '        ("Darwin", "arm64"): "mac-arm64",',
     '        ("Darwin", "x86_64"): "mac-x64",'),
    ("tools/lab/external.py", '    "mac-arm64": ("Darwin", "arm64"),',
     '    "mac-x64": ("Darwin", "x86_64"),'),
    ("suites/web/protocol.json", '    "mac-arm64": ["chromium","webkit","firefox","safari"],',
     '    "mac-x64": ["chromium","webkit","firefox"],'),
):
    target = dest / name
    text = target.read_text()
    if text.count(anchor) != 1:
        raise SystemExit("Unexpected source layout in " + name)
    target.write_text(text.replace(anchor, anchor + "\n" + extra))

# A macOS process snapshot can span the teardown of a short-lived launcher.
# Require two matching, unambiguous snapshots before taking any measurements.
target = dest / "tools/lab/browser.py"
anchor = '''            after = descendants()
            new = set(after) - set(before)
            candidates = [p for i, p in after.items() if i in new and p.ppid() not in new]
            require(len(candidates) == 1, "ambiguous browser process boundary")
            pid = candidates[0].pid'''
replacement = '''            import psutil
            import time

            previous = None
            for _ in range(12):
                try:
                    after = descendants()
                    new = set(after) - set(before)
                    roots = [p for i, p in after.items() if i in new and p.ppid() not in new]
                    candidate = roots[0] if len(roots) == 1 and roots[0].ppid() in before else None
                    if candidate is not None and candidate == previous and candidate.is_running():
                        pid = candidate.pid
                        break
                    previous = candidate
                except psutil.NoSuchProcess:
                    previous = None
                time.sleep(0.05)
            else:
                raise ValueError(f"ambiguous browser process boundary ({engine})")'''
text = target.read_text()
if text.count(anchor) != 1:
    raise SystemExit("Unexpected browser process detector layout")
target.write_text(text.replace(anchor, replacement))
