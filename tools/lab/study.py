"""Pre-register before timing. Separate app generation, timed evidence and offline replay."""

from __future__ import annotations

import math
import secrets
import shutil
import time
from datetime import datetime, timezone
from itertools import pairwise

from tools.protocol import digest, read, require, sha
from tools.study import file_hash, private_target, write

from .analysis import analyze, plan_size
from .apps import check_provenance, compile_project, project, provenance, source_digest
from .browser import ENGINES, launch
from .calibration import LIMITS, calibrate, examine, host_limits
from .conformance import acceptance, challenge_hash, expected_views, inspect
from .evidence import contract, method, releases, retain
from .external import adapter, check_machine
from .hosting import deployment, manifest, serve
from .machine import identity, quality, utc
from .measurement import measure, navigation, reduce_record, warmup
from .spec import (
    PACKAGES,
    RUN,
    SPEC,
    configuration,
    cycle_length,
    entrants,
    rotations,
    seed_for,
)

CONFLICTS = {"krate": ["lksslbh"]}
MODES = ("smoke", "pilot", "study")


def digest_tree(root):
    require(root.is_dir() and not root.is_symlink(), "missing sources")
    entries = {}
    for path in sorted(root.rglob("*")):
        require(not path.is_symlink(), "unexpected link in source or evidence")
        if path.is_file():
            entries[path.relative_to(root).as_posix()] = file_hash(path)
    require(entries, "empty directory")
    return digest(entries)


def materialize(root, ids, config):
    private_target(root)
    ids = entrants(ids, config, minimum=1)
    root.mkdir(mode=0o700, parents=True, exist_ok=False)
    for tool in ids:
        project(root / "implementations" / tool, tool, config)


def design(ids, seed, mode, pilot=None, precision=2, *, sessions=None):
    n = len(ids)
    require(mode in MODES and type(seed) is int and 0 <= seed < 2**53, "invalid mode or seed")
    if sessions is not None:
        require(
            mode == "study" and type(sessions) is int and RUN["minimum_sessions"] <= sessions <= 30,
            "study sessions must be an integer between 3 and 30",
        )
    if mode == "study":
        require(pilot is not None, "a qualified separate pilot is required")
        size = plan_size(pilot, precision, sessions or RUN["minimum_sessions"])
        blocks = size["blocks_per_session"]
        sessions = size["sessions"]
    else:
        require(pilot is None, "pilot is only used to size a study")
        length = cycle_length(n)
        blocks = length if mode == "smoke" else math.ceil(RUN["minimum_blocks"] / length) * length
        sessions = 1
        size = dict(blocks_per_session=blocks, sessions=sessions)
    require(sessions <= 30 and blocks <= 512, "requested precision exceeds capacity, redesign the pilot")
    return dict(
        size=size, orders=[rotations(ids, blocks, seed_for(seed, "order", i)) for i in range(sessions)]
    )


def pilot_evidence(pilot, mode, ids, config, engine, seed, precision):
    if mode != "study":
        require(pilot is None, "unexpected pilot")
        return None
    require(pilot, "a separate pilot and both pins are required")
    pilot_root, pilot_pin, pilot_receipt = pilot
    require(read(pilot_root / "plan.json")["mode"] == "pilot", "expected a pilot")
    first, report = verify(pilot_root, pilot_pin, [pilot_receipt])
    require(
        first["config"] == config
        and first["ids"] == ids
        and first["engine"] == engine
        and first["seed"] != seed
        and not report["issues"],
        "different conditions, reused seed, or failed pilot",
    )
    return dict(
        pin=pilot_pin,
        receipt=pilot_receipt,
        rows=report["rows"],
        precision=precision,
        baseline=report["calibrations"][0],
        machine=first["machine"],
        contract=first["contract"],
        finished=report["finished"],
        challenge=first["challenge"],
        instrument=first["instrument"],
    )


