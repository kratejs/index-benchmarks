"""Plan a single campaign action. Never execute a command or infer a missing pin."""

from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tools.protocol import digest, read, require
from tools.study import private_target

from . import campaign, study
from .spec import seed_for


def completed_sessions(root, plan, pin, receipts, now):
    """Check continuity of a partial run before offering another entire session."""
    require(
        type(receipts) is list and len(receipts) <= len(plan["schedule"]["orders"]), "invalid receipt count"
    )
    expected = {f"session-{i + 1}" for i in range(len(receipts))}
    require(
        {d.name for d in root.glob("session-*")} == expected,
        "missing receipt or interrupted session. Retain the attempt and register a fresh run if incomplete",
    )
    last = study.clock(plan["created"])
    require(last <= now, "future plan")
    for i, saved in enumerate(receipts, 1):
        folder = root / f"session-{i}"
        require({p.name for p in folder.iterdir()} == {"receipt.json", "evidence"}, "interrupted session")
        receipt = read(folder / "receipt.json")
        require(
            digest(receipt) == saved
            and receipt["plan"] == pin
            and study.digest_tree(folder / "evidence") == receipt["evidence"],
            "session receipt mismatch",
        )
        start, stop = study.clock(receipt["start"]), study.clock(receipt["stop"])
        require(
            last <= start < stop <= now and (i == 1 or last.date() < start.date()), "invalid session dates"
        )
        last = stop
    return last.date() + timedelta(days=1) if receipts else None


def prepare_command(queue_path, pin, key, job, root, dependencies, pilot=None):
    mode = "study" if pilot else "pilot"
    destination = root / key / mode
    require(
        not destination.exists() and not destination.is_symlink(),
        f"existing {mode} directory for {key}. Supply its current progress or retain it and use fresh paths",
    )
    external = job["adapter"] == "external"
    cmd = ["./index", "stage-device" if external else "prepare", str(destination)]
    cmd += ["--job", str(queue_path), pin, key, "--mode", mode, "--seed", str(seed_for(pin, key, mode))]
    if not external:
        cmd += ["--framework", *job["ids"], "--engine", job["engine"]]
        for field in ("workload", "scale", "track", "network"):
            cmd += ["--" + field, job["config"][field]]
    if pilot:
        cmd += [
            "--pilot",
            pilot["study"],
            "--pilot-pin",
            pilot["pin"],
            "--pilot-receipt",
            pilot["receipts"][0],
        ]
    cmd += ["--dependencies", str(dependencies)] if dependencies else ["--install"]
    return dict(cell=key, action=cmd[1], mode=mode, argv=[*cmd, "--execute"])


def next_action(queue_path, pin, device, root, progress, dependencies=None):
    """Use explicit, independently retained references. Never discover pins in a writable run tree."""
    private_target(root)
    queue = read(queue_path)
    require(digest(queue) == pin, "wrong queue pin")
    campaign.validate_queue(queue)
    jobs = {k: j for k, j in queue["jobs"].items() if j["device"] == device}
    require(
        jobs and type(progress) is dict and progress.keys() <= jobs.keys(), "choose one registered device"
    )
    now = datetime.now(timezone.utc)
    counts = Counter()
    returns, finished, deferred, choices = {}, {}, {}, []
    for key, job in jobs.items():
        ref = progress.get(key)
        if not job["runnable"]:
            require(key not in progress, "progress for excluded job")
            counts["excluded"] += 1
            continue
        if key not in progress:
            counts["new"] += 1
            choices.append((3, key, None))
            continue
        require(
            type(ref) is dict and set(ref) == {"study", "pin", "receipts"} and type(ref["study"]) is str,
            "expected study path, plan pin and receipt list",
        )
        folder = Path(ref["study"])
        private_target(folder)
        plan = study.validate_plan(folder, ref["pin"])
        campaign.validate_binding(queue, key, plan, pin)
        mode, receipts = plan["mode"], ref["receipts"]
        require(mode in ("pilot", "study"), "a smoke test cannot advance a campaign")
        earliest = completed_sessions(folder, plan, ref["pin"], receipts, now)
        if len(receipts) == len(plan["schedule"]["orders"]):
            plan, report = study.verify(folder, ref["pin"], receipts)
            require(not report["issues"], "retain the failed attempt and register a fresh run")
            if mode == "pilot":
                counts["pilot_complete"] += 1
                choices.append((2, key, ref))
            else:
                counts["complete"] += 1
                finished[key] = (plan, report)
                returns[key] = ref
        elif earliest and earliest > now.date():
            counts["waiting"] += 1
            deferred[key] = earliest.isoformat()
        else:
            counts["ready"] += 1
            local = job["adapter"] == "local"
            action = dict(
                cell=key,
                mode=mode,
                session=len(receipts) + 1,
                action="collect" if local else "acquire-device",
            )
            if local:
                action["argv"] = ["./index", "collect", str(folder), "--pin", ref["pin"], "--execute"]
            choices.append((0 if mode == "study" else 1, key, action))
    if finished:
        campaign.check_returns(queue, finished)
    action = None
    if choices:
        priority, key, data = min(choices, key=lambda item: item[0])
        action = (
            data
            if priority < 2
            else prepare_command(queue_path, pin, key, jobs[key], root, dependencies, data)
        )
    return dict(
        queue=pin, device=device, counts=dict(counts), next=action, earliest_utc=deferred, returns=returns
    )
