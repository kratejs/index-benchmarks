"""Export compact diagnostics after replay. Omit screenshots and private local paths."""
import hashlib
import json
from pathlib import Path
import sys

def digest(data):
    return hashlib.sha256(data).hexdigest()

def export(summary, verified, page, archive_hash):
    report = json.JSONDecoder().raw_decode(page.split('<script>window.indexOverview=', 1)[1])[0]["report"]
    if summary["ranked"] is not False or archive_hash != summary["package_sha256"]:
        raise ValueError("Wrong package or ranking flag")
    if any(report[key] != value for key,value in summary.items() if key != "package_sha256"):
        raise ValueError("Report differs from verified summary")
    pin, = summary["pins"]
    if verified["manifest"] != dict(kind="checks",pins=[pin["pin"]]):
        raise ValueError("Wrong replay pin")
    rows = report["rows"]
    if len(rows)!=summary["conformance"] or any(r["run"]!=pin["pin"] or r["trace"]!="short" for r in rows):
        raise ValueError("Trace mismatch")
    machines = {name:{k:host[k] for k in ("device","system","os","architecture","engine","browser")}
                for name,host in summary["machines"].items()}
    return dict(summary, machines=machines, replay=verified["report"],
                rows=[{k:r[k] for k in ("tool","version","engine","workload","scale","track","network",
                    "device","release","warnings","diagnostics","actions","verified_users","source","evidence")} for r in rows])

def read_grid(base):
    return export(json.loads((base/"summary.json").read_text()),json.loads((base/"verified.json").read_text()),
                  (base/"report/index.html").read_text(),digest((base/"evidence.zip").read_bytes()))

if __name__=="__main__":
    print(json.dumps(read_grid(Path(sys.argv[1])), allow_nan=False, separators=(",",":")))
