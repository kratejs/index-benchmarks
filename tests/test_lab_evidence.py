"""Synthetic fixtures strictly for offline unit tests. Nothing here collects or publishes scores."""

import hashlib
import math
import shutil
import struct
import zlib
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from tools.lab import (
    apps,
    calibration,
    campaign,
    checks,
    conformance,
    external,
    governance,
    hosting,
    machine,
    measurement,
    package,
    scheduler,
    spec,
    study,
    visual,
)
from tools.lab import report as reporting
from tools.protocol import digest, read
from tools.study import write

IDS = ["krate", "vite-react"]
SCOPE = spec.configuration("commerce")
HOST = dict(
    device="mac-arm64",
    system="Darwin",
    os="Test",
    architecture="arm64",
    cpu="Test CPU",
    cores=8,
    ram_mib=8192,
    engine="chromium",
    browser="test",
    python="test",
    node="test",
    npm="test",
    graphics=dict(api="test", renderer="test", compositing=None, rasterization=None),
    playwright="test",
    psutil="test",
    presentation="headless",
    viewport=[1366, 768, 1],
    locale="en-US",
    zone="UTC",
)
EPOCH = datetime(2022, 1, 1, tzinfo=timezone.utc)


def when(day, seconds=0):
    return (EPOCH + timedelta(days=day, seconds=seconds)).isoformat()


def env(at, **updates):
    return dict(
        dict(
            at=at,
            available_mib=8192,
            disk_mib=12288,
            cpu_pct=5,
            low_power=False,
            plugged_in=True,
            thermal="nominal",
        ),
        **updates,
    )


def navigation(repeat=False):
    return dict(
        ready_ms=81 if repeat else 150,
        fcp_ms=65,
        lcp_ms=None,
        ttfb_ms=20,
        navigation="reload" if repeat else "navigate",
        requests=1,
        document_ms=47,
        dom_loaded_ms=51,
        resources=[
            dict(path="/", kind="document", bytes=350 if repeat else 204800, body=203300, decoded=203300)
        ],
        transfer_bytes=350 if repeat else 204800,
        body_bytes=203300,
    )


def reference(day=1, profile="local", host=HOST):
    abba = []
    for mode in [False, True, True, False]:
        row = dict(
            instrumented=mode,
            mutations=[dict(count=500, height=12000, elapsed=4 + int(mode)) for _ in range(9)],
        )
        if mode:
            interactions = []
            for i, delay in enumerate((0, 49, 0, 50, 0, 51)):
                t = 1000 + 100 * i
                interactions.append(
                    dict(
                        action="delay" if i % 2 else "instant",
                        revision=i + 1,
                        confirmed=True,
                        start=t,
                        dispatch=t + 1,
                        click=t + 2,
                        commit=t + 3 + delay,
                        present=t + 5 + delay,
                        settled=t + 8 + delay,
                    )
                )
            row.update(navigation(), interactions=interactions)
        abba.append(row)
    network = {}
    preset = spec.SPEC["network"][profile]
    for key, size in [("up", 131072), ("down", 524288), ("ping", 1)]:
        throughput = preset.get(key + "_mbps")
        network[key] = dict(
            len=size if key == "down" else 1,
            ms=1 + preset["rtt_ms"] + (size * 1000 / (125000 * throughput) if throughput else 0),
        )
    return dict(
        at=when(day, 4),
        idle=[env(when(day, t)) for t in range(3)],
        machine=host,
        profile=profile,
        memory=[100, 116, 132, 148],
        retained=[16 * 2**20 * i for i in (1, 2, 3)],
        probes=abba,
        network=network,
        cpu=dict(elapsed=100, iterations=100000, measured=104),
        frames=[16.667] * 30,
        stalled=[16.67] * 11 + [82],
    )


def trip(cfg, seed, round_number=0, cost=16):
    actions = []
    script = conformance.steps(cfg["workload"], seed, size=cfg["size"])
    for i, (name, _) in enumerate(script):
        expected = conformance.oracle(cfg["workload"], cfg["size"], tuple(script[: i + 1]))
        start = 250 + (round_number * 6 + i) * 150
        actions.append(
            dict(
                action=name,
                revision=round_number * 6 + i + 1,
                before=str(round_number * 6 + i),
                start=start,
                dispatch=start + 1,
                click=start + 2,
                handlerEnd=start + 4,
                commit=start + 5,
                present=start + cost,
                settled=start + cost + 17,
                output=expected["message"],
                detail=expected["detail"],
                rowCount=len(expected["rows"]),
                edges=[expected["rows"][0], expected["rows"][-1]] if expected["rows"] else [],
                confirmed=True,
            )
        )
    return dict(actions=actions, frames=[16.667] * 36, longTasks=[], longFrames=[], events=[], lcp=None)


def raw(cfg=SCOPE, seed=42, smoke=True, day=1, start=20, cost=16):
    process = dict(
        rss_mib=[100, 101, 110, 105] * 30,
        cpu_samples_ms=[9 * i / 119 for i in range(120)],
        sample_ms=[10 * i for i in range(120)],
        sample_work_ms=[0.2] * 120,
    )
    visits = [
        dict(
            cold=navigation(),
            control_frames=[16.7] * 12,
            repeat=navigation(True),
            phase_ends=[15, 95],
            delivery=navigation()["resources"],
            journey=trip(cfg, seed, cost=cost),
            **deepcopy(process),
        )
        for _ in range(1 if smoke else spec.RUN["visits"])
    ]
    rounds = [
        dict(trip(cfg, seed, i, cost), elapsed_s=i * 5 + 1, rss_mib=103 + i * 0.1)
        for i in range(measurement.cycles(cfg, smoke))
    ]
    duration = len(rounds) * 5
    r = dict(
        start=when(day, start),
        stop=when(day, start + duration + 10),
        visits=visits,
        environment=[env(when(day, start + i)) for i in range(duration + 10)],
        scroll=[16.7] * (30 if smoke else spec.RUN["frames"]),
        closing_frames=[16.7] * 12,
        soak=dict(
            rounds=rounds,
            initial=[100] * 10,
            final=[103] * 10,
            duration_s=duration,
            initial_at_ms=[100 + i * 10 for i in range(10)],
            final_at_ms=[1000 * duration - 100 + i * 10 for i in range(10)],
        ),
    )
    if cfg["workload"] == "dynamic":
        n = cfg["size"]
        r["burst"] = dict(
            process,
            issued_ms=[0.5] * n,
            first_ms=[38] * n,
            complete_ms=[65] * n,
            verified_users=list(range(1, n + 1)),
            body_bytes=[10240] * n,
            body_sha256=[digest(i) for i in range(n)],
            http_chunks=[i % 4 for i in range(n)],
        )
    return r