def register(
    root,
    ids,
    config,
    *,
    mode,
    seed,
    engine,
    queue,
    challenge,
    builds,
    machine,
    pilot,
    schedule,
    acquisition="local",
):
    plan = dict(
        version=SPEC["version"],
        queue=queue,
        method=method(),
        pins=releases(),
        contract=contract(),
        adapter=acquisition,
        instrument=("local" if acquisition == "local" else read(root / "adapter.json")["runner_sha256"]),
        created=utc(),
        ids=ids,
        config=config,
        engine=engine,
        mode=mode,
        seed=seed,
        challenge=challenge,
        builds=builds,
        machine=machine,
        limits=LIMITS,
        host_limits=host_limits(pilot["baseline"] if pilot else None),
        pilot=pilot,
        schedule=schedule,
        conformance=digest_tree(root / "conformance"),
        conflict={k: CONFLICTS[k] for k in ids if k in CONFLICTS},
        tuning=SPEC["tracks"][config["track"]],
        retry="Retain all attempts. Re-register the complete study.",
    )
    write(root / "plan.json", plan)
    pin = digest(plan)
    validate_plan(root, pin)
    return pin


def build_projects(
    root, ids, config, *, mode, engine, seed, install, dependencies, pilot, precision, sessions=None
):
    require(bool(install) != bool(dependencies), "select --install or a pinned --dependencies folder")
    require((mode == "study") == bool(pilot), "a study requires --pilot and its pin")
    ids = entrants(ids, config)
    require(not root.exists(), "choose a new study folder")
    private_target(root)
    pilot_info = pilot_evidence(pilot, mode, ids, config, engine, seed, precision)
    if pilot_info:
        require(pilot_info["contract"] == contract(), "pilot used a different release")
    schedule = design(
        ids, seed, mode, pilot_info["rows"] if pilot_info else None, precision, sessions=sessions
    )
    materialize(root, ids, config)
    if pilot:
        retain(pilot[0], read(pilot[0] / "plan.json"), root / "pilot")
    dynamic = config["workload"] == "dynamic"
    builds = {}
    (root / "releases").mkdir()
    for tool in ids:
        src = root / "implementations" / tool
        path = root / "builds" / tool
        shutil.copytree(src, path)
        compile_project(path, install=install, dependencies=dependencies)
        builds[tool] = dict(
            source=digest_tree(src),
            release=manifest(path, tool, dynamic, root / "releases" / (tool + ".json")),
            compiler=provenance(path, tool, dynamic),
            version=read(src / "package.json")["dependencies"][PACKAGES[tool]],
            lock=file_hash(src / "package-lock.json"),
        )
    return builds, pilot_info, schedule


def prepare(
    root,
    ids,
    config,
    *,
    mode,
    seed,
    engine,
    dependencies=None,
    install=False,
    pilot=None,
    precision=2,
    sessions=None,
    queue=None,
    device=None,
):
    """Build once, validate on frozen artifacts and publish the pin before execution."""
    from playwright.sync_api import sync_playwright

    require(
        engine in ENGINES and (config["network"] == "local" or engine in ("chromium", "edge")),
        "unsupported local browser/network pairing",
    )
    builds, pilot_info, schedule = build_projects(
        root,
        ids,
        config,
        mode=mode,
        engine=engine,
        seed=seed,
        install=install,
        dependencies=dependencies,
        pilot=pilot,
        precision=precision,
        sessions=sessions,
    )
    dynamic = config["workload"] == "dynamic"
    # Held-out sequence is independent of the public timed seed. Never hand it to a build.
    challenge = secrets.randbits(52)
    with sync_playwright() as pw, launch(pw, engine) as (browser, _):
        machine = identity(browser, engine, root)
        check_machine(machine, engine)
        require(not device or device == machine["device"], "campaign job requires another machine")
        if pilot_info:
            require(machine == pilot_info["machine"], "pilot ran on different machine")
        evidence = root / "conformance"
        proofs = {}
        for tool in ids:
            dest = evidence / tool
            dest.mkdir(parents=True)
            with serve(root / "builds" / tool, tool, dynamic) as (url, _):
                proofs[tool] = inspect(browser, url, config, challenge, dest)
                write(dest / "checks.json", proofs[tool])
        acceptance(proofs, {tool: evidence / tool for tool in ids})
    return register(
        root,
        ids,
        config,
        mode=mode,
        seed=seed,
        engine=engine,
        queue=queue,
        challenge=challenge,
        builds=builds,
        machine=machine,
        pilot=pilot_info,
        schedule=schedule,
    )


