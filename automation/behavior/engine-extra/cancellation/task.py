import json
import subprocess

from checks import TOOLS, finish, one

version = subprocess.check_output(
    ["node", "-p", "process.versions.v8+' via Node '+process.version"], text=True
).strip()
one(
    "v8",
    version,
    "Execution interruption",
    "A tiny task requests cancellation through its native host callback in a private isolate. Check HasTerminated, clear the termination state and evaluate 6 × 7 in the same context.",
    "1:1:42",
    lambda t: t.run("node", "-e", f"require({json.dumps(str(TOOLS / 'task.node'))})"),
)
finish()
