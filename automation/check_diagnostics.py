"""Check exported diagnostic rows for completeness. Full instrument replay runs on the collector."""
from collections import Counter
import itertools
import hashlib
import math
import re
from pathlib import Path

from automation.builds import verify
from tools.protocol import read, require
from tools.lab.spec import PACKAGES, WORKLOADS
from tools.lab.study import clock

CONTRACTS = {
    "linux-x64": "f11f448b35dc8bbe8835a1802b7be3c67cae3fafa9c89b1725c2a498571f9830",
    "linux-arm64": "f11f448b35dc8bbe8835a1802b7be3c67cae3fafa9c89b1725c2a498571f9830",
    "mac-x64": "ec47393e031cbce6a36da0339845d17f8b5076db24f06adc546ddafa14fa4529",
}


def sha(value):
    return bool(re.fullmatch("[a-f0-9]{64}",value))


def check_grid(path, data):
    device = path.parent.name
    require(data["ranked"] is False and data["contract"] == CONTRACTS[device], "wrong measurement contract")
    task, size, track, network = path.stem.split("-")
    require(task in WORKLOADS and size in {"small","medium","large"} and track in {"standard","optimized"}
            and network in {"local","mobile","broadband","constrained"}, "unknown workload")
    engines = ("chromium","firefox","webkit") if network=="local" else ("chromium",)
    expected = set(itertools.product(PACKAGES,engines))
    rows = data["rows"]
    require(len(rows)==len(expected)==data["conformance"]==data["measurements"]
            and {(r["tool"],r["engine"]) for r in rows}==expected,"wrong cohort")
    require(data["releases"]==7 and data["instrument_warnings"]==sum(bool(r["warnings"]) for r in rows),
            "wrong warning or build count")
    pin, = data["pins"]
    require(clock(pin["start"]) < clock(pin["stop"]) and all(map(sha,[pin["pin"],data["package_sha256"],data["replay"]])),
            "missing or invalid pins")
    for row in rows:
        require([row[k] for k in ("workload","scale","track","network","device")]==[task,size,track,network,device],
                "wrong cell")
        require(row["version"] and row["release"]["bytes"]>0 and row["actions"]>0 and row["diagnostics"]
                and sha(row["source"]) and sha(row["evidence"]), "missing readings")
        machine = data["machines"][device+"/"+row["engine"]]
        require(machine["browser"] and machine["device"]==device,"wrong machine")
    return len(rows)


def check_ecosystem(name, data):
    require(data["ranked"] is False, "diagnostic marked ranked")
    result = data["result"]
    if name=="builds":
        verify(result)
    elif name=="engine":
        require(result["expected"]==str(sum(i*13 % 997 for i in range(0,25000,7))),"wrong expected output")
        rows=result["measurements"]
        require(Counter((r["block"],r["tool"]) for r in rows)==Counter(itertools.product(
            range(1,7),("opon","opon-interpreter","node"))) and all(r["process_ms"]>0 for r in rows),"wrong CLI runs")
    elif name=="cli-matrix":
        from automation.cli_matrix import validate
        validate(result)
    elif name in ("http","compiled-http"):
        require(result["ranked"] is False and result["revision"]==data["github"]["revision"], "incorrect source")
        root = Path("automation/server")
        if name=="http":
            tools = ("express","fastify","hono")
            require(hashlib.sha256((root/"package-lock.json").read_bytes()).hexdigest()==result["lock"],
                    "dependency drift")
        else:
            tools = ("gin","go-net-http","axum","actix-web")
            require(result["go"] and result["rust"],"missing compiler versions")
            expected={k:hashlib.sha256((root/"compiled"/k).read_bytes()).hexdigest()
                      for k in ("go.mod","go.sum","Cargo.lock","Cargo.toml")}
            require(expected==result["locks"],"Go/Rust dependencies changed")
        rounds=result["rounds"]
        require(result["connections"]==8 and result["warmup"]==128, "load changed")
        orders=[tools[i:]+tools[:i] for i in range(len(tools))]
        orders.extend([seq[::-1] for seq in orders])
        require([(r["tool"],r["block"]) for r in rounds] ==
                [(tool,b) for b,order in enumerate(orders,1) for tool in order],"unbalanced HTTP cohort")
        for row in rounds:
            times=sorted(row["requestMs"])
            require(len(times)==row["valid"]==512 and row["invalidChecks"]==3 and row["elapsedMs"]>0
                    and all(math.isfinite(t) and t>0 for t in times),
                    "incomplete HTTP responses")
            require(times[math.ceil(.95*len(times))-1]==row["p95Ms"] and
                    math.isclose(512000/row["elapsedMs"],row["requestsPerSecond"]), "incorrect HTTP summary")
    elif name in ("native-cpu","webview-system"):
        renderer,window=name.split("-")
        require(result["rounds"] and result["backend_trace"]==f"renderer={renderer} window={window}",
                "wrong presentation backend")
    else:
        raise ValueError("Unknown result type")


def main():
    root=Path("results/diagnostics")
    for repeat in sorted((root/"repeats").glob("*")):
        require(re.fullmatch(r"(?:[0-9]+|intel-[0-9]{8}-[0-9]{6})", repeat.name), "unknown repeat")
        for path in repeat.glob("*/*.json"):
            data=read(path)
            if repeat.name.isdigit():
                gh=data["github"]
                require(str(gh["run"])==repeat.name and gh["job"] and gh["artifact"]
                        and sha(gh["artifact_digest"].removeprefix("sha256:"))
                        and re.fullmatch("[a-f0-9]{40}",gh["revision"]), "untraceable artifact")
            if path.parent.name in CONTRACTS:
                check_grid(path,data)
            elif path.parent.name=="ecosystem":
                check_ecosystem(path.stem,data)
            else:
                require(path.parent.name=="pilots","unknown repeat category")
    for device in CONTRACTS:
        n=warnings=0
        for path in sorted((root/device).glob("*.json")):
            data=read(path)
            n+=check_grid(path,data)
            warnings+=data["instrument_warnings"]
        print(device,n,"checks,",warnings,"affected by warnings")
    for path in (root/"ecosystem").glob("*.json"):
        check_ecosystem(path.stem,read(path))
    for path in root.rglob("pilots/*.json"):
        data=read(path)
        require(data["ranked"] is False and not data["issues"] and data["mode"]=="pilot"
                and data["engine"] in ("chromium","webkit","firefox")
                and data["slots"]==len(data["turns"])==98 and sha(data["sha256"])
                and Counter(t["tool"] for t in data["turns"])==Counter({k:14 for k in PACKAGES}),
                "incomplete pilot")
        turns=data["turns"]
        require(path.stem==data["workload"]+"-pilot-"+data["engine"]
                and data["workload"] in WORKLOADS and data["engine"] in ("chromium","firefox","webkit")
                and all(sha(data[k]) for k in ("receipt","plan","summary"))
                and all(not t["failed"] and t["metrics"] and t["diagnostics"] and t["session"]==1 for t in turns)
                and Counter((t["block"],t["position"]) for t in turns)==Counter(itertools.product(range(1,15),range(1,8)))
                and Counter((t["block"],t["tool"]) for t in turns)==Counter(itertools.product(range(1,15),PACKAGES)),
                "invalid pilot receipt or turn order")
        print(path.stem,len(turns),"verified pilot turns")


if __name__=="__main__":
    main()
