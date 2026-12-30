"""Run one seven-entrant session on the dedicated Mac. Never promote its scores."""
import json
from pathlib import Path
import subprocess
import sys

FRAMEWORKS = ("astro", "krate", "next-js", "nuxt", "react-router", "sveltekit", "vite-react")


def collect(task, engine, out):
    # A full Notebook pilot takes over eight hours. Only exercise its short trace.
    mode = "smoke" if task == "workspace" else "pilot"
    out.mkdir()
    study = out / "study"

    def run(*args, capture=False):
        result = subprocess.run([sys.executable, "-B", "index", *args], check=True,
                                text=True, stdout=subprocess.PIPE if capture else None)
        if capture:
            return json.loads(result.stdout)

    pins = out / "pins.json"
    run("benchmark", study, "--framework", *FRAMEWORKS, "--workload", task,
        "--scale", "small", "--track", "standard", "--network", "local",
        "--engine", engine, "--seed", "421", "--mode", mode, "--install", "--execute", "--out", pins)
    pin = json.loads(pins.read_text())
    target = [study, "--pin", pin["pin"], "--receipts", pin["receipt"]]
    verification = run("verify", *target, capture=True)
    if verification["slots"] != 98 or (mode == "pilot" and verification["issues"]):
        raise ValueError("Incomplete session or failed instrument checks")
    archive = out / "evidence.zip"
    package = run("package", *target, "--out", archive, capture=True)
    run("verify-package", archive, "--pin", package["sha256"], "--directory", out / "report",
        "--out", out / "verified.json")
    result = dict(mode=mode, engine=engine, ranked=False, workload=task,
                  sha256=package["sha256"], **verification)
    (out / "summary.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    collect(sys.argv[1], sys.argv[2], Path(sys.argv[3]))
