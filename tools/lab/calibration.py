"""Calibrate through the same input, timing and resource boundaries used for a study."""

from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory

from tools.protocol import number, require

from .browser import frames, launch, navigate, page_for, trace_action
from .hosting import static_server
from .machine import identity, quality, snapshot, utc
from .spec import SPEC, SUITE

LIMITS = dict(
    memory_mib=2048,
    free_mib=2048,
    idle_cpu_pct=25,
    ready_ratio=2.0,
    ready_limit_ms=250,
    idle_drift_pct=5,
    idle_floor_pct=10,
    frame_drift_ms=1.25,
    delay_error_ms=12,
    visible_delay_error_ms=22,
    overhead_ms=3,
    cpu_error_ms=60,
    rate_error=0.50,
    memory_error_mib=24,
    frame_error_ms=2.5,
    sampler_work_ms=5,
    sampler_period_ms=25,
    server_dispatch_ms=50,
    sample_gap_ms=100,
    environment_gap_s=3,
)
PAYLOAD = 512 * 1024


def profile_network(page):
    return page.evaluate("""async () => {
       const fetchOnce = async (path, options) => {
         const start=performance.now();
         const r=await fetch(path,options);
         const len=(await r.arrayBuffer()).byteLength;
         return {len, ms:performance.now()-start};
       };
       const ping=await fetchOnce('/ping',{cache:'no-store'});
       const down=await fetchOnce('/payload',{cache:'no-store'});
       const up=await fetchOnce('/upload',{method:'POST',body:new Uint8Array(128*1024)});
       return {ping,down,up};
    }""")


def host_limits(reference, limits=LIMITS):
    """Apply fixed rules to the pilot on this host. These can only tighten global ceilings."""
    if not reference:
        return dict(
            idle_cpu_pct=limits["idle_cpu_pct"],
            ready_ms=[0, limits["ready_limit_ms"]],
            frame_ms=[1000 / 60 - limits["frame_error_ms"], 1000 / 60 + limits["frame_error_ms"]],
        )
    require(
        not reference["issues"] and number(reference["ready_ms"]) and reference["ready_ms"] > 0,
        "invalid baseline",
    )
    anchor = reference["ready_ms"]
    max_idle = max(limits["idle_floor_pct"], reference["idle_peak_pct"] + limits["idle_drift_pct"])
    frame = reference["frame_ms"]
    return dict(
        idle_cpu_pct=min(limits["idle_cpu_pct"], max_idle),
        ready_ms=[
            anchor / limits["ready_ratio"],
            min(limits["ready_limit_ms"], anchor * limits["ready_ratio"]),
        ],
        frame_ms=[
            max(1000 / 60 - limits["frame_error_ms"], frame - limits["frame_drift_ms"]),
            min(1000 / 60 + limits["frame_error_ms"], frame + limits["frame_drift_ms"]),
        ],
    )