def png(value, *, width=320, height=100, patches=None, alpha=False, mode=0):
    def block(key, data):
        return struct.pack(">I", len(data)) + key + data + struct.pack(">I", zlib.crc32(key + data))

    color = bytes([value] * 3 + ([255] if alpha else []))
    stride = width * len(color)
    pixels = bytearray(color * width * height)
    for index, change in (patches or {}).items():
        pixels[index] = change
    if mode:
        # Encode constant rows for independent PNG filter tests.
        header = (
            color
            if mode in (1, 4)
            else color * width
            if mode == 2
            else color + bytes(x - x // 2 for x in color) * (width - 1)
        )
        next_row = header if mode == 1 else bytes(x - x // 2 for x in color) if mode == 3 else b""
        encoded = (
            bytes([mode])
            + header.ljust(stride, b"\0")
            + (bytes([mode]) + next_row.ljust(stride, b"\0")) * (height - 1)
        )
    else:
        encoded = b"".join(b"\0" + pixels[i : i + stride] for i in range(0, len(pixels), stride))
    return (
        b"\x89PNG\r\n\x1a\n"
        + block(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6 if alpha else 2, 0, 0, 0))
        + block(b"IDAT", zlib.compress(encoded))
        + block(b"IEND", b"")
    )


def proof(root, tool, challenge, cfg=SCOPE):
    folder = root / "conformance" / tool
    folder.mkdir(parents=True)
    images = {}
    for n, name in enumerate(("initial", "changed", "narrow")):
        data = png(n * 50)
        (folder / (name + ".png")).write_bytes(data)
        images[name] = hashlib.sha256(data).hexdigest()
    result = dict(
        images=images,
        views=conformance.expected_views(cfg, challenge),
        requests=["/", "/work.css"],
        paths=digest(["/", "/work.css"]),
        resource_retry=[503, 200],
        verified=spec.SPEC["checks"][1:],
        challenge=conformance.challenge_hash(cfg, challenge),
    )
    write(folder / "checks.json", result)
    return result


def make_plan(root, mode="smoke", day=0, seed=42, prior=None, queue=None):
    study.materialize(root, IDS, SCOPE)
    (root / "releases").mkdir()
    builds = {}
    challenge = seed + 9
    for tool in IDS:
        src = root / "implementations" / tool
        files = {"index.html": [10240, digest(tool)], **hosting.corpus(SCOPE)}
        write(root / "releases" / (tool + ".json"), files)
        builds[tool] = dict(
            source=study.digest_tree(src),
            release=hosting.deployment(files, False),
            compiler=dict(dependencies=digest([tool]), trace=None),
            version=read(src / "package.json")["dependencies"][spec.PACKAGES[tool]],
            lock=study.file_hash(src / "package-lock.json"),
        )
        proof(root, tool, challenge)
    pilot = study.pilot_evidence(prior, mode, IDS, SCOPE, "chromium", seed, 2)
    if prior:
        study.retain(prior[0], read(prior[0] / "plan.json"), root / "pilot")
    schedule = study.design(IDS, seed, mode, pilot["rows"] if pilot else None)
    with patch.object(study, "utc", return_value=when(day)):
        return study.register(
            root,
            IDS,
            SCOPE,
            mode=mode,
            seed=seed,
            engine="chromium",
            queue=queue,
            challenge=challenge,
            builds=builds,
            machine=HOST,
            pilot=pilot,
            schedule=schedule,
        )


def record(root, pin, day=1, *, insert_issue=False, external_session=False):
    plan = read(root / "plan.json")
    receipts = []
    for session in range(len(plan["schedule"]["orders"])):
        date = day + session
        base = root / f"session-{session + 1}"
        folder = base / "evidence"
        folder.mkdir(parents=True)
        check = reference(date, host=plan["machine"])
        if insert_issue:
            check["idle"][0]["cpu_pct"] = 99
        write(folder / "calibration.json", check)
        write(folder / "warmup.json", {tool: navigation() for tool in IDS})
        for i, (name, slot) in enumerate(study.slot_order(plan, session)):
            reading = raw(SCOPE, plan["seed"], plan["mode"] == "smoke", date, 10 + i * 60)
            write(folder / name, dict(**slot, record=reading))
        receipt = dict(start=when(date), stop=when(date, 3600), plan=pin, evidence=study.digest_tree(folder))
        if external_session:
            receipts.append(external.seal(root, pin, session + 1, receipt["start"], receipt["stop"]))
        else:
            write(base / "receipt.json", receipt)
            receipts.append(digest(receipt))
    return receipts


class Instruments(TestCase):
    def test_all_network_rates_and_known_work(self):
        for name in spec.SPEC["network"]:
            checks = calibration.examine(reference(profile=name))
            self.assertEqual(checks["issues"], [])
            self.assertEqual(checks["delay_ms"], 50)
            self.assertEqual(checks["memory_mib"], 48)
        r = reference(profile="mobile")
        r["network"]["up"]["ms"] = 2
        r["network"]["down"]["ms"] = 2
        r["network"]["ping"]["ms"] = 2
        issues = calibration.examine(r)["issues"]
        self.assertEqual(set(issues), {"up throughput", "down throughput", "network latency"})

    def test_known_delay_checks_the_presentation_proxy_and_raw_order(self):
        r = reference()
        for probe in r["probes"]:
            for action in probe.get("interactions", [])[1::2]:
                action["present"] += 30
                action["settled"] += 30
        checks = calibration.examine(r)
        self.assertEqual(checks["issues"], ["visible delay"])
        self.assertEqual((checks["delay_ms"], checks["visible_delay_ms"]), (50, 80))
        r["probes"][1]["interactions"][2]["revision"] = 99
        with self.assertRaisesRegex(ValueError, "instrument timing"):
            calibration.examine(r)

    def test_missing_power_evidence_cannot_qualify(self):
        with (
            patch.object(machine.sys, "platform", "darwin"),
            patch.object(machine, "output", return_value="AC Power"),
            patch.object(machine, "darwin_state", return_value=None),
        ):
            self.assertEqual(machine.power_state(None), (True, None))
        for key in ("plugged_in", "low_power"):
            row = reference()
            for item in row["idle"]:
                item[key] = None
            self.assertEqual(calibration.examine(row)["issues"], ["power status unavailable"])

    def test_host_thresholds_tighten_without_waiving_global_limits(self):
        reference_run = reference()
        base = calibration.examine(reference_run)
        limits = calibration.host_limits(base)
        self.assertEqual(limits["idle_cpu_pct"], 10)
        self.assertEqual(calibration.host_limits(dict(base, idle_peak_pct=24))["idle_cpu_pct"], 25)
        check = reference()
        check["idle"][0]["cpu_pct"] = 17
        self.assertEqual(calibration.examine(check)["issues"], [])
        self.assertIn("background activity", calibration.examine(check, baseline=base)["issues"])
        self.assertEqual(study.cooldown(dict(position=1)), 5)
        self.assertEqual(study.cooldown(dict(position=2)), 2)

    def test_independent_instrument_failures(self):
        r = reference()
        r["idle"][1].update(thermal="critical", plugged_in=False, cpu_pct=56, available_mib=10, disk_mib=2)
        r["probes"][1]["interactions"][3]["commit"] -= 42
        for probe in r["probes"]:
            if probe["instrumented"]:
                probe["ready_ms"] = 900
                for row in probe["mutations"]:
                    row["elapsed"] = 12
        r["memory"][-1] = 106
        r["cpu"]["measured"] = 1
        r["stalled"] = [17] * 12
        issues = calibration.examine(r, baseline=calibration.examine(reference()))["issues"]
        for issue in (
            "controlled delay",
            "CPU counter",
            "retained memory",
            "frame cadence",
            "observer overhead",
            "background activity",
            "power mode",
            "power changed",
            "thermal pressure",
            "memory pressure",
            "storage pressure",
            "blank reference drift",
        ):
            self.assertIn(issue, issues)
        self.assertIn(
            "thermal status unavailable",
            machine.quality([env("a"), env("b", thermal=None)], calibration.LIMITS),
        )
        with self.assertRaises(ValueError):
            calibration.examine(dict(r, frames=[math.nan] * 30))

    def test_memory_windows_have_ten_fresh_readings_and_their_own_cadence_gate(self):
        from types import SimpleNamespace

        samples = [dict(t_ns=i * 10_000_000, rss_mib=100 + i) for i in range(1, 26)]
        tree = SimpleNamespace(records=samples[:20], error=None)

        def sample(interval):
            self.assertEqual(interval, 0.02)
            tree.records.extend(samples[20:])

        page = SimpleNamespace(wait_for_timeout=lambda ms: self.assertEqual(ms, 220))
        with (
            patch.object(measurement, "perf_counter_ns", return_value=155_000_000),
            patch.object(measurement, "sleep", sample),
        ):
            rss, times = measurement.memory_window(page, tree, 0)
        self.assertEqual(rss, list(range(116, 126)))
        self.assertEqual(times, list(range(160, 260, 10)))
        trace = raw()
        trace["soak"]["initial_at_ms"] = [100 + i * 60 for i in range(10)]
        result = measurement.reduce_record(trace, SCOPE, 42, 65536, smoke=True)
        self.assertIn("sampler jitter", study.sampling_issues(result, calibration.LIMITS))
        trace["soak"]["final_at_ms"] = [50 + i for i in range(10)]
        with self.assertRaisesRegex(ValueError, "memory window timing"):
            measurement.reduce_record(trace, SCOPE, 42, 65536, smoke=True)

    def test_raw_reduction_per_workload(self):
        for task in spec.WORKLOADS:
            cfg = spec.configuration(task)
            result = measurement.reduce_record(raw(cfg), cfg, 42, 65536, smoke=True)
            m = result["metrics"]
            self.assertEqual(m["interaction_p95_ms"], 16)
            self.assertEqual(m["transfer_kib"], 200)
            self.assertEqual(m["cpu_ms_per_journey"], 9)
            self.assertEqual(m["median_rss_mib"], 103)
            self.assertEqual(m["retained_mib"], 3)
            self.assertEqual(m["release_kib"], 64)
            self.assertEqual(m["missed_pct"], 0)
            self.assertEqual(m["slowdown_pct"], 0)
            self.assertEqual(("server_cpu_ms" in m), task == "dynamic")

    def test_invalid_inputs_and_late_wrong_output(self):
        good = raw()
        for field, bad in [
            ("confirmed", False),
            ("edges", []),
            ("handlerEnd", 0),
            ("action", "update"),
            ("revision", 2),
            ("rowCount", 0),
            ("output", "stale"),
            ("detail", "wrong"),
            ("commit", 2),
            ("settled", math.nan),
        ]:
            v = deepcopy(good)
            v["visits"][0]["journey"]["actions"][0][field] = bad
            with self.assertRaises(ValueError, msg=field):
                measurement.reduce_record(v, SCOPE, 42, 500, smoke=True)
        for field, bad in [("rss_mib", [40]), ("sample_ms", [0, 1, 0, 10]), ("cpu_samples_ms", [0, 4, 2, 3])]:
            v = deepcopy(good)
            v["visits"][0][field] = bad
            with self.assertRaises(ValueError):
                measurement.reduce_record(v, SCOPE, 42, 500, smoke=True)
        for key in ["transfer_bytes", "requests", "body_bytes"]:
            v = deepcopy(good)
            v["visits"][0]["cold"][key] = 0
            with self.assertRaises(ValueError):
                measurement.reduce_record(v, SCOPE, 42, 500, smoke=True)
        with self.assertRaises(ValueError):
            measurement.reduce_record(good, SCOPE, 42, 500)

    def test_delivery_includes_late_resources_and_preserves_cpu_boundaries(self):
        r = raw()
        v = r["visits"][0]
        v["delivery"].append(dict(path="/chunk.js", kind="script", bytes=4096, body=3850, decoded=16384))
        result = measurement.reduce_record(r, SCOPE, 42, 512, smoke=True)
        self.assertEqual(result["metrics"]["transfer_kib"], 204)
        d = result["diagnostics"]
        self.assertEqual(d["deferred_requests"], 1)
        self.assertEqual(d["script_kib"], 3850 / 1024)
        self.assertAlmostEqual(d["load_cpu_ms"] + d["action_cpu_ms"] + d["reload_cpu_ms"], 9)
        v["delivery"].pop(0)
        with self.assertRaisesRegex(ValueError, "cold request"):
            measurement.reduce_record(r, SCOPE, 42, 512, smoke=True)

    def test_empty_display_drift_is_separate_from_slow_apps(self):
        r = raw()
        r["visits"][0]["journey"]["frames"] = [100] * 6
        result = measurement.reduce_record(r, SCOPE, 42, 512, smoke=True)
        self.assertNotIn("display cadence changed", study.sampling_issues(result, calibration.LIMITS))
        r["closing_frames"] = [105] * 12
        result = measurement.reduce_record(r, SCOPE, 42, 512, smoke=True)
        self.assertIn("display cadence changed", study.sampling_issues(result, calibration.LIMITS))
        r["visits"][0]["control_frames"] = []
        with self.assertRaises(ValueError):
            measurement.reduce_record(r, SCOPE, 42, 512, smoke=True)

    def test_coalesced_frames_and_slowdown(self):
        r = raw()
        r["visits"][0]["journey"]["frames"] = [0, 16.66, 33.33] * 10
        r["soak"]["rounds"][1].update(trip(SCOPE, 42, 1, cost=32))
        result = measurement.reduce_record(r, SCOPE, 42, 512, smoke=True)
        self.assertEqual(result["diagnostics"]["coalesced_frames"], 10)
        self.assertAlmostEqual(result["metrics"]["missed_pct"], 100 / 3)
        self.assertEqual(result["metrics"]["slowdown_pct"], 100)

    def test_full_workspace_cadence(self):
        cfg = spec.configuration("workspace")
        self.assertEqual(
            [measurement.cycles(spec.configuration("workspace", s), False) for s in spec.SPEC["scales"]],
            [60, 360, 1440],
        )
        r = raw(cfg, smoke=False)
        measurement.reduce_record(r, cfg, 42, 512)
        r["soak"]["rounds"][9]["elapsed_s"] = 50
        with self.assertRaisesRegex(ValueError, "cadence"):
            measurement.reduce_record(r, cfg, 42, 512)

    def test_ssr_requires_all_distinct_responses(self):
        cfg = spec.configuration("dynamic", "large")
        r = raw(cfg)
        m = measurement.reduce_record(r, cfg, 42, 512, smoke=True)["metrics"]
        self.assertAlmostEqual(m["server_cpu_ms"], 0.009)
        r["burst"]["issued_ms"][1] = 60
        r["burst"]["first_ms"][1] = 64
        measured = measurement.reduce_record(r, cfg, 42, 512, smoke=True)
        self.assertIn("client dispatch", study.sampling_issues(measured, calibration.LIMITS))
        self.assertEqual(measured["diagnostics"]["server_response_kib"], 10)
        self.assertEqual(measured["diagnostics"]["server_multichunk_pct"], 50)
        r["burst"]["body_sha256"][0] = digest(8)
        with self.assertRaisesRegex(ValueError, "SSR"):
            measurement.reduce_record(r, cfg, 42, 512, smoke=True)
        r["burst"]["body_sha256"][0] = digest(0)
        r["burst"]["verified_users"][9] = 8
        with self.assertRaisesRegex(ValueError, "SSR"):
            measurement.reduce_record(r, cfg, 42, 512, smoke=True)
        self.assertTrue(hosting.personalized(b'<span id="user"><!-- -->39</span>', 39))
        self.assertFalse(hosting.personalized(b'<span id="user">390</span>', 39))


class Evidence(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.root = self.base / "run"

    def test_schedule_from_empty_queue_through_pilot_dates_and_replay(self):
        from tools.lab.cli import parser

        queue_path = self.base / "queue.json"
        queue = campaign.release_queue(
            IDS,
            tracks=["standard"],
            workloads=["commerce"],
            scales=["small"],
            networks=["local"],
            devices=["mac-arm64/chromium", "ios-current/safari"],
        )
        write(queue_path, queue)
        pin = digest(queue)
        key = next(iter(queue["jobs"]))
        progress = {}

        def schedule(device="mac-arm64"):
            return scheduler.next_action(
                queue_path, pin, device, self.base, progress, self.base / "cached builds"
            )

        proposal = schedule()["next"]
        pilot_args = parser().parse_args(proposal["argv"][1:])
        self.assertEqual(pilot_args.command, "prepare")
        self.assertEqual(pilot_args.mode, "pilot")
        self.assertEqual(pilot_args.job, [str(queue_path), pin, key])
        self.assertFalse(pilot_args.directory.exists())
        self.assertEqual(pilot_args.dependencies, self.base / "cached builds")
        external = parser().parse_args(schedule("ios-current")["next"]["argv"][1:])
        self.assertEqual(external.command, "stage-device")
        pilot = pilot_args.directory
        first = make_plan(pilot, mode="pilot", seed=pilot_args.seed, queue=[pin, key])
        with self.assertRaisesRegex(ValueError, "existing pilot"):
            schedule()
        progress[key] = dict(study=str(pilot), pin=first, receipts=[])
        self.assertEqual(schedule()["next"]["action"], "collect")
        pilot_receipts = record(pilot, first)
        with self.assertRaisesRegex(ValueError, "missing receipt"):
            schedule()
        progress[key]["receipts"] = pilot_receipts
        args = parser().parse_args(schedule()["next"]["argv"][1:])
        self.assertEqual(args.mode, "study")
        self.assertNotEqual(args.seed, pilot_args.seed)
        self.assertEqual(args.pilot_pin, first)
        root = args.directory
        plan = make_plan(
            root,
            mode="study",
            day=2,
            seed=args.seed,
            prior=(pilot, first, pilot_receipts[0]),
            queue=[pin, key],
        )
        progress[key] = dict(study=str(root), pin=plan, receipts=[])
        self.assertEqual(schedule()["next"]["session"], 1)
        receipts = record(root, plan, day=3)
        progress[key]["receipts"] = receipts
        final = schedule()
        self.assertIsNone(final["next"])
        self.assertEqual(final["returns"], progress)
        self.assertEqual(final["counts"], dict(complete=1))
        for i in (2, 3):
            (root / f"session-{i}").rename(self.base / f"later-{i}")
        progress[key]["receipts"] = receipts[:1]
        with patch.object(scheduler, "datetime") as now:
            now.now.return_value = EPOCH + timedelta(days=3, hours=2)
            scheduled = schedule()
            self.assertIsNone(scheduled["next"])
            self.assertEqual(scheduled["earliest_utc"][key], "2022-01-05")
        self.assertEqual(schedule()["next"]["session"], 2)
        progress[key]["receipts"] = ["0" * 64]
        with self.assertRaisesRegex(ValueError, "receipt mismatch"):
            schedule()
        with self.assertRaisesRegex(ValueError, "one registered device"):
            schedule("ios-current")

    def test_smoke_has_no_ranking_even_with_perfect_checks(self):
        pin = make_plan(self.root)
        receipts = record(self.root, pin)
        plan, report = study.verify(self.root, pin, receipts)
        self.assertIsNone(report["analysis"])
        self.assertEqual(report["issues"], [])
        self.assertEqual(report["rows"], [])
        self.assertEqual(len(report["diagnostic_rows"]), 4)
        self.assertTrue(all("index" not in r and "axes" not in r for r in report["diagnostic_rows"]))
        self.assertFalse(governance.eligibility(plan, report))
        with self.assertRaises(ValueError):
            study.verify(self.root, "0" * 64, receipts)
        with self.assertRaises(ValueError):
            study.verify(self.root, pin, ["0" * 64])
        with self.assertRaises(ValueError):
            study.verify(self.root, pin, None)
        with self.assertRaises(ValueError):
            study.validate_plan(self.root, pin, runtime=True)

    def test_tampering_receipts_are_independent(self):
        pin = make_plan(self.root)
        receipts = record(self.root, pin)
        folder = self.root / "session-1/evidence"
        path = folder / "0001-01.json"
        row = read(path)
        row["record"]["visits"][0]["cold"]["ready_ms"] += 2
        write(path, row, replace=True)
        with self.assertRaisesRegex(ValueError, "hash"):
            study.verify(self.root, pin, receipts)
        receipt = folder.parent / "receipt.json"
        adjusted = dict(read(receipt), evidence=study.digest_tree(folder))
        write(receipt, adjusted, replace=True)
        with self.assertRaisesRegex(ValueError, "receipt"):
            study.verify(self.root, pin, receipts)
        row["position"] = 2
        write(path, row, replace=True)
        adjusted["evidence"] = study.digest_tree(folder)
        write(receipt, adjusted, replace=True)
        with self.assertRaisesRegex(ValueError, "slot"):
            study.verify(self.root, pin, [digest(adjusted)])

    def test_source_lock_release_and_conformance_drift(self):
        pin = make_plan(self.root)
        for name in [
            "implementations/krate/package-lock.json",
            "implementations/krate/src/pages/index.tsx",
            "conformance/krate/changed.png",
            "releases/krate.json",
        ]:
            f = self.root / name
            original = f.read_bytes()
            if f.suffix == ".json":
                write(f, {}, replace=True)
            else:
                f.write_bytes(original + b" ")
            with self.assertRaises(ValueError, msg=name):
                study.validate_plan(self.root, pin)
            f.write_bytes(original)
        plan = read(self.root / "plan.json")
        for key, value in [
            ("conflict", {}),
            ("challenge", 1),
            ("schedule", {}),
            ("method", "0" * 64),
            ("tuning", {}),
            ("limits", {}),
            ("mode", "study"),
            ("retry", "repeat winning turns"),
        ]:
            revised = plan | {key: value}
            write(self.root / "plan.json", revised, replace=True)
            with self.assertRaises(ValueError, msg=key):
                study.validate_plan(self.root, digest(revised))

    def test_failed_pilot_and_pilot_reuse_block_study(self):
        pin = make_plan(self.root, "pilot")
        receipts = record(self.root, pin, insert_issue=True)
        _, result = study.verify(self.root, pin, receipts)
        self.assertIn("background activity", result["issues"])
        self.assertIsNone(result["analysis"])
        self.assertFalse(result["rows"])
        with self.assertRaisesRegex(ValueError, "failed pilot"):
            study.pilot_evidence((self.root, pin, *receipts), "study", IDS, SCOPE, "chromium", 94, 2)

    def test_pilot_is_preserved_and_replayed_before_scoring(self):
        pilot = self.base / "pilot"
        pilot_pin = make_plan(pilot, "pilot")
        prior = (pilot, pilot_pin, *record(pilot, pilot_pin))
        with self.assertRaisesRegex(ValueError, "reused seed"):
            study.pilot_evidence(prior, "study", IDS, SCOPE, "chromium", 42, 2)
        pin = make_plan(self.root, "study", day=3, seed=112, prior=prior)
        receipts = record(self.root, pin, day=4)
        plan, report = study.verify(self.root, pin, receipts)
        self.assertTrue(governance.eligibility(plan, report))
        self.assertEqual(report["analysis"]["sessions"], 3)
        self.assertEqual(report["analysis"]["resampling"], "sessions")
        self.assertEqual(len(report["rows"]), 36)
        self.assertEqual(report["analysis"]["pairs"][0]["verdict"], "practical tie")
        receipt = self.root / "session-2/receipt.json"
        saved = read(receipt)
        write(receipt, dict(saved, start=when(4, 5000)), replace=True)
        with self.assertRaisesRegex(ValueError, "session dates"):
            study.verify(self.root, pin, receipts)
        write(receipt, saved, replace=True)
        embedded = self.root / "pilot/session-1/evidence/0001-01.json"
        embedded.write_bytes(embedded.read_bytes() + b" ")
        with self.assertRaisesRegex(ValueError, "hash"):
            study.verify(self.root, pin, receipts)

    def test_pilot_and_study_need_all_registered_sessions(self):
        pin = make_plan(self.root, "pilot")
        with self.assertRaisesRegex(ValueError, "incomplete"):
            study.verify(self.root, pin, [])
        receipts = record(self.root, pin)
        write(self.root / "session-1/interrupted.json", dict(error="test"))
        with self.assertRaisesRegex(ValueError, "interrupted"):
            study.verify(self.root, pin, receipts)

    def test_public_generation_does_not_install_or_launch(self):
        with patch("tools.lab.apps.subprocess.run", side_effect=AssertionError("unexpected command")):
            study.materialize(self.root, ["nuxt"], spec.configuration("dashboard"))
        self.assertTrue((self.root / "implementations/nuxt/app/pages/index.vue").is_file())
        self.assertFalse((self.root / "builds").exists())
        with self.assertRaises(FileExistsError):
            study.materialize(self.root, ["krate"], SCOPE)
        with self.assertRaises(ValueError):
            study.materialize(self.base / "dup", ["krate", "krate"], SCOPE)
        with self.assertRaises(ValueError):
            apps.project(self.base / "bad", "krate", SCOPE | {"size": 19})

    def test_every_static_deep_link_is_charged_and_verified(self):
        for task in ("content", "commerce"):
            cfg = spec.configuration(task, "large")
            files = hosting.corpus(cfg)
            self.assertEqual(len(files), 10000)
            files.update({"index.html": [10, digest(task)]})
            self.assertEqual(hosting.deployment(files, False, cfg)["files"], 10001)
            files[list(files)[6723]][1] = digest("substituted")
            with self.assertRaisesRegex(ValueError, "altered static"):
                hosting.deployment(files, False, cfg)

    def test_package_energy_is_optional_and_observes_wraparound(self):
        def row(value):
            return dict(package_energy_uj={"test": [value, 10000000]})

        self.assertIsNone(machine.package_joules([row(10), {}]))
        self.assertEqual(machine.package_joules([row(9000000), row(5), row(1000000)]), 2)
        with self.assertRaises(ValueError):
            machine.package_joules([row(50000000), row(5)])
        with self.assertRaisesRegex(ValueError, "graphics"):
            external.check_machine(HOST | dict(graphics={}), "chromium")

    def test_headless_emulation_never_satisfies_mobile(self):
        ios = HOST | dict(device="ios-current", system="iOS", engine="safari", viewport=[390, 844, 3])
        with self.assertRaisesRegex(ValueError, "physical"):
            external.check_machine(ios, "safari", True)
        with self.assertRaises(ValueError):
            external.check_machine(ios | {"presentation": "native"}, "safari")
        external.check_machine(ios | {"presentation": "native"}, "safari", True)
        with self.assertRaises(ValueError):
            external.check_machine(HOST | dict(device="linux-x64"), "chromium")
        with self.assertRaises(ValueError):
            external.check_machine(HOST | dict(viewport=[390, 844, 3]), "chromium")

    def test_visual_budget_is_bounded_pairwise_and_preserves_alpha(self):
        image = self.base / "example.png"

        def load(raw):
            image.write_bytes(raw)
            return visual.load_image(image, hashlib.sha256(raw).hexdigest())

        base = load(png(40))
        for mode in (1, 2, 3, 4):
            self.assertEqual(visual.difference(base, load(png(40, mode=mode))), (0, 0))
        self.assertEqual(visual.difference(base, load(png(40, patches={1: 41, 2: 39, 3: 41, 6: 41}))), (3, 1))
        for raw in (
            png(40, patches={0: 42}),
            png(40, patches={i * 3: 41 for i in range(4)}),
            png(40, width=321),
        ):
            with self.assertRaisesRegex(ValueError, "screenshot"):
                visual.difference(base, load(raw))
        with self.assertRaisesRegex(ValueError, "screenshots"):
            visual.difference(load(png(40, alpha=True)), load(png(40, alpha=True, patches={3: 254})))
        for raw in (png(40)[:-2], png(40) + b"extra", png(40).replace(b"IDAT", b"dAtA")):
            with self.assertRaises(ValueError):
                load(raw)
        # Two peers can each be within one level of the reference but differ by two.
        folders = {}
        proofs = {}
        for key, v in enumerate((40, 39, 41)):
            folder = folders[key] = self.base / str(key)
            folder.mkdir()
            fingerprints = {}
            for state in visual.STATES:
                data = png(40, patches={0: v})
                (folder / (state + ".png")).write_bytes(data)
                fingerprints[state] = hashlib.sha256(data).hexdigest()
            proofs[key] = dict(images=fingerprints)
        with self.assertRaisesRegex(ValueError, "1 and 2"):
            visual.compare(proofs, folders)

    def test_dependency_traces_are_mandatory_for_traced_servers(self):
        info = dict(
            dependencies=digest("example"), trace=dict(entries=2, files=3, warnings={"native-binary": 1})
        )
        apps.check_provenance(info, "vite-react", True)
        for tool, dynamic, trace in (
            ("krate", True, info["trace"]),
            ("vite-react", False, info["trace"]),
            ("astro", True, None),
            ("astro", True, info["trace"] | dict(warnings={"unrecognized": 1})),
        ):
            with self.assertRaises(ValueError):
                apps.check_provenance(dict(info, trace=trace), tool, dynamic)

    def test_external_ticket_freeze_session_and_binding(self):
        def compile_stub(root, **kwargs):
            dest = apps.release(root, root.name, False)
            shutil.copytree(root / "public", dest)
            (dest / "index.html").write_text("Synthetic external fixture")

        queue = campaign.release_queue(
            IDS,
            tracks=["standard"],
            workloads=["commerce"],
            scales=["small"],
            networks=["local"],
            devices=["ios-current/safari"],
        )
        key = next(iter(queue["jobs"]))
        root = self.root
        with (
            patch.object(study, "compile_project", compile_stub),
            patch.object(study, "provenance", return_value=dict(dependencies=digest("test"), trace=None)),
        ):
            job = external.stage(
                root,
                queue,
                digest(queue),
                key,
                seed=42,
                mode="smoke",
                dependencies=None,
                install=True,
                pilot=None,
                precision=2,
            )
        ticket = read(root / "ticket.json")
        self.assertEqual(job["ticket"], digest(ticket))
        for tool in IDS:
            proof(root, tool, ticket["challenge"])
        adapter = read(root / "adapter-template.json")
        adapter.update(
            operator="test",
            runner_sha256=digest("external runner"),
            device_model="test only",
            network_method="test",
            procedure="test only",
            physical=True,
            measurement_methods=dict.fromkeys(adapter["measurement_methods"], "test"),
        )
        adapter["machine"] = HOST | dict(
            device="ios-current", system="iOS", engine="safari", presentation="native", viewport=[390, 844, 3]
        )
        write(root / "adapter.json", dict(adapter, physical=False))
        with self.assertRaisesRegex(ValueError, "ticket"):
            external.freeze(root, "0" * 64)
        with self.assertRaisesRegex(ValueError, "external"):
            external.freeze(root, job["ticket"])
        write(root / "adapter.json", adapter, replace=True)
        with patch.object(study, "utc", return_value=when(0)):
            pin = external.freeze(root, job["ticket"])
        with self.assertRaisesRegex(ValueError, "adapter"):
            study.validate_plan(root, pin, runtime=True)
        receipts = record(root, pin, external_session=True)
        plan, result = study.verify(root, pin, receipts)
        self.assertEqual(plan["instrument"], adapter["runner_sha256"])
        self.assertEqual(result["issues"], [])
        self.assertIsNone(result["analysis"])
        with self.assertRaises(FileExistsError):
            external.seal(root, pin, 1, when(1), when(1, 3600))
        write(root / "adapter.json", dict(adapter, operator="other"), replace=True)
        with self.assertRaisesRegex(ValueError, "external"):
            study.verify(root, pin, receipts)

    def make_grid(self, ids=IDS, full=False):
        root = self.root
        root.mkdir()
        challenge = 42
        index = dict(
            contract=study.contract(),
            ranked=False,
            checks={},
            ids=ids,
            engines=["chromium"],
            machines={"chromium": HOST},
            workloads=["commerce"],
            scales=["small"],
            tracks=["standard"],
            start=when(1),
            stop=when(2),
            probe=True,
            full=full,
            network="local",
            seed=challenge,
        )
        for tool in ids:
            key = "commerce.small.standard." + tool
            build = root / key
            build.mkdir()
            folder = build / "chromium"
            proof(self.base, tool, challenge)
            (self.base / "conformance" / tool).rename(folder)
            files = {"index.html": [10240, digest(tool)], **hosting.corpus(SCOPE)}
            write(build / "release.json", files)
            release = hosting.deployment(files, False, SCOPE)
            trace = raw(seed=challenge, smoke=not full)
            write(folder / "raw.json", trace)
            result = measurement.reduce_record(trace, SCOPE, challenge, release["bytes"], smoke=not full)
            write(folder / "diagnostics.json", result["diagnostics"])
            index["checks"][key] = dict(
                challenge=challenge,
                evidence=study.digest_tree(build),
                source=apps.source_digest(tool, SCOPE),
                release=release,
                build=dict(dependencies=digest([tool]), trace=None),
            )
        write(root / "checks.json", index)
        return index

    def test_unpaired_full_check_never_claims_visual_equivalence_or_a_ranking(self):
        index = self.make_grid(ids=["krate"], full=True)
        group = checks.audit(self.root, digest(index))
        self.assertFalse(group["ranked"])
        self.assertNotIn("visual", group["checks"])
        (row,) = group["rows"]
        self.assertEqual(row["trace"], "full")
        self.assertEqual(row["visits"], spec.RUN["visits"])
        self.assertEqual(row["rounds"], spec.RUN["cycles"])
        self.assertEqual(row["visual_peers"], 0)
        self.assertNotIn("index", row)
        summary = reporting.integration([(self.root, group)])
        self.assertEqual((summary["full_traces"], summary["visual_comparisons"]), (1, 0))
        self.assertFalse(summary["ranked"])
        folder = self.root / "commerce.small.standard.krate" / "chromium"
        data = read(folder / "checks.json")
        with self.assertRaisesRegex(ValueError, "peer"):
            conformance.acceptance({"krate": data})
        with self.assertRaisesRegex(ValueError, "conformance gate"):
            checks.check_batch({"krate": data | dict(resource_retry=[])}, {"krate": folder})

    def test_short_check_cannot_be_relabelled_as_a_full_run(self):
        index = self.make_grid(ids=["krate"])
        index["full"] = True
        write(self.root / "checks.json", index, replace=True)
        with self.assertRaisesRegex(ValueError, "incomplete"):
            checks.audit(self.root, digest(index))
        for args in [
            (False, True, 2, "local", ["chromium"]),
            (True, False, True, "local", ["chromium"]),
            (True, True, 2, "mobile", ["webkit"]),
            (False, False, 12, "mobile", ["chromium"]),
        ]:
            with self.assertRaises(ValueError):
                checks.validate_trace(*args)

    def test_collector_and_qa_reuse_the_session_evidence_bounds(self):
        trace = raw()
        result = measurement.reduce_record(trace, SCOPE, 42, 10000, smoke=True)
        self.assertEqual(study.turn_issues(trace, result, calibration.LIMITS), [])
        trace["environment"] = trace["environment"][:2]
        self.assertIn("environment sampling gap", study.turn_issues(trace, result, calibration.LIMITS))
        trace["stop"] = when(1, 22)
        with self.assertRaisesRegex(ValueError, "exceeds"):
            study.turn_issues(trace, result, calibration.LIMITS)

    def test_integration_grid_and_preview_require_unchanged_images_and_raw_traces(self):
        root = self.root
        index = self.make_grid()
        key = "commerce.small.standard." + IDS[-1]
        folder = root / key / "chromium"
        build = root / key
        pin = digest(index)
        group = checks.audit(root, pin)
        self.assertEqual(len(group["rows"]), 2)
        summary = reporting.integration([(root, group)], self.base / "preview")
        self.assertEqual(summary["conformance"], 2)
        bundle = self.base / "evidence.zip"
        zip_pin = package.pack(bundle, groups=[(root, group)])
        meta, replayed = package.verify_package(bundle, zip_pin, directory=self.base / "replayed")
        self.assertEqual(meta, dict(kind="checks", pins=[pin]))
        self.assertEqual(replayed, summary)
        self.assertEqual(
            (self.base / "preview/index.html").read_bytes(), (self.base / "replayed/index.html").read_bytes()
        )
        with self.assertRaisesRegex(ValueError, "outside evidence"):
            package.pack(root / "bad.zip", groups=[(root, group)])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            reporting.integration([(root, group)] * 2)
        with self.assertRaisesRegex(ValueError, "receipt"):
            checks.audit(root, "0" * 64)
        image = folder / "initial.png"
        original = image.read_bytes()
        image.write_bytes(png(41))
        with self.assertRaisesRegex(ValueError, "changed integration"):
            checks.audit(root, pin)
        image.write_bytes(original)
        write(folder / "diagnostics.json", {}, replace=True)
        index["checks"][key]["evidence"] = study.digest_tree(build)
        write(root / "checks.json", index, replace=True)
        with self.assertRaisesRegex(ValueError, "diagnostic"):
            checks.audit(root, digest(index))

    def test_challenge_is_shared_by_tracks_but_binds_input_and_seed(self):
        for task in spec.WORKLOADS:
            key = conformance.challenge_hash
            cfg = spec.configuration(task)
            self.assertEqual(key(cfg, 33), key(spec.configuration(task, track="optimized"), 33))
            self.assertNotEqual(key(cfg, 33), key(spec.configuration(task, "medium"), 33))
            self.assertNotEqual(key(cfg, 33), key(cfg, 34))

    def test_catalogue_checks_product_identity_price_and_invalid_input(self):
        script = (("add", "457"), ("increase", ""), ("add", "3"), ("add", "0"))
        error = conformance.oracle("commerce", 1000, script)
        self.assertEqual(error["message"], "Unknown product · 3 items · £201 · 1000 results")
        self.assertEqual(error["rows"], [["Field pack 3", "1 × £23"], ["Field pack 457", "2 × £89"]])
        order = conformance.oracle("commerce", 1000, script + (("checkout", ""),))
        self.assertEqual(order["detail"], "Order confirmed for 1 × Field pack 3, 2 × Field pack 457")
        self.assertIn(("add", "0"), conformance.steps("commerce", 391, hidden=True, size=10000))
        self.assertNotEqual(
            conformance.steps("commerce", 99, size=10000), conformance.steps("commerce", 77, size=10000)
        )

    def test_conformance_is_required_for_every_entrant(self):
        a = proof(self.root, "a", 33)
        b = proof(self.root, "b", 33)
        self.assertEqual(conformance.acceptance({"a": a, "b": b}), spec.SPEC["checks"])
        for field, bad in [
            ("verified", []),
            ("images", {}),
            ("challenge", "a" * 64),
            ("views", []),
            ("requests", ["/"]),
            ("resource_retry", [200]),
        ]:
            with self.assertRaises(ValueError):
                conformance.acceptance({"a": a, "b": b | {field: bad}})

    def test_generated_projects_and_oracle_match_registered_scales(self):
        for task in spec.WORKLOADS:
            for scale in spec.SPEC["scales"]:
                cfg = spec.configuration(task, scale)
                script = conformance.steps(task, 308)
                hidden = conformance.steps(task, 308, hidden=True)
                self.assertNotEqual(script, hidden)
                self.assertEqual(script, conformance.steps(task, 308))
                self.assertEqual(len(script), 6)
                origin = conformance.oracle(task, cfg["size"], ())
                self.assertEqual(conformance.oracle(task, cfg["size"], tuple(script)), origin)
                self.assertEqual(conformance.oracle(task, cfg["size"], tuple(hidden)), origin)
            for tool in spec.PACKAGES:
                cfg = spec.configuration(task)
                normal = apps.sources(tool, cfg)
                optimized = apps.sources(tool, cfg | dict(track="optimized"))
                self.assertNotEqual(normal, optimized)
                self.assertEqual(normal["package-lock.json"], optimized["package-lock.json"])
                self.assertNotIn("node_modules", normal)
                self.assertFalse(any(b"__indexLab" in data for data in normal.values()))
