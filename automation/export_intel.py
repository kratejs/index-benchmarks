"""Emit only finished evidence from a local sweep. Keep the raw Mac profiles on this host."""
from pathlib import Path
import json
import subprocess
import sys
from export_grid import digest, read_grid

def export_session(folder):
    root=Path(__file__).resolve().parent
    summary=json.loads((folder/"summary.json").read_text())
    pins=json.loads((folder/"pins.json").read_text())
    if digest((folder/"evidence.zip").read_bytes())!=summary["sha256"] or not (folder/"verified.json").is_file():
        raise ValueError("Wrong session archive")
    raw=subprocess.check_output([sys.executable,"-B","index","reproduce",folder/"study","--pin",pins["pin"],
                                 "--receipts",pins["receipt"]],cwd=root/"intel-v2")
    report=json.loads(raw)
    if report["mode"]!="pilot" or report["issues"] or len(report["diagnostic_rows"])!=98:
        raise ValueError("Session unqualified")
    return dict(summary,receipt=pins["receipt"],turns=report["diagnostic_rows"])

def main():
    directory=Path(sys.argv[1]).resolve()
    seen=set(sys.argv[2:])
    items=json.loads((directory/"status.json").read_text())["items"]
    for name,item in items.items():
        if item["state"]!="verified" or name in seen:
            continue
        path=directory/name
        result=export_session(path) if item.get("turns") else read_grid(path)
        print(json.dumps([name,result],allow_nan=False,separators=(",",":")))

if __name__=="__main__":
    main()
