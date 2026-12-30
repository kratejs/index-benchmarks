"""One bounded sweep of Intel web diagnostics and balanced pilots. No remote input."""
import datetime as dt
import fcntl
import json
import os
import plistlib
import shutil
import subprocess
import sys
from imac import BASE, TASKS, EXPECTED, run_collector

ROOT = BASE / "sweep-20261230"
LABEL = "org.kratejs.index.sweep"
STATUS = ROOT / "status.json"
PLIST = ROOT / (LABEL + ".plist")
CWD = BASE / "intel-v2"
ENV = dict(HOME=str(BASE/"home"), LANG="en_US.UTF-8", PYTHONNOUSERSITE="1",
           PATH=f"{BASE}/python/bin:{BASE}/node/bin:/usr/bin:/bin:/usr/sbin:/sbin",
           PLAYWRIGHT_BROWSERS_PATH=str(BASE/"browsers"), npm_config_cache=str(BASE/"cache/npm"),
           TMPDIR=os.getenv("TMPDIR", "/tmp"))

def plan():
    for scale in ("small", "medium", "large"):
        for track in ("standard", "optimized"):
            for task in TASKS:
                yield f"{task}-{scale}-{track}", [BASE/"sweep_grid.py", task, "--scale", scale, "--track", track]
        if scale == "small":
            for task in TASKS[:-1]:
                yield task+"-pilot-chromium", [BASE/"balanced.py", task, "chromium"]

def now():
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")

def save(state):
    temp = STATUS.with_suffix(".new")
    temp.write_text(json.dumps(state,indent=2)+"\n")
    temp.replace(STATUS)

def run():
    state = json.loads(STATUS.read_text()) if STATUS.exists() else dict(start=now(),items={},ranked=False)
    if state.get("complete") or (ROOT/"pause").exists():
        return
    with (BASE/"agent.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        check = subprocess.check_output([BASE/"python/bin/python","-B","index","describe"],cwd=CWD,env=ENV)
        if json.loads(check)["contract"] != EXPECTED:
            raise RuntimeError("Collector changed")
        items = state["items"]
        # Retry each failed integration grid once, never individual entrants or pilot turns.
        jobs = list(plan())
        repeats = [(key,params) for key,params in jobs if "pilot" not in key]
        waiting = [pair for pair in repeats if items.get(pair[0],{}).get("state")=="failed"]
        for name,args in waiting + jobs + repeats:
            earlier = None
            if name in items and items[name]["state"]=="failed" and "pilot" not in name and "earlier_failure" not in items[name]:
                if (ROOT/"pause").exists() or shutil.disk_usage(BASE).free < 20*2**30:
                    return
                old=ROOT/name
                saved=ROOT/"incomplete"
                saved.mkdir(exist_ok=True)
                if old.exists():
                    old.rename(saved/name)
                log_path=ROOT/(name+".log")
                if log_path.exists():
                    log_path.rename(saved/log_path.name)
                earlier=items.pop(name)
            if name in items:
                if items[name]["state"] == "running":
                    items[name].update(state="interrupted",stop=now())
                    save(state)
                continue
            if (ROOT/"pause").exists() or shutil.disk_usage(BASE).free < 20*2**30:
                return
            path = ROOT/name
            entry = items[name] = dict(start=now(),state="running")
            if earlier:
                entry["earlier_failure"]=earlier
            save(state)
            try:
                if name in ("dashboard-small-standard","content-small-standard"):
                    for meta in sorted((BASE/"history").glob("*-"+name.split("-")[0]+".json"),reverse=True):
                        m = json.loads(meta.read_text())
                        if m["state"]=="verified" and m["collector"]==EXPECTED and m.get("checks")==21 and m["date"]==state["start"][:10]:
                            shutil.copytree(BASE/"runs"/m["directory"],path)
                            entry["from"]=m["directory"]
                            break
                if not path.exists():
                    with (ROOT/(name+".log")).open("x") as log:
                        run_collector([*args,path], CWD, ENV, log)
                result=json.loads((path/"summary.json").read_text())
                if result["ranked"] or not (path/"verified.json").is_file():
                    raise ValueError("unverified evidence")
                entry.update(state="verified",checks=result.get("conformance",0),
                             turns=result.get("slots",0),warnings=result.get("instrument_warnings",0))
            except Exception as exc:
                entry.update(state="failed",reason=str(exc))
            entry["stop"]=now()
            save(state)
        state.update(complete=True,stop=now())
        save(state)

if __name__ == "__main__":
    os.umask(0o077)
    if sys.argv[1:] == ["--install"]:
        ROOT.mkdir()
        log=str(ROOT/"agent.log")
        with PLIST.open("xb") as f:
            plistlib.dump(dict(Label=LABEL,ProgramArguments=[str(BASE/"python/bin/python"),"-B",str(BASE/"sweep.py")],
                               ProcessType="Interactive",RunAtLoad=True,StartInterval=600,
                               StandardOutPath=log,StandardErrorPath=log),f)
        subprocess.run(["launchctl","bootstrap",f"gui/{os.getuid()}",PLIST],check=True)
    else:
        run()
        if STATUS.exists() and json.loads(STATUS.read_text()).get("complete"):
            subprocess.run(["launchctl","bootout",f"gui/{os.getuid()}/{LABEL}"])
