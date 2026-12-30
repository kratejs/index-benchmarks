"""Rebuild the v0.1 feature and platform evidence catalogue from validated diagnostics."""
from collections import defaultdict
import json
from pathlib import Path

ROOT = Path("results/diagnostics")
VERSION = "breadth-0.1"

# Each entry has a stable requirement. Extra controls are unverified until a test exists.
WEB = {
    "content": "Direct links to static guide pages",
    "commerce": "Cart changes and order confirmation in the test app",
    "dashboard": "State updates and alert filtering",
    "data": "Sort, update and page through inventory",
    "dynamic": "User-specific server response preserved on hydration",
    "workspace": "Notebook editing, undo and restoration on reload",
}
BASIC = {
    "web": list(WEB.values()),
    "tooling": ["Package 1,000 existing HTML guides", "Repeat the build without changes", "Publish an edited guide"],
    "server": ["Route a record by path parameter", "Return the expected JSON and status", "Reject malformed and out-of-range record IDs"],
    "runtime": ["Start a command-line script", "Round-trip JSON", "Search strings", "Sort numbers"],
    "engine": ["Execute the arithmetic fixture and return the expected result"],
    "native": ["Launch the requested rendering backend", "Record input samples on a virtual display"],
}
PLANNED = {
    "web": ["Server-side form submission", "Error recovery on navigation", "Offline reopening", "Locale-aware routing"],
    "tooling": ["Rebuild a shared template", "Hot module updates", "Source maps"],
    "server": ["Streaming responses", "Cancellation", "WebSocket upgrade"],
    "runtime": ["Load a module graph", "File operations", "Report a failed process exit"],
    "engine": ["Module loading", "Promises and microtasks", "Language conformance suite"],
    "native": ["Save and reopen a document", "Clipboard round trip", "Keyboard navigation"],
}


def bounds(features, platforms, feature_total, platform_total):
    if not 0 <= features <= feature_total or not 0 <= platforms <= platform_total:
        raise ValueError("Invalid breadth denominator")
    if not features and not platforms:
        return None
    # Points describe verified coverage. Unknown cases can still close the gap to 100.
    return round(50 * (features / feature_total + platforms / platform_total), 1)


def build():
    targets = dict(json.loads(Path("suites/web/protocol.json").read_text())["devices"])
    targets["mac-x64"] = ["chromium", "firefox", "webkit"]
    web = [d+"/"+e for d,engines in targets.items() for e in engines]
    hosts = ["linux-x64", "linux-arm64", "mac-arm64", "mac-x64", "windows-x64"]
    catalogue = {}
    for key in BASIC:
        catalogue[key] = dict(features=BASIC[key]+PLANNED[key], platforms=web if key=="web" else hosts, records={})
    # Match the small Standard contract only, across all six applications.
    results = defaultdict(lambda: defaultdict(dict))
    for device in targets:
        for task in WEB:
            path=ROOT/device/(task+"-small-standard-local.json")
            if not path.exists():
                continue
            value=json.loads(path.read_text())
            if value["ranked"] is not False or value["conformance"]!=len(value["rows"]):
                raise ValueError("Incomplete grid")
            for row in value["rows"]:
                if row["device"]!=device or row["workload"]!=task or row["engine"] not in targets[device]:
                    raise ValueError("Wrong reference grid")
                if task=="dynamic" and row["verified_users"]<10:
                    raise ValueError("Unverified user responses")
                results[row["tool"]][device+"/"+row["engine"]][task]=str(path)
    for tool,envs in results.items():
        supported=[env for env,checks in envs.items() if set(checks)==set(WEB)]
        # One reference platform for functionality, all complete platforms for breadth.
        evidence=envs.get("linux-x64/chromium",{})
        catalogue["web"]["records"][tool]=dict(verified=[WEB[k] for k in evidence],platforms=sorted(supported),
            evidence=list(evidence.values()),partial={env:len(checks) for env,checks in envs.items() if env not in supported})

    for name in ("builds","http","compiled-http","cli-matrix","engine","native-cpu","webview-system"):
        path=ROOT/"ecosystem"/(name+".json")
        envelope=json.loads(path.read_text())
        if envelope["ranked"] is not False:
            raise ValueError("Wrong source")
        r=envelope["result"]
        if name=="builds":
            key,tools="tooling",r["builds"].keys()
        elif name in ("http","compiled-http"):
            key,tools="server",{v["tool"] for v in r["rounds"]}
        elif name=="cli-matrix":
            key="runtime"
            if set(r["tasks"])!={"launch","json","search","sort"}:
                raise ValueError("Wrong CLI checks")
            tools={"node-js" if v["host"]=="node" else v["host"] for v in r["tasks"]["launch"]["observations"]}
        elif name=="engine":
            key,tools="engine",["opon"]
        else:
            key,tools="native",["krate-native-cpu" if name=="native-cpu" else "krate-webview"]
            if not r["rounds"][0]["input"]["samples"]:
                raise ValueError("Missing samples")
        for tool in sorted(tools):
            catalogue[key]["records"][tool]=dict(verified=list(BASIC[key]),platforms=["linux-x64"],evidence=[str(path)],partial={})
    for group in catalogue.values():
        for record in group["records"].values():
            record["verifiedPoints"]=bounds(len(record["verified"]),len(record["platforms"]),
                                             len(group["features"]),len(group["platforms"]))
    return dict(version=VERSION,groups=catalogue)


if __name__=="__main__":
    Path("results/breadth.json").write_text(json.dumps(build(),indent=2,sort_keys=True)+"\n")
