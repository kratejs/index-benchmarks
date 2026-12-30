"""Run the pinned, unranked smoke grid for one workload and verify the evidence."""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

WORKLOADS = ("dashboard", "content", "commerce", "data", "dynamic", "workspace")
ENGINES = ("chromium", "firefox", "webkit")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", choices=WORKLOADS)
    parser.add_argument("output", type=Path)
    parser.add_argument("--scale", choices=["small","medium","large"], default="small")
    parser.add_argument("--track", choices=["standard","optimized"], default="standard")
    parser.add_argument("--network", choices=["local","mobile","constrained","broadband"], default="local")
    parser.add_argument("--engines", nargs="+", choices=ENGINES, default=ENGINES)
    args = parser.parse_args()
    if sys.platform == "darwin" and args.task == "dynamic" and args.scale == "large":
        # Only the collector process and its children need the loopback sockets.
        import resource
        soft, hard = resource.getrlimit(resource.RLIMIT_NOFILE)
        if soft != resource.RLIM_INFINITY and soft < 2048:
            limit = 2048 if hard == resource.RLIM_INFINITY else min(2048, hard)
            resource.setrlimit(resource.RLIMIT_NOFILE, (limit, hard))
            print(f"Large loopback grid · open file limit {soft} → {limit}", flush=True)
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    grid = out / "grid"

    def run(*command):
        subprocess.run([sys.executable, "-B", "index", *command], check=True)

    run("check-apps", grid, "--workloads", args.task, "--scales", args.scale, "--tracks", args.track,
        "--network", args.network, "--engines", *args.engines, "--probe", "--install", "--execute", "--out", out / "pin.json")
    pin = json.loads((out / "pin.json").read_text())
    if pin["ranked"] is not False or pin["conformance"] != 7 * len(args.engines):
        raise ValueError("Unexpected check count or ranking status")
    run("verify-apps", "--run", grid, pin["sha256"], "--directory", out / "report",
        "--package", out / "evidence.zip", "--out", out / "summary.json")
    summary = json.loads((out / "summary.json").read_text())
    run("verify-package", out / "evidence.zip", "--pin", summary["package_sha256"],
        "--out", out / "verified.json")
    text = (f"**{args.task}** · {pin['conformance']} verified checks · "
            f"{summary['instrument_warnings']} instrument warnings · unranked")
    print(text)
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as f:
            print(text, file=f)


if __name__ == "__main__":
    main()