def examine(record, limits=LIMITS, baseline=None):
    """Recompute all checks from measurements. Never trust a stored pass flag."""
    require(len(record["idle"]) == 3, "missing idle measurement")
    cutoffs = host_limits(baseline, limits)
    issues = quality(record["idle"], dict(limits, idle_cpu_pct=cutoffs["idle_cpu_pct"]), idle=True)
    idle_peak = max(row["cpu_pct"] for row in record["idle"])
    probes = record["probes"]
    require(
        len(probes) == 4
        and all(type(r["instrumented"]) is bool for r in probes)
        and [r["instrumented"] for r in probes] == [False, True, True, False],
        "incomplete overhead pairs",
    )
    timing = [r for r in probes if r["instrumented"]]
    require(
        all(len(r["mutations"]) == 9 for r in probes)
        and all(len(r["interactions"]) == 6 and number(r["ready_ms"]) and r["ready_ms"] > 0 for r in timing),
        "missing instrument checks",
    )
    values, visible = [], []
    for probe in timing:
        actions = probe["interactions"]
        previous = probe["ready_ms"]
        for i, measurement in enumerate(actions):
            boundaries = [
                measurement[k] for k in ("start", "dispatch", "click", "commit", "present", "settled")
            ]
            require(
                measurement["action"] == ("delay" if i % 2 else "instant")
                and measurement["revision"] == i + 1
                and measurement["confirmed"] is True
                and all(map(number, boundaries))
                and previous <= boundaries[0]
                and boundaries == sorted(boundaries),
                "invalid instrument timing",
            )
            previous = boundaries[-1]
        for instant, delayed in zip(actions[::2], actions[1::2], strict=True):
            values.append((delayed["commit"] - delayed["click"]) - (instant["commit"] - instant["click"]))
            visible.append((delayed["present"] - delayed["start"]) - (instant["present"] - instant["start"]))
    if any(abs(50 - n) > limits["delay_error_ms"] for n in values):
        issues.append("controlled delay")
    if abs(median(visible) - 50) > limits["visible_delay_error_ms"]:
        issues.append("visible delay")
    costs = []
    for mode in (False, True):
        trials = [m for p in probes if p["instrumented"] == mode for m in p["mutations"]]
        require(len(trials) == 18, "incorrect DOM trial count")
        require(all(number(r["elapsed"]) and number(r["height"]) for r in trials), "invalid DOM trial")
        if not all(r["count"] == 500 and r["height"] > 0 for r in trials):
            issues.append("DOM mutation")
        costs.append(median(r["elapsed"] for r in trials))
    if abs(costs[1] - costs[0]) > limits["overhead_ms"]:
        issues.append("observer overhead")
    mem = record["memory"]
    require(len(mem) == 4 and all(number(n) and n > 0 for n in mem), "missing RSS evidence")
    if (
        record["retained"] != [i * 16 * 2**20 for i in (1, 2, 3)]
        or abs(mem[-1] - mem[0] - 48) > limits["memory_error_mib"]
    ):
        issues.append("retained memory")
    cpu = record["cpu"]
    if not (
        type(cpu["iterations"]) is int
        and cpu["iterations"] > 0
        and number(cpu["measured"])
        and number(cpu["elapsed"])
        and 98 <= cpu["elapsed"] <= 140
        and abs(cpu["elapsed"] - cpu["measured"]) <= limits["cpu_error_ms"]
    ):
        issues.append("CPU counter")
    gaps, stalled = record["frames"], record["stalled"]
    require(
        len(gaps) == 30 and len(stalled) == 12 and all(number(n) and n > 0 for n in gaps + stalled),
        "missing display samples",
    )
    if not cutoffs["frame_ms"][0] <= median(gaps) <= cutoffs["frame_ms"][1] or max(stalled) < 60:
        issues.append("frame cadence")
    network = record["network"]
    require(
        all(number(network[k]["ms"]) and type(network[k]["len"]) is int for k in ("up", "down", "ping")),
        "invalid network measurement",
    )
    preset = SPEC["network"][record["profile"]]
    if network["down"]["len"] != PAYLOAD or network["up"]["len"] != 1 or network["ping"]["len"] != 1:
        issues.append("response bytes")
    for direction, size in (("down", PAYLOAD), ("up", 128 * 1024)):
        speed = preset[direction + "_mbps"]
        rtt = preset["rtt_ms"]
        if speed:
            expected = 1000 * size / (speed * 125000) + rtt
            if abs(network[direction]["ms"] - expected) > max(45, limits["rate_error"] * expected):
                issues.append(direction + " throughput")
            if abs(network["ping"]["ms"] - rtt) > max(30, rtt * 0.50):
                issues.append("network latency")
        elif network[direction]["ms"] > 300:
            issues.append("loopback latency")
    ready = median(r["ready_ms"] for r in timing)
    require(ready > 0, "missing empty reference")
    if not cutoffs["ready_ms"][0] <= ready <= cutoffs["ready_ms"][1]:
        issues.append("blank reference drift")
    return dict(
        issues=sorted(set(issues)),
        idle_peak_pct=idle_peak,
        host_limits=cutoffs,
        observer_ms=costs[1] - costs[0],
        ready_ms=ready,
        delay_ms=median(values),
        visible_delay_ms=median(visible),
        memory_mib=mem[-1] - mem[0],
        frame_ms=median(gaps),
    )


def calibrate(pw, root, engine="chromium", network="local"):
    from .hosting import Static

    class KnownBytes(Static):
        def do_POST(self):
            size = int(self.headers.get("Content-Length", "0"))
            if self.path != "/upload" or size != 128 * 1024 or len(self.rfile.read(size)) != size:
                self.send_error(400)
                return
            self.send_response(200)
            self.send_header("Content-Length", "1")
            self.end_headers()
            self.wfile.write(b"x")

    idle = [snapshot(root, 1.0) for _ in range(3)]
    record = dict(at=utc(), idle=idle, profile=network, probes=[])
    with TemporaryDirectory(dir=root) as tmp:
        folder = Path(tmp)
        (folder / "index.html").write_bytes((SUITE / "calibration.html").read_bytes())
        (folder / "payload").write_bytes(bytes(PAYLOAD))
        (folder / "ping").write_bytes(b"1")
        with static_server(folder, KnownBytes) as url, launch(pw, engine) as (browser, pid):
            record["machine"] = identity(browser, engine, root)
            for mode in (False, True, True, False):
                with page_for(browser, "local", instrument=mode) as page:
                    row = dict(instrumented=mode)
                    if mode:
                        row.update(navigate(page, url))
                        row["interactions"] = [
                            trace_action(page, i, "delay" if i % 2 else "instant", "") for i in range(6)
                        ]
                    else:
                        page.goto(url)
                    page.evaluate("mutate()")
                    row["mutations"] = [page.evaluate("mutate()") for _ in range(9)]
                    record["probes"].append(row)
            with page_for(browser, network) as page:
                navigate(page, url)
                record["network"] = profile_network(page)
                record["frames"] = frames(page, 30)
                record["stalled"] = frames(page, 12, pause=75)
                tree = pid.sample()
                try:
                    record["cpu"] = page.evaluate("work()")
                    tree.close()
                    record["cpu"]["measured"] = tree.cpu
                finally:
                    tree.stop()
                tree = pid.sample()
                try:
                    rss = [tree.records[-1]["rss_mib"]]
                    record["retained"] = []
                    for _ in range(3):
                        record["retained"].append(page.evaluate("allocate()"))
                        page.wait_for_timeout(100)
                        rss.append(tree.records[-1]["rss_mib"])
                    tree.close()
                    record["memory"] = rss
                finally:
                    tree.stop()
    return record
