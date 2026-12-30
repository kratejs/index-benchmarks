"""Index · inspect, build, qualify and reproduce framework benchmarks."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from zipfile import BadZipFile

from tools.protocol import digest, read, require
from tools.study import private_target, write

from . import campaign, governance, history, package, study
from .analysis import analyze
from .browser import ENGINES
from .calibration import calibrate, examine
from .spec import (
    PACKAGES,
    SPEC,
    WORKLOADS,
    configuration,
    validate_weights,
    weights_for,
)


def parser():
    p = argparse.ArgumentParser(prog="index", description=__doc__, allow_abbrev=False)
    subs = p.add_subparsers(dest="command", required=True)

    def command(name, help_text):
        s = subs.add_parser(name, help=help_text, description=help_text, allow_abbrev=False)
        s.add_argument("--out", type=Path, help="new output file, defaults to stdout")
        return s

    def network(s):
        s.add_argument("--network", choices=SPEC["network"], default="local")
        s.add_argument("--engine", choices=ENGINES, default="chromium")

    def execute(s):
        s.add_argument(
            "--execute", required=True, action="store_true", help="run the trusted local workloads"
        )

    def options(s):
        s.add_argument("--framework", dest="ids", nargs="+", required=True, choices=PACKAGES)
        s.add_argument("--workload", choices=WORKLOADS, required=True)
        s.add_argument("--scale", choices=SPEC["scales"], default="small")
        s.add_argument("--track", choices=SPEC["tracks"], default="standard")
        network(s)

    def target(s):
        s.add_argument("study", help="study directory or " + history.HISTORIC)
        s.add_argument("--pin", help="independently retained SHA-256 of the plan")
        s.add_argument("--receipts", nargs="+", help="independent session SHA-256 pins, in order")

    command("describe", "Print the frozen web contract, packages and measures.")
    s = command("check-apps", "Build real projects and run unranked cross-browser conformance checks.")
    s.add_argument("directory", type=Path)
    execute(s)
    s.add_argument("--framework", dest="ids", nargs="+", default=list(PACKAGES), choices=PACKAGES)
    s.add_argument("--tracks", nargs="+", default=list(SPEC["tracks"]), choices=SPEC["tracks"])
    s.add_argument("--workloads", nargs="+", default=list(WORKLOADS), choices=WORKLOADS)
    s.add_argument("--scales", nargs="+", default=["small"], choices=SPEC["scales"])
    s.add_argument("--engines", nargs="+", default=["chromium"], choices=ENGINES)
    duration = s.add_mutually_exclusive_group()
    duration.add_argument("--probe", action="store_true", help="also record short unranked traces")
    duration.add_argument(
        "--full",
        action="store_true",
        help="one unranked full-length turn per build and browser, up to two hours per notebook turn",
    )
    s.add_argument("--network", choices=SPEC["network"], default="local")
    s.add_argument("--seed", type=int, default=421)
    build = s.add_mutually_exclusive_group(required=True)
    build.add_argument("--install", action="store_true")
    build.add_argument("--dependencies", type=Path)
    s = command("verify-apps", "Reinspect production app evidence and raw instrument checks offline.")
    s.add_argument("--run", nargs=2, action="append", required=True, metavar=("DIRECTORY", "SHA"))
    s.add_argument("--directory", type=Path, help="write a portable validation report")
    s.add_argument("--package", type=Path, help="new evidence ZIP for these checked implementations")
    s = command("validate-pilots", "Examine metric overlap and sensitivity across qualified pilots.")
    s.add_argument("studies", type=Path)
    s.add_argument("--directory", type=Path, help="portable correlation and sensitivity report")
    m = command("generate", "Generate inspectable projects, with no installation or execution.")
    options(m)
    m.add_argument("directory", type=Path)
    m = command("calibrate", "Test the actual timing, display, network, CPU, RSS and DOM instruments.")
    execute(m)
    network(m)
    for name in ("prepare", "benchmark"):
        s = command(
            name,
            "Build, verify and freeze"
            + (" then run one session." if name == "benchmark" else " without timing entrants."),
        )
        s.add_argument("directory", type=Path)
        options(s)
        execute(s)
        build = s.add_mutually_exclusive_group(required=True)
        build.add_argument(
            "--install", action="store_true", help="install exact lockfiles with npm ci --ignore-scripts"
        )
        build.add_argument(
            "--dependencies", type=Path, help="preinstalled per-entrant dependencies, including tracer"
        )
        s.add_argument("--seed", type=int, default=421)
        s.add_argument("--mode", choices=study.MODES, default="smoke")
        s.add_argument("--pilot", type=Path)
        s.add_argument("--pilot-pin")
        s.add_argument("--pilot-receipt")
        s.add_argument("--precision", type=float, default=2)
        s.add_argument("--sessions", type=int, help="predeclare 3 to 30 independent days for a study")
        s.add_argument(
            "--job",
            nargs=3,
            metavar=("QUEUE", "PIN", "CELL"),
            help="bind this execution to a release queue",
        )
    s = command("stage-device", "Build an external job and issue its held-out challenge.")
    s.add_argument("directory", type=Path)
    s.add_argument("--job", nargs=3, required=True, metavar=("QUEUE", "PIN", "CELL"))
    execute(s)
    build = s.add_mutually_exclusive_group(required=True)
    build.add_argument("--install", action="store_true")
    build.add_argument("--dependencies", type=Path)
    s.add_argument("--seed", type=int, default=421)
    s.add_argument("--mode", choices=study.MODES, default="smoke")
    s.add_argument("--pilot", type=Path)
    s.add_argument("--pilot-pin")
    s.add_argument("--pilot-receipt")
    s.add_argument("--precision", type=float, default=2)
    s.add_argument("--sessions", type=int, help="predeclare 3 to 30 independent days for a study")
    s = command("freeze-device", "Register external device details after the conformance checks.")
    s.add_argument("directory", type=Path)
    s.add_argument("--ticket", required=True)
    s = command("seal-device", "Seal one session of externally acquired raw evidence.")
    s.add_argument("directory", type=Path)
    s.add_argument("--pin", required=True)
    s.add_argument("--session", type=int, required=True)
    s.add_argument("--start", required=True)
    s.add_argument("--stop", required=True)
    s = command("collect", "Execute the next complete, pre-registered session.")
    s.add_argument("directory", type=Path)
    execute(s)
    s.add_argument("--pin", required=True)
    for name in ("verify", "reproduce", "audit"):
        s = command(
            name,
            "Recompute the evidence offline and "
            + ("print measurements." if name == "reproduce" else "check the study."),
        )
        target(s)
        s.add_argument("--published", type=Path, help="independently compare a historical study.json")
        s.add_argument("--curve", choices=["0.7.0", "0.8.0", "0.9.0"], help="historical replay only")
    s = command("compare", "Explain a paired difference and test alternative category weights.")
    s.add_argument("a")
    s.add_argument("b")
    s.add_argument("--study", default=history.HISTORIC)
    s.add_argument("--pin")
    s.add_argument("--receipts", nargs="+")
    s.add_argument("--workload", choices=WORKLOADS)
    controls = s.add_mutually_exclusive_group()
    controls.add_argument("--preset", choices=sorted(SPEC["presets"].keys() | history.presets().keys()))
    controls.add_argument("--weights", type=Path)
    s = command("package", "Create and recheck a new, self-contained reproduction ZIP.")
    target(s)
    s.add_argument(
        "--archive", type=Path, help="local seven-build archive for historical numeric trace export"
    )
    s = command(
        "verify-package", "Check a bundle with the trusted local collector. Never execute archive code."
    )
    s.add_argument("zip", type=Path)
    s.add_argument("--pin", required=True)
    s.add_argument("--directory", type=Path, help="render an offline report after successful replay")
    s = command("review", "Draft or validate an independent review against the actual study and package.")
    target(s)
    s.add_argument("--package", nargs=2, metavar=("ZIP", "SHA"), required=True)
    s.add_argument("--ledger", type=Path)
    s.add_argument("--draft-reviewer", help="Return an unsigned blank decision for this handle")
    s.add_argument(
        "--replica", type=Path, help="JSON reference to another study, its receipts and verified package"
    )
    s = command("queue", "Build an offline release queue with explicit coverage and exclusions.")
    s.add_argument("--framework", dest="ids", nargs="+", default=list(PACKAGES), choices=PACKAGES)
    s.add_argument("--tracks", nargs="+", default=list(SPEC["tracks"]), choices=SPEC["tracks"])
    s.add_argument("--workloads", nargs="+", default=list(WORKLOADS), choices=WORKLOADS)
    s.add_argument("--scales", nargs="+", default=SPEC["scales"], choices=SPEC["scales"])
    s.add_argument("--networks", nargs="+", default=list(SPEC["network"]), choices=SPEC["network"])
    s.add_argument(
        "--devices",
        nargs="+",
        default=[f"{k}/{engine}" for k, v in SPEC["devices"].items() for engine in v],
    )
    s.add_argument("--previous", type=Path)
    s = command("next", "Check independent pins and plan one action for one device without running it.")
    s.add_argument("queue", type=Path)
    s.add_argument("--pin", required=True)
    s.add_argument("--device", choices=SPEC["devices"], required=True)
    s.add_argument(
        "--runs", type=Path, required=True, help="private root for new pilot and study directories"
    )
    s.add_argument("--progress", type=Path, help="current plan references and ordered receipt pins by cell")
    s.add_argument("--dependencies", type=Path, help="plan using a preinstalled dependency tree")
    s = command("combine", "Recheck returned studies and compute a coverage-gated campaign.")
    s.add_argument("queue", type=Path)
    s.add_argument("--pin", required=True)
    s.add_argument("--returns", type=Path, required=True)
    s.add_argument("--track", choices=SPEC["tracks"], default="standard")
    s.add_argument("--workload", choices=WORKLOADS)
    s.add_argument("--directory", type=Path, help="portable report with standard and optimized coverage")
    s = command("history", "Compare only eligible releases with identical benchmark conditions.")
    s.add_argument("studies", type=Path)
    s.add_argument("--directory", type=Path, help="portable release and regression report")
    s = command("report", "Write a standalone interactive report to a new private directory.")
    target(s)
    s.add_argument("--directory", type=Path, required=True)
    s.add_argument("--ledger", type=Path)
    s.add_argument(
        "--package",
        nargs=2,
        metavar=("ZIP", "SHA"),
        help="include a matching verified reproduction download",
    )
    s.add_argument("--replica", type=Path)
    return p


def record(name, pin, receipts):
    require(pin and receipts, "supply the independently retained plan pin and all session receipts")
    return study.verify(Path(name), pin, receipts)


def reference(obj):
    return record(obj["study"], obj["pin"], obj["receipts"])


def reviewed_bundle(plan, report, path, pin):
    meta, result = package.verify_package(Path(path), pin)
    expected = ("lab", digest(plan)) if plan else (history.HISTORIC, report["input_pin"])
    require(
        (meta["kind"], meta["pin"]) == expected and digest(result) == digest(report),
        "wrong bundle",
    )
    return pin


def compare(report, a, b, weights=None, *, seed=None):
    data = report["analysis"]
    require(data and a != b and {a, b} <= data["entries"].keys(), "no valid comparison for these entrants")
    pair = next(p for p in data["pairs"] if {p["a"], p["b"]} == {a, b})
    sign = 1 if pair["a"] == a else -1

    def orient(bounds):
        return sorted(value * sign for value in bounds)

    def effect(item):
        value = item["standard_effect"]
        return None if value is None else sign * value

    result = dict(
        a=a,
        b=b,
        delta=pair["delta"] * sign,
        simultaneous_interval=orient([pair["low"], pair["high"]]),
        paired_interval=orient(pair["paired_interval"]),
        paired_sd=pair["paired_sd"],
        standard_error=pair["standard_error"],
        critical_t=pair["critical_t"],
        bootstrap_radius=pair["bootstrap_radius"],
        standard_effect=effect(pair),
        categories={
            axis: dict(
                delta=sign * band["delta"],
                paired_interval=orient(band["paired_interval"]),
                simultaneous_interval=orient([band["low"], band["high"]]),
                weighted_interval=orient(band["weighted_interval"]),
                standard_effect=effect(band),
            )
            for axis, band in pair["categories"].items()
        },
        verdict=pair["verdict"]
        if sign == 1
        else {"ahead": "behind", "behind": "ahead"}.get(pair["verdict"], pair["verdict"]),
        contributions={k: v * sign for k, v in pair["contributions"].items()},
        sensitivity={name: scores[a] - scores[b] for name, scores in data["sensitivity"].items()},
    )
    if weights is not None:
        validate_weights(weights, data["weights"])
        custom = analyze(report["rows"], seed if seed is not None else report["scope"]["seed"], weights)
        result["personalized"] = compare(dict(report, analysis=custom), a, b)
        result["personalized"]["weights"] = weights
    return result


def execute(a):
    cmd = a.command
    if cmd == "describe":
        return dict(protocol=SPEC, releases=campaign.versions(), contract=study.contract())
    if cmd == "check-apps":
        from .checks import exercise

        return exercise(
            a.directory,
            a.ids,
            a.workloads,
            a.scales,
            a.tracks,
            a.engines,
            a.dependencies,
            a.install,
            a.probe or a.full,
            full=a.full,
            seed=a.seed,
            network=a.network,
        )
    if cmd == "verify-apps":
        from .checks import audit
        from .report import integration

        groups = [(Path(path), audit(Path(path), pin)) for path, pin in a.run]
        result = integration(groups, a.directory)
        if a.package:
            result["package_sha256"] = package.pack(a.package, groups=groups)
        return result
    if cmd == "validate-pilots":
        from .validation import pilot_matrix

        result = pilot_matrix([reference(v) for v in read(a.studies)])
        if a.directory:
            from .report import overview

            overview(a.directory, "pilots", result)
        return result
    if cmd == "calibrate":
        from tempfile import TemporaryDirectory

        from playwright.sync_api import sync_playwright

        with TemporaryDirectory() as temp, sync_playwright() as pw:
            row = calibrate(pw, Path(temp), a.engine, a.network)
            return dict(measurements=row, checks=examine(row))
    if cmd in ("freeze-device", "seal-device"):
        from . import external

        if cmd == "freeze-device":
            return dict(pin=external.freeze(a.directory, a.ticket))
        return dict(receipt=external.seal(a.directory, a.pin, a.session, a.start, a.stop))
    if cmd in ("prepare", "benchmark", "generate", "stage-device"):
        if cmd != "stage-device":
            cfg = configuration(a.workload, a.scale, a.track, a.network)
        if cmd == "generate":
            study.materialize(a.directory, a.ids, cfg)
            return dict(config=cfg, projects=a.ids)
        pilot = None
        if a.pilot or a.pilot_pin or a.pilot_receipt:
            require(a.pilot and a.pilot_pin and a.pilot_receipt, "provide pilot path and both pins")
            pilot = a.pilot, a.pilot_pin, a.pilot_receipt
        if cmd == "stage-device":
            from . import external

            path, pin, key = a.job
            queue = read(Path(path))
            campaign.validate_queue(queue)
            return external.stage(
                a.directory,
                queue,
                pin,
                key,
                mode=a.mode,
                seed=a.seed,
                dependencies=a.dependencies,
                install=a.install,
                pilot=pilot,
                precision=a.precision,
                sessions=a.sessions,
            )
        if cmd == "benchmark" and len(a.ids) == 1:
            from .checks import exercise

            require(
                a.mode == "smoke" and not a.job and not pilot and a.sessions is None,
                "comparative studies and campaign jobs require at least two frameworks",
            )
            print(
                "Single implementation. Recheck the unranked trace with verify-apps --run DIRECTORY SHA256.",
                file=sys.stderr,
            )
            return exercise(
                a.directory,
                a.ids,
                [a.workload],
                [a.scale],
                [a.track],
                [a.engine],
                a.dependencies,
                a.install,
                True,
                seed=a.seed,
                network=a.network,
            )
        job = None
        if a.job:
            path, pin, cell = a.job
            q = read(Path(path))
            require(digest(q) == pin and q["contract"] == study.contract(), "wrong queue")
            campaign.validate_queue(q)
            job = q["jobs"][cell]
            require(
                job["adapter"] == "local"
                and job["ids"] == a.ids
                and job["engine"] == a.engine
                and job["config"] == cfg,
                "wrong queue cell",
            )
        pin = study.prepare(
            a.directory,
            a.ids,
            cfg,
            mode=a.mode,
            seed=a.seed,
            engine=a.engine,
            dependencies=a.dependencies,
            install=a.install,
            pilot=pilot,
            precision=a.precision,
            sessions=a.sessions,
            queue=a.job[1:] if a.job else None,
            device=job["device"] if job else None,
        )
        if cmd == "prepare":
            return dict(pin=pin, mode=a.mode)
        print(f"Plan {pin}", file=sys.stderr, flush=True)
    if cmd in ("collect", "benchmark"):
        if cmd == "collect":
            pin = a.pin
        receipt = study.collect(
            a.directory, pin, progress=lambda msg: print(msg, file=sys.stderr, flush=True)
        )
        return dict(pin=pin, receipt=receipt)
    if cmd == "queue":
        q = campaign.release_queue(
            a.ids,
            tracks=a.tracks,
            workloads=a.workloads,
            scales=a.scales,
            networks=a.networks,
            devices=a.devices,
            previous=read(a.previous) if a.previous else None,
        )
        print("Queue " + digest(q), file=sys.stderr)
        return q
    if cmd == "next":
        from .scheduler import next_action

        return next_action(
            a.queue, a.pin, a.device, a.runs, read(a.progress) if a.progress else {}, a.dependencies
        )
    if cmd == "combine":
        q = read(a.queue)
        require(digest(q) == a.pin and q["contract"] == study.contract(), "wrong queue pin")
        returned = {k: reference(v) for k, v in read(a.returns).items()}
        if a.directory:
            from .report import overview

            views = campaign.all_views(q, returned, a.track, a.workload)
            overview(a.directory, "campaign", dict(queue=q, views=views))
            return views[0]
        return campaign.combine(q, returned, a.track, a.workload)
    if cmd == "history":
        result = campaign.history([reference(v) for v in read(a.studies)])
        if a.directory:
            from .report import overview

            overview(a.directory, "history", dict(series=result))
        return result
    if cmd == "verify-package":
        meta, report = package.verify_package(a.zip, a.pin, directory=a.directory)
        return dict(manifest=meta, report=digest(report))
    original = a.study == history.HISTORIC
    if original:
        require(not a.pin and not a.receipts, "the historical study has fixed source pins")
    else:
        require(not getattr(a, "curve", None), "a new study must use its frozen logarithmic scoring curve")
        require(not getattr(a, "archive", None), "--archive is only for the historical study")
    if cmd == "package":
        require(a.out, "select --out file.zip")
        pin = package.pack(a.out, None if original else Path(a.study), a.pin, a.receipts, a.archive)
        return dict(package=str(a.out), sha256=pin)
    if original:
        plan = None
        report = history.historical_report(getattr(a, "curve", None) or "0.7.0")
    else:
        plan, report = record(a.study, a.pin, a.receipts)
    if cmd in ("review", "report") and a.package:
        pin = reviewed_bundle(plan, report, *a.package)
    if cmd == "review" or (cmd == "report" and (a.ledger or a.replica)):
        require(a.package and (cmd == "review" or a.ledger), "provide --package ZIP SHA and --ledger")
        require(not original, "historical results remain experimental")
        if not a.ledger:
            require(not a.replica and not a.draft_reviewer, "provide a ledger for a decision or replica")
            return governance.template(plan, report, pin)
        replica = None
        if a.replica:
            r = read(a.replica)
            second = reference(r)
            replica = (*second, reviewed_bundle(*second, *r["package"]))
        ledger = read(a.ledger)
        status = governance.assess(plan, report, pin, ledger, replica)
        if cmd == "review":
            if a.draft_reviewer:
                governance.disclosures(plan, report, ledger)
                return governance.pending(ledger, a.draft_reviewer)
            return dict(status=status, ledger=digest(ledger))
        report = dict(report, status=status, ledger=ledger)
    if cmd == "report":
        from .report import render

        render(a.directory, plan, report, bundle=a.package)
        return dict(file=str(a.directory / "index.html"))
    if cmd == "compare":
        expected = "commerce" if original else plan["config"]["workload"]
        require(a.workload in (None, expected), "requested workload differs from study")
        weights = None
        if a.weights:
            weights = read(a.weights)
        elif a.preset:
            if original:
                key = "study" if a.preset == "balanced" else a.preset
                require(
                    key in history.presets(),
                    "historical study has different categories. Select " + ", ".join(history.presets()),
                )
                weights = history.presets()[key]
            else:
                weights = weights_for(a.preset)
        return compare(report, a.a, a.b, weights, seed=None if original else plan["seed"])
    checked = {}
    if a.published:
        require(original, "published cross-check is only for the historical web study")
        checked = history.compare_published(report, read(a.published))
    if cmd == "reproduce":
        return report
    result = dict(
        status=report["status"],
        plan=report["plan"],
        issues=report.get("issues", []),
        slots=len(report["rows"]) if original else report["slots"],
        summary=digest(report),
        **checked,
    )
    if cmd == "audit":
        result.update(
            qualification="historical, no independent review" if original else plan["mode"],
            analysis=report["analysis"],
            calibrations=report.get("calibrations", []),
        )
    return result


def main(argv=None):
    cli = parser()
    a = cli.parse_args(argv)
    try:
        if a.out:
            private_target(a.out)
            require(not a.out.exists(), "choose a new file")
        value = execute(a)
        if a.out and a.command != "package":
            a.out.parent.mkdir(parents=True, exist_ok=True)
            write(a.out, value)
        else:
            print(json.dumps(value, indent=2, allow_nan=False, ensure_ascii=False))
    except (
        ValueError,
        KeyError,
        TypeError,
        OSError,
        ImportError,
        RuntimeError,
        ArithmeticError,
        IndexError,
        AttributeError,
        BadZipFile,
        subprocess.SubprocessError,
    ) as exc:
        cli.error(str(exc))
