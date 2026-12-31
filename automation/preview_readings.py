"""Create descriptive summaries from the retained hosted diagnostics, without scoring."""
import json
from pathlib import Path
from statistics import median
import sys

ROOT = Path("results/diagnostics/ecosystem")
DATA = {}
COST_INPUTS = {}

def load(name):
    doc = json.loads((ROOT/(name+".json")).read_text())
    if doc["ranked"] is not False:
        raise ValueError("Wrong dataset")
    return doc["result"]

def record(group, tool, file, note, values):
    DATA[group+"/"+tool]=dict(source=file, note=note, facts=values)

def ms(n):
    return f"{n:,.2f} ms"

for tool, phases in load("builds")["builds"].items():
    clean, = (r for r in phases if r["phase"]=="clean" and r["pages"]==1000)
    COST_INPUTS["tooling/"+tool] = ["build",clean["elapsed_ms"]]
    record("tooling",tool,"builds","One Linux build per phase. The guides already existed as HTML. Timing excludes package installation.",
           [[label,ms(row["elapsed_ms"])] for row,label in zip(phases,["Clean build","Warm build","Edited build"])])
for tool in ("express","fastify","hono","axum","actix-web","gin","go-net-http"):
    file="http" if tool in ("express","fastify","hono") else "compiled-http"
    rows = [r for r in load(file)["rounds"] if r["tool"]==tool]
    COST_INPUTS["server/"+tool] = ["throughput",median(r["requestsPerSecond"] for r in rows)]
    record("server",tool,file,f"Medians across {len(rows)} runs with eight connections. The client shared the Linux host. The Node and compiled servers ran in separate jobs, so their timings cannot establish a ranking.",
           [["Valid requests",f"{sum(r['valid'] for r in rows):,}"],
            ["Request p95",ms(median(r["p95Ms"] for r in rows))],
            ["Throughput",f"{median(r['requestsPerSecond'] for r in rows):,.0f} req/s"]])
for tool in ("node","opon","deno","bun"):
    tasks=load("cli-matrix")["tasks"]
    key = "node-js" if tool=="node" else tool
    COST_INPUTS["runtime/"+key] = ["process",median(r["process_ms"] for r in tasks["json"]["observations"] if r["host"]==tool)]
    record("runtime",key,"cli-matrix",
           "Median of eight fresh processes per task on Linux. Each time includes starting the executable.",
           [[name,ms(median(r["process_ms"] for r in tasks[key]["observations"] if r["host"]==tool))]
            for key,name in (("launch","Launch"),("json","JSON"),("search","Search"),("sort","Sort"))])
for tool,name in [("krate-native-cpu","native-cpu"),("krate-webview","webview-system")]:
    data=load(name)
    record("native",tool,name,"One Linux development capture on a virtual display. Input samples show that the test exercised the interface.",
           [["Renderer",data["renderer"]],["Window",data["window"]],["Input samples",str(len(data["rounds"][0]["input"]["samples"]))]])
record("engine","opon","engine","The test included Node as a control. This is a process-level check and cannot isolate engine performance.",
       [["Default mode","6 runs"],["Interpreter only","6 runs"],["Correct outputs","12 of 12"]])
# Request CPU time from the server app and loopback throughput use different units.
# They inform separate scenarios and are never combined or scored.
pilot=json.loads(Path("results/pilot.json").read_text())["workloads"]["dynamic"]["results"]
for product in json.loads(Path("data/roster.json").read_text())["tools"]:
    tool=product["id"]
    if "server" in product["tabs"] and tool in pilot:
        COST_INPUTS["server/"+tool]=["cpu",pilot[tool]["metrics"]["server_cpu_ms"]]
dest=Path("results/web/checks.js")
text="const diagnosticReadings="+json.dumps(DATA,sort_keys=True,indent=2,ensure_ascii=False)+";\n"
text+="const costInputs="+json.dumps(COST_INPUTS,sort_keys=True,indent=2)+";\n"
# Link only to files that passed the retained diagnostics check on this branch.
browser={}
for device in ("linux-x64", "linux-arm64", "mac-x64"):
    entries={}
    for path in sorted((ROOT.parent/device).glob("*.json")):
        grid=json.loads(path.read_text())
        if grid["ranked"] is not False or grid["conformance"]!=len(grid["rows"]):
            raise ValueError("Incomplete grid")
        entries[path.stem]=[grid["conformance"],grid["instrument_warnings"]]
    browser[device]=entries
text+="const browserChecks="+json.dumps(browser,sort_keys=True,indent=2)+";\n"
sys.path.insert(0,str(Path.cwd()))
from automation.quality.audit import PRACTICES, VERSION
quality={}
for path in sorted((Path("results/quality")/VERSION).glob("*.json")):
    record=json.loads(path.read_text())
    quality[path.stem]={k:record[k] for k in ("source","result","example","practices","version","parsers")}
    quality[path.stem]["files"]={"parsed":record["summary"]["files"],"eligible":record["summary"]["eligible"]}
text+="const reviewPractices="+json.dumps(list(PRACTICES))+";\n"
text+="const experienceData="+Path("data/developer-experience.json").read_text().strip()+";\n"
text+="const qualityReadings="+json.dumps(quality,sort_keys=True,indent=2)+";\n"
text+="const breadthData="+Path("results/checklist.json").read_text().strip()+";\n"
if "--check" in sys.argv:
    if dest.read_text()!=text:
        raise SystemExit("Regenerate results/web/checks.js from the retained results")
else:
    dest.write_text(text)
