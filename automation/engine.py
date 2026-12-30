"""Small unranked CLI probe. Compare fresh processes and keep every observation."""
import json
import os
import platform
import subprocess
import time
from pathlib import Path

opon = "opon/target/release/opon"
commands = {"node":["node"], "opon":[opon], "opon-interpreter":[opon,"--no-jit"]}
expected = str(sum(i*13 % 997 for i in range(0,25000,7)))
records = []
orders = [("node","opon","opon-interpreter"), ("opon","opon-interpreter","node"),
          ("opon-interpreter","node","opon")]
for block, order in enumerate(orders + [row[::-1] for row in orders], 1):
    for tool in order:
        start = time.perf_counter_ns()
        p = subprocess.run([*commands[tool], "automation/engine.js"], capture_output=True, text=True,
                           timeout=30, check=True)
        elapsed = (time.perf_counter_ns()-start)/1e6
        if p.stdout.strip() != expected:
            raise ValueError("Wrong output from " + tool)
        records.append(dict(tool=tool,block=block,process_ms=elapsed))
report = dict(ranked=False, workload="JSON roundtrip, cold CLI including process startup",
              arch=platform.machine(),platform=platform.platform(),image=os.getenv("ImageVersion"),
              revision=os.getenv("GITHUB_SHA"),opon=subprocess.check_output(
                  ["git","-C","opon","rev-parse","HEAD"],text=True).strip(),
              node=subprocess.check_output(["node","--version"],text=True).strip(),
              expected=expected,measurements=records)
Path("engine.json").write_text(json.dumps(report,indent=2)+"\n")
print("Verified",len(records),"cold CLI probes. Unranked.")
