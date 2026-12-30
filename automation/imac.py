"""User LaunchAgent for the dedicated Intel checkout. No public runner or remote job intake."""
import datetime as dt
import fcntl
import json
import os
from pathlib import Path
import plistlib
import re
import shutil
import signal
import subprocess
import sys
import time

BASE = Path(__file__).resolve().parent
LABEL = "org.kratejs.index.benchmarks"
PLIST = Path.home() / "Library/LaunchAgents" / (LABEL + ".plist")
RUNS = BASE / "runs"
TASKS = ("dashboard", "content", "commerce", "data", "dynamic", "workspace")
EXPECTED = "ec47393e031cbce6a36da0339845d17f8b5076db24f06adc546ddafa14fa4529"


def save(name, record):
    path = BASE / name
    tmp = path.with_suffix(".new")
    tmp.write_text(json.dumps(record, indent=2) + "\n")
    tmp.replace(path)


def install():
    if BASE != Path.home() / "Library/Application Support/IndexBench":
        raise SystemExit("Install the scripts in the dedicated Intel directory first")
    PLIST.parent.mkdir(exist_ok=True, parents=True)
    config = dict(Label=LABEL, ProgramArguments=[str(BASE / "python/bin/python"), "-B", str(BASE / "imac.py")],
                  StartCalendarInterval=dict(Hour=2, Minute=17), StartInterval=1800, RunAtLoad=True,
                  ProcessType="Interactive",
                  StandardOutPath=str(BASE / "logs/agent.log"), StandardErrorPath=str(BASE / "logs/agent.log"))
    with PLIST.open("xb") as out:
        plistlib.dump(config, out)
    subprocess.run(["/bin/launchctl", "bootstrap", f"gui/{os.getuid()}", PLIST], check=True)


def idle():
    data = subprocess.check_output(["/usr/sbin/ioreg", "-c", "IOHIDSystem"], text=True)
    match = re.search(r'"HIDIdleTime"\s*=\s*(\d+)', data)
    return bool(match and int(match[1]) >= 600 * 10**9)


def scheduled(now, prior, manual):
    return manual or ((now.hour, now.minute) >= (2, 17) and prior.get("date") != str(now.date()) and idle())


def run_collector(args, cwd, env, log, *, unattended=False):
    cmd = ["/usr/bin/caffeinate", "-i", BASE / "python/bin/python", "-B", *args]
    proc = subprocess.Popen(cmd, cwd=cwd, env=env, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
    deadline = time.monotonic() + 5400
    try:
        while proc.poll() is None:
            try:
                proc.wait(timeout=30)
            except subprocess.TimeoutExpired:
                if time.monotonic() >= deadline:
                    raise TimeoutError("Exceeded 90 minutes")
                if unattended and not idle():
                    raise InterruptedError("User activity detected during balanced session")
    except BaseException:
        if proc.poll() is None:
            os.killpg(proc.pid, signal.SIGINT)
            try:
                proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait()
        raise
    if proc.returncode:
        raise RuntimeError(f"Collector exited {proc.returncode}. See {Path(log.name).name}")


def tick():
    now = dt.datetime.now().astimezone()
    day = str(now.date())
    manual = BASE / "run-now"
    state = BASE / "status.json"
    prior = json.loads(state.read_text()) if state.exists() else {}
    forced = manual.exists()
    if not scheduled(now, prior, forced):
        return
    if forced:
        manual.unlink()
    if shutil.disk_usage(BASE).free < 10 * 2**30:
        raise SystemExit("Less than 10 GiB free, skipping")
    task = TASKS[(TASKS.index(prior["workload"]) + 1) % len(TASKS)] if prior else TASKS[0]
    sequence = prior.get("sequence", TASKS.index(task) - 1) + 1
    engine = ("chromium", "firefox", "webkit")[(sequence // len(TASKS)) % 3]
    folder = RUNS / (now.strftime("%Y%m%d-%H%M%S-") + task)
    info = dict(date=day, workload=task, start=now.isoformat(), directory=folder.name, ranked=False,
                state="running", collector=EXPECTED, sequence=sequence)
    save("status.json", info)
    env = dict(HOME=str(BASE / "home"), LANG="en_US.UTF-8", PYTHONNOUSERSITE="1",
               PATH=f"{BASE}/python/bin:{BASE}/node/bin:/usr/bin:/bin:/usr/sbin:/sbin",
               PLAYWRIGHT_BROWSERS_PATH=str(BASE / "browsers"), npm_config_cache=str(BASE / "cache/npm"),
               TMPDIR=os.environ.get("TMPDIR", "/tmp"))
    cmd = [str(BASE / "python/bin/python"), "-B"]
    cwd = BASE / "intel-v2"
    log = BASE / "logs" / (folder.name + ".log")
    try:
        check = subprocess.check_output(cmd + ["index", "describe"], cwd=cwd, env=env, timeout=60)
        if json.loads(check)["contract"] != EXPECTED:
            raise ValueError("Collector changed. Review the local pin before running.")
        with log.open("x") as f:
            run_collector([BASE / "web.py", task, folder], cwd, env, f)
        summary = json.loads((folder / "summary.json").read_text())
        if summary["contract"] != EXPECTED or summary["ranked"] or not (folder / "verified.json").is_file():
            raise ValueError("Unverified output")
        info.update(state="verified", checks=summary["conformance"], warnings=summary["instrument_warnings"])
        info["balanced"] = "skipped"
        # Catch-up probes can run throughout the day. Only start a longer session before 05:00.
        if not forced and dt.datetime.now().hour < 5 and idle() and shutil.disk_usage(BASE).free >= 10 * 2**30:
            info.update(balanced="running", engine=engine)
            save("status.json", info)
            try:
                with log.open("a") as f:
                    run_collector([BASE / "balanced.py", task, engine, folder / "balanced"],
                                  cwd, env, f, unattended=True)
                session = json.loads((folder / "balanced/summary.json").read_text())
                info.update(balanced="verified", mode=session["mode"], slots=session["slots"])
            except Exception as exc:
                info.update(balanced="failed", session_error=str(exc))
                raise
    except Exception as exc:
        if info["state"] == "running":
            info.update(state="failed", error=str(exc))
        raise
    finally:
        info["stop"] = dt.datetime.now().astimezone().isoformat()
        save("status.json", info)
        save("history/" + folder.name + ".json", info)
        if info["state"] == "verified":
            save("last-verified.json", info)
        print(info, flush=True)
        # Only prune runs owned by this agent. Preserve the initial acceptance test.
        for record in sorted((BASE / "history").glob("*.json"))[:-14]:
            if re.fullmatch(r"\d{8}-\d{6}-[a-z]+",record.stem):
                old = RUNS / record.stem
                if old.is_dir() and not old.is_symlink():
                    shutil.rmtree(old)
                (BASE / "logs" / (record.stem + ".log")).unlink(missing_ok=True)
                record.unlink()


if __name__ == "__main__":
    os.umask(0o077)
    if sys.argv[1:] == ["--install"]:
        install()
    else:
        (BASE / "history").mkdir(exist_ok=True)
        with (BASE / "agent.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            tick()