def validate_plan(root, pin, *, runtime=False, visual_results=None):
    plan = read(root / "plan.json")
    require(sha(pin) and digest(plan) == pin, "plan does not match the independently saved pin")
    require(
        plan["version"] == SPEC["version"]
        and plan["method"] == method()
        and plan["contract"] == digest(dict(method=plan["method"], releases=plan["pins"])),
        "run with the matching frozen collector",
    )
    if runtime:
        require(
            plan["contract"] == contract() and plan["adapter"] == "local",
            "collect with the original adapter and pins",
        )
    require(type(plan["challenge"]) is int and 0 <= plan["challenge"] < 2**52, "invalid challenge")
    require(
        set(plan["pins"]) == set(PACKAGES)
        and all(
            set(pkg) == {"package.json", "package-lock.json"} and all(sha(value) for value in pkg.values())
            for pkg in plan["pins"].values()
        ),
        "invalid release pins",
    )
    require(
        plan["queue"] is None
        or (type(plan["queue"]) is list and len(plan["queue"]) == 2 and sha(plan["queue"][0])),
        "invalid campaign pin",
    )
    ids, config, mode = plan["ids"], plan["config"], plan["mode"]
    require(
        config == configuration(*(config[k] for k in ("workload", "scale", "track", "network"))),
        "invalid workload",
    )
    entrants(ids, config)
    adapter(root, plan)
    pilot = plan["pilot"]
    require(bool(pilot) == (mode == "study") and plan["limits"] == LIMITS, "invalid qualification plan")
    if pilot:
        original = pilot_evidence(
            (root / "pilot", pilot["pin"], pilot["receipt"]),
            mode,
            ids,
            config,
            plan["engine"],
            plan["seed"],
            pilot["precision"],
        )
        require(
            digest(pilot) == digest(original)
            and pilot["machine"] == plan["machine"]
            and pilot["contract"] == plan["contract"]
            and pilot["instrument"] == plan["instrument"]
            and pilot["challenge"] != plan["challenge"]
            and clock(pilot["finished"]) <= clock(plan["created"]),
            "pilot mismatch",
        )
    require(
        plan["host_limits"] == host_limits(pilot["baseline"] if pilot else None), "machine threshold drift"
    )
    expect = design(
        ids,
        plan["seed"],
        mode,
        pilot["rows"] if pilot else None,
        pilot["precision"] if pilot else 2,
        sessions=plan["schedule"]["size"]["sessions"] if pilot else None,
    )
    require(digest(plan["schedule"]) == digest(expect), "schedule mismatch")
    require(
        set(plan["builds"]) == set(ids) and plan["tuning"] == SPEC["tracks"][config["track"]],
        "implementation track mismatch",
    )
    require(plan["retry"] == "Retain all attempts. Re-register the complete study.", "changed retry policy")
    require(plan["conflict"] == {k: CONFLICTS[k] for k in ids if k in CONFLICTS}, "missing conflict")
    folder = root / "conformance"
    require(digest_tree(folder) == plan["conformance"], "changed conformance evidence")
    require(
        all(
            {item.name for item in (root / base).iterdir()} == set(ids)
            for base in ("implementations", "conformance")
        )
        and {p.name for p in (root / "releases").iterdir()} == {k + ".json" for k in ids},
        "unexpected evidence",
    )
    require(
        releases(root / "implementations", ids) == {i: plan["pins"][i] for i in ids},
        "archived release drift",
    )
    proofs = {}
    for tool in ids:
        src = root / "implementations" / tool
        meta = plan["builds"][tool]
        check_provenance(meta["compiler"], tool, config["workload"] == "dynamic")
        require(
            digest_tree(src) == meta["source"] == source_digest(tool, config, root / "implementations")
            and file_hash(src / "package-lock.json")
            == meta["lock"]
            == plan["pins"][tool]["package-lock.json"]
            and read(src / "package.json")["dependencies"][PACKAGES[tool]] == meta["version"],
            "source or lock drift",
        )
        require(
            deployment(read(root / "releases" / (tool + ".json")), config["workload"] == "dynamic", config)
            == meta["release"],
            "release inventory drift",
        )
        require(
            {p.name for p in (folder / tool).iterdir()}
            == {"checks.json", "initial.png", "changed.png", "narrow.png"},
            "unexpected conformance file",
        )
        proof = read(folder / tool / "checks.json")
        require(proof["views"] == expected_views(config, plan["challenge"]), "unverified browser states")
        require(proof["challenge"] == challenge_hash(config, plan["challenge"]), "wrong held-out case")
        for name in ("initial", "changed", "narrow"):
            image = folder / tool / (name + ".png")
            with image.open("rb") as f:
                require(f.read(16) == b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR", "invalid screenshot")
            require(file_hash(image) == proof["images"][name], "image mismatch")
        proofs[tool] = proof
        if runtime:
            check_release(root, plan, tool)
    acceptance(proofs, {tool: folder / tool for tool in ids}, visual_results=visual_results)
    return plan


def check_release(root, plan, tool):
    path = root / "builds" / tool
    require(
        manifest(path, tool, plan["config"]["workload"] == "dynamic") == plan["builds"][tool]["release"],
        f"release changed for {tool}",
    )


def quality_report(plan, record):
    require(
        record["machine"] == plan["machine"] and record["profile"] == plan["config"]["network"],
        "environment changed",
    )
    baseline = plan["pilot"]["baseline"] if plan["pilot"] else None
    return examine(record, plan["limits"], baseline)


def sampling_issues(result, limits):
    diagnostics = result["diagnostics"]
    issues = []
    if (
        max(
            diagnostics["sample_p95_ms"],
            diagnostics["idle_sample_p95_ms"],
            diagnostics.get("server_sample_p95_ms", 0),
        )
        > limits["sampler_period_ms"]
        or max(
            diagnostics["sample_max_ms"],
            diagnostics["idle_sample_max_ms"],
            diagnostics.get("server_sample_max_ms", 0),
        )
        > limits["sample_gap_ms"]
    ):
        issues.append("sampler jitter")
    if (
        max(diagnostics["sample_work_median_ms"], diagnostics.get("server_work_median_ms", 0))
        > limits["sampler_work_ms"]
    ):
        issues.append("sampler overhead")
    if any(
        abs(diagnostics[k] - 1000 / 60) > limits["frame_error_ms"]
        for k in ("control_frame_min_ms", "control_frame_max_ms")
    ):
        issues.append("display cadence changed")
    if diagnostics.get("server_dispatch_ms", 0) > limits["server_dispatch_ms"]:
        issues.append("client dispatch")
    return issues


def clock(value):
    stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    require(stamp.tzinfo == timezone.utc, "UTC timestamp required")
    return stamp


def turn_issues(raw, result, limits):
    """Use the same evidence boundaries during collection, integration checks and replay."""
    issues = set(quality(raw["environment"], limits))
    issues.update(sampling_issues(result, limits))
    env_times = [clock(s["at"]) for s in raw["environment"]]
    require(
        env_times
        and env_times == sorted(env_times)
        and clock(raw["start"]) <= env_times[0] <= env_times[-1] <= clock(raw["stop"]),
        "environment time mismatch",
    )
    duration = (clock(raw["stop"]) - clock(raw["start"])).total_seconds()
    measured = raw["soak"]["duration_s"] + sum(v["sample_ms"][-1] for v in raw["visits"]) / 1000
    if "burst" in raw:
        measured += raw["burst"]["sample_ms"][-1] / 1000
    require(measured <= duration + 0.05, "evidence exceeds recorded time")
    boundaries = [clock(raw["start"]), *env_times, clock(raw["stop"])]
    if any((b - a).total_seconds() > limits["environment_gap_s"] for a, b in pairwise(boundaries)):
        issues.add("environment sampling gap")
    return sorted(issues)


def slot_order(plan, session):
    for b, row in enumerate(plan["schedule"]["orders"][session], 1):
        for pos, tool in enumerate(row, 1):
            yield f"{b:04d}-{pos:02d}.json", dict(block=b, position=pos, tool=tool, session=session + 1)


def cooldown(slot):
    return RUN["block_cooldown_s"] if slot["position"] == 1 else RUN["cooldown_s"]


def collect(root, pin, *, progress=print):
    """One complete session per invocation. Never resume or overwrite a partial session."""
    from playwright.sync_api import sync_playwright

    private_target(root)
    plan = validate_plan(root, pin, runtime=True)
    cfg, engine, smoke = plan["config"], plan["engine"], plan["mode"] == "smoke"
    session = 0
    while (root / f"session-{session + 1}").exists():
        previous = root / f"session-{session + 1}"
        require(
            (previous / "receipt.json").is_file(),
            "interrupted session retained. Freeze a new complete study.",
        )
        saved = read(previous / "receipt.json")
        require(
            saved["plan"] == pin and digest_tree(previous / "evidence") == saved["evidence"],
            "previous session drift",
        )
        session += 1
    require(session < len(plan["schedule"]["orders"]), "all sessions complete")
    if session:
        require(
            clock(saved["stop"]).date() < datetime.now(timezone.utc).date(),
            "independent sessions need separate UTC dates",
        )
    base = root / f"session-{session + 1}"
    folder = base / "evidence"
    folder.mkdir(parents=True)
    start = utc()
    issues = []
    stage = "calibration"
    current = None
    with sync_playwright() as pw:
        try:
            calibration = calibrate(pw, folder, engine, cfg["network"])
            write(folder / "calibration.json", calibration)
            issues = quality_report(plan, calibration)["issues"]
            require(smoke or not issues, f"qualification failed: {issues}")
            stage = "warmup"
            warms = {t: warmup(pw, root / "builds" / t, t, cfg, engine) for t in plan["ids"]}
            write(folder / "warmup.json", warms)
            stage = "measurement"
            for filename, slot in slot_order(plan, session):
                current = slot
                tool = slot["tool"]
                progress(f"Session {session + 1} · block {slot['block']} · {tool}")
                check_release(root, plan, tool)
                if not smoke:
                    time.sleep(cooldown(slot))
                raw = measure(pw, root / "builds" / tool, tool, cfg, engine, plan["seed"], smoke=smoke)
                write(folder / filename, dict(**slot, record=raw))
                reduced = reduce_record(
                    raw, cfg, plan["seed"], plan["builds"][tool]["release"]["bytes"], smoke=smoke
                )
                issues = turn_issues(raw, reduced, plan["limits"])
                require(smoke or not issues, f"instrument failed: {issues}")
                check_release(root, plan, tool)
        except BaseException as exc:
            write(
                base / "interrupted.json",
                dict(
                    start=start,
                    stop=utc(),
                    plan=pin,
                    stage=stage,
                    slot=current,
                    failure=type(exc).__name__,
                    issues=issues,
                    policy=plan["retry"],
                ),
            )
            raise
    receipt = dict(start=start, stop=utc(), plan=pin, evidence=digest_tree(folder))
    write(base / "receipt.json", receipt)
    return digest(receipt)


def verify(root, pin, receipts):
    """Recreate every scored number from raw measurements. No app code runs."""
    visual_results = {}
    plan = validate_plan(root, pin, visual_results=visual_results)
    smoke = plan["mode"] == "smoke"
    count = len(plan["schedule"]["orders"])
    expected = {f"session-{i + 1}" for i in range(count)}
    require({p.name for p in root.glob("session-*")} == expected, "incomplete or extra sessions")
    rows, seen, issues, calibrations, windows = [], [], set(), [], []
    last = clock(plan["created"])
    for i in range(count):
        base = root / f"session-{i + 1}"
        require(
            {p.name for p in base.iterdir()} == {"evidence", "receipt.json"},
            "interrupted session or unexpected file",
        )
        folder = base / "evidence"
        receipt = read(base / "receipt.json")
        require(
            receipt["plan"] == pin and digest_tree(folder) == receipt["evidence"], "evidence hash mismatch"
        )
        seen.append(digest(receipt))
        start = clock(receipt["start"])
        windows.append(dict(start=start.isoformat(), stop=clock(receipt["stop"]).isoformat()))
        require(start >= last and (not i or start.date() > last.date()), "overlapping session dates")
        calibration = read(folder / "calibration.json")
        check = quality_report(plan, calibration)
        calibrations.append(check)
        issues.update(check["issues"])
        warm = read(folder / "warmup.json")
        require(
            set(warm) == set(plan["ids"]) and all(w["ready_ms"] > 0 for w in warm.values()),
            "missing warmup",
        )
        for nav in warm.values():
            navigation(nav, "navigate")
        times = [clock(s["at"]) for s in calibration["idle"]]
        require(
            start <= times[0]
            and times == sorted(times)
            and times[-1] <= clock(calibration["at"])
            and all(
                0.95 <= (right - left).total_seconds() <= plan["limits"]["environment_gap_s"]
                for left, right in pairwise(times)
            ),
            "calibration time mismatch",
        )
        last = clock(calibration["at"])
        names = {"calibration.json", "warmup.json"}
        for filename, slot in slot_order(plan, i):
            names.add(filename)
            data = read(folder / filename)
            raw = data.pop("record")
            require(
                digest(data) == digest(slot) and last <= clock(raw["start"]) < clock(raw["stop"]),
                "slot drift",
            )
            if not smoke:
                require(
                    (clock(raw["start"]) - last).total_seconds() >= cooldown(slot) - 0.01,
                    "missing cooldown",
                )
            last = clock(raw["stop"])
            size = plan["builds"][slot["tool"]]["release"]["bytes"]
            result = reduce_record(raw, plan["config"], plan["seed"], size, smoke=smoke)
            issues.update(turn_issues(raw, result, plan["limits"]))
            rows.append(dict(**slot, **result, failed=[]))
        require(
            {p.name for p in folder.iterdir()} == names and clock(receipt["stop"]) >= last,
            "unexpected evidence",
        )
        last = clock(receipt["stop"])
    require(last <= datetime.now(timezone.utc), "future session")
    require(seen == receipts, "independently retained receipt mismatch")
    qualified = not issues and not smoke
    summary = analyze(rows, plan["seed"]) if qualified and plan["mode"] == "study" else None
    # No incomplete or shortened measurement can leak into an official ranking.
    diagnostics = (
        [] if summary else [{k: v for k, v in row.items() if k not in {"axes", "index"}} for row in rows]
    )
    return plan, dict(
        plan=pin,
        receipts=seen,
        windows=windows,
        mode=plan["mode"],
        issues=sorted(issues),
        diagnostic_rows=diagnostics,
        visual=visual_results,
        calibrations=calibrations,
        rows=rows if qualified else [],
        analysis=summary,
        slots=len(rows),
        finished=last.isoformat(),
        status="experimental",
    )
