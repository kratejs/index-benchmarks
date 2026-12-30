"""Timed web journeys. The independent reducer also runs on unpacked evidence."""

import math
from contextlib import contextmanager
from itertools import pairwise
from statistics import median
from time import perf_counter, perf_counter_ns, sleep

from tools.protocol import nearest, number, require, sha

from .browser import frames, launch, local_only, navigate, page_for, trace_action
from .conformance import oracle, steps
from .hosting import burst, serve
from .machine import monitor, package_joules, utc
from .spec import RUN, score, total


@contextmanager
def sampling(pid, *, window=None):
    tree = pid.sample(window=window)
    try:
        yield tree
        tree.close()
    finally:
        tree.stop()


def warmup(pw, root, tool, config, engine):
    dynamic = config["workload"] == "dynamic"
    with serve(root, tool, dynamic) as (url, _), launch(pw, engine) as (browser, _):
        with page_for(browser, config["network"]) as page:
            return navigate(page, url)


def journey(page, task, size, seed):
    items = steps(task, seed, size=size)
    actions = []
    page.evaluate("""() => {
        const a=window.__frames=[];
        let last;
        function tick(now){
          if(last!==undefined)a.push(now-last);
          last=now;
          __indexLab.lastFrame=now;
          window.__frameRequest=requestAnimationFrame(tick);
        }
        window.__frameRequest=requestAnimationFrame(tick);
    }""")
    for n, (key, value) in enumerate(items):
        action = trace_action(page, n, key, value)
        actions.append(action)
    details = page.evaluate("""() => {
      cancelAnimationFrame(__frameRequest);
      const t=window.__indexLab;
      return {frames:__frames,events:t.events.splice(0),longFrames:t.longFrames.splice(0),
              longTasks:t.tasks.splice(0),lcp:t.lcp};
    }""")
    return dict(actions=actions, **details)


def cycles(config, smoke):
    if smoke:
        return 2
    if config["workload"] == "workspace":
        return config["size"] * 12
    return RUN["cycles"]


def memory_window(page, tree, origin):
    """Wait for actual post-idle samples even when the OS coalesces timers."""
    since = perf_counter_ns()
    page.wait_for_timeout(220)
    while True:
        if tree.error:
            raise tree.error
        observed = [s for s in list(tree.records)[-10:] if s["t_ns"] >= since]
        if len(observed) == 10:
            return ([s["rss_mib"] for s in observed], [(s["t_ns"] - origin) / 1e6 for s in observed])
        require(perf_counter_ns() - since < 3_000_000_000, "missing ten fresh idle memory readings")
        sleep(0.02)


def soak(page, pid, config, seed, smoke):
    """Repeat in one live document. Keep both endpoint windows and every action."""
    task = config["workload"]
    fixed = task == "workspace" and not smoke
    rounds = []
    origin = perf_counter_ns()
    start = origin / 1e9
    # Two hours of 10 ms samples must not make the controller a source of memory pressure.
    with sampling(pid, window=128) as tree:
        initial, initial_at = memory_window(page, tree, origin)
        for i in range(cycles(config, smoke)):
            if fixed:
                sleep(max(0, start + 5 * i - perf_counter()))
            row = journey(page, task, config["size"], seed)
            row["elapsed_s"] = perf_counter() - start
            row["rss_mib"] = tree.records[-1]["rss_mib"]
            rounds.append(row)
            # Release references to processed actions and event history in the instrument.
            page.evaluate("() => { __indexLab.actions.length = 0; }")
        if fixed:
            sleep(max(0, start + config["size"] * 60 - perf_counter()))
        final, final_at = memory_window(page, tree, origin)
    return dict(
        rounds=rounds,
        initial=initial,
        initial_at_ms=initial_at,
        final=final,
        final_at_ms=final_at,
        duration_s=perf_counter() - start,
    )


def measure(pw, root, tool, config, engine, seed, *, smoke=False):
    task, size = config["workload"], config["size"]
    dynamic = task == "dynamic"
    visits = []
    record = dict(start=utc(), visits=visits)
    errors = []
    count = 1 if smoke else RUN["visits"]
    with monitor(root) as env, serve(root, tool, dynamic) as (url, server):
        if dynamic:
            # The server burst and client journeys have separate process boundaries.
            record["burst"] = burst(url, server, size)
        target = url + ("?user=29" if dynamic else "")
        for i in range(count):
            with launch(pw, engine) as (browser, pid), page_for(browser, config["network"]) as page:
                local_only(page, url, errors)
                # A power or display change can throttle rAF after calibration.
                # Use an empty document outside the resource and timing windows.
                reference_frames = frames(page, 12)
                with sampling(pid) as tree:
                    cold = navigate(page, target)
                    loaded_at = len(tree.records) - 1
                    trip = journey(page, task, size, seed)
                    active_at = len(tree.records) - 1
                    # Include lazy imports or deferred requests from the first journey.
                    delivery = page.evaluate("() => __indexLab.delivery()")
                    repeat = navigate(page, target, repeat=True)
                rows = tree.records
                visits.append(
                    dict(
                        cold=cold,
                        control_frames=reference_frames,
                        repeat=repeat,
                        journey=trip,
                        delivery=delivery,
                        phase_ends=[loaded_at, active_at],
                        cpu_samples_ms=[s["cpu_ms"] for s in rows],
                        storage_bytes=rows[-1]["io_bytes"],
                        peak_processes=max(s["processes"] for s in rows),
                        peak_threads=max(s["threads"] for s in rows),
                        sample_work_ms=[s["sample_work_ms"] for s in rows],
                        rss_mib=[s["rss_mib"] for s in rows],
                        sample_ms=[(s["t_ns"] - rows[0]["t_ns"]) / 1e6 for s in rows],
                    )
                )
                if i == count - 1:
                    record["scroll"] = frames(page, 30 if smoke else RUN["frames"], move=True)
                    page.evaluate("scrollTo(0,0)")
                    record["soak"] = soak(page, pid, config, seed, smoke)
                    page.goto("about:blank")
                    record["closing_frames"] = frames(page, 12)
    require(not errors, "late page or network errors")
    return dict(record, environment=env, stop=utc())


def readings(values, *, zero=False, count=None):
    require(
        type(values) is list
        and values
        and (count is None or len(values) == count)
        and all(number(x) and (zero or x > 0) for x in values),
        "invalid timing or counter series",
    )
    return values


def action_times(journey, config, seed, offset):
    task = config["workload"]
    script = steps(task, seed, size=config["size"])
    actions = journey["actions"]
    require(len(actions) == len(script), "incomplete user journey")
    times = []
    previous = 0
    for n, (item, (key, _)) in enumerate(zip(actions, script, strict=True)):
        expected = oracle(task, config["size"], tuple(script[: n + 1]))
        require(
            item["action"] == key
            and item["revision"] == offset + n + 1
            and item["before"] == str(offset + n)
            and item["output"] == expected["message"]
            and item["confirmed"] is True
            and item["detail"] == expected["detail"]
            and item["rowCount"] == len(expected["rows"])
            and item["edges"] == ([expected["rows"][0], expected["rows"][-1]] if expected["rows"] else []),
            "wrong action or visible state",
        )
        timestamps = [item[k] for k in ("start", "dispatch", "click", "commit", "present", "settled")]
        require(
            all(map(number, timestamps))
            and timestamps == sorted(timestamps)
            and item["start"] >= previous
            and item["present"] > item["start"]
            and number(item["handlerEnd"])
            and item["click"] <= item["handlerEnd"] <= item["present"],
            "non-monotonic action",
        )
        previous = item["settled"]
        times.append(item["present"] - item["start"])
    return times


def count_requests(entries):
    from collections import Counter

    return Counter((x["path"], x["kind"], x["bytes"], x["body"], x["decoded"]) for x in entries)


def cpu_phases(visit):
    samples = visit["cpu_samples_ms"]
    a, b = visit["phase_ends"]
    return samples[a], samples[b] - samples[a], samples[-1] - samples[b]


def delivery_bytes(entries):
    require(
        type(entries) is list and entries and entries[0]["kind"] == "document", "missing resource inventory"
    )
    for item in entries:
        require(
            type(item["path"]) is str
            and (item["path"].startswith("/") or item["path"] == "(inline)")
            and "?" not in item["path"]
            and "#" not in item["path"]
            and type(item["kind"]) is str
            and all(type(item[k]) is int and item[k] >= 0 for k in ("bytes", "body", "decoded")),
            "invalid resource entry",
        )
    return sum(item["bytes"] for item in entries)


def navigation(row, kind):
    require(
        row["navigation"] == kind
        and type(row["requests"]) is int
        and row["requests"] > 0
        and all(type(row[k]) is int and row[k] >= 0 for k in ("body_bytes", "transfer_bytes"))
        and number(row["ready_ms"])
        and row["ready_ms"] > 0
        and number(row["ttfb_ms"])
        and row["requests"] == len(row["resources"])
        and row["transfer_bytes"] == delivery_bytes(row["resources"])
        and row["body_bytes"] == sum(x["body"] for x in row["resources"])
        and all(number(row[k]) for k in ("document_ms", "dom_loaded_ms"))
        and all(row[k] is None or number(row[k]) for k in ("fcp_ms", "lcp_ms")),
        "invalid navigation",
    )
    if kind == "navigate":
        require(row["body_bytes"] and row["transfer_bytes"], "no cold delivery evidence")


def counters(data):
    cpu = readings(data["cpu_samples_ms"], zero=True)
    rss = readings(data["rss_mib"], count=len(cpu))
    times = readings(data["sample_ms"], count=len(cpu), zero=True)
    readings(data["sample_work_ms"], count=len(cpu), zero=True)
    require(len(times) >= 2 and times[0] == 0 and all(b > a for a, b in pairwise(times)), "sample cadence")
    require(cpu[0] == 0 and cpu[-1] > 0 and all(b >= a for a, b in pairwise(cpu)), "invalid cumulative CPU")
    return cpu[-1], rss, [b - a for a, b in pairwise(times)]


def reduce_record(record, config, seed, release_bytes, *, smoke=False):
    visits = record["visits"]
    count = 1 if smoke else RUN["visits"]
    require(
        len(visits) == count and type(release_bytes) is int and release_bytes > 0, "incomplete release/visits"
    )
    cold, warm, rss, cpu, transfer, interactions, gaps, jitter = [], [], [], [], [], [], [], []
    control = [median(readings(v["control_frames"], count=12)) for v in visits]
    control.append(median(readings(record["closing_frames"], count=12)))
    diagnostics = {
        "coalesced_frames": 0,
        "control_frame_min_ms": min(control),
        "control_frame_max_ms": max(control),
    }
    work_samples = []
    for visit in visits:
        navigation(visit["cold"], "navigate")
        navigation(visit["repeat"], "reload")
        cold.append(visit["cold"]["ready_ms"])
        warm.append(visit["repeat"]["ready_ms"])
        delivery = visit["delivery"]
        # Defer to the browser's inventory of completed requests after the journey.
        # Resource Timing can sort new entries into the middle of the list.
        required = visit["cold"]["resources"]
        require(count_requests(required) <= count_requests(delivery), "missing cold request")
        transfer.append(delivery_bytes(delivery))
        work, memory, periods = counters(visit)
        work_samples.extend(visit["sample_work_ms"])
        loaded_at, active_at = visit["phase_ends"]
        require(
            type(loaded_at) is int and type(active_at) is int and 0 <= loaded_at <= active_at < len(memory),
            "missing CPU phases",
        )
        cpu.append(work)
        jitter.extend(periods)
        rss.extend(memory)
        trip = visit["journey"]
        interactions.extend(action_times(trip, config, seed, 0))
        require(
            trip["actions"][0]["start"] >= cold[-1]
            and visit["sample_ms"][-1] + 5 >= trip["actions"][-1]["settled"] + warm[-1],
            "truncated visit sampling window",
        )
        # Several callbacks can share the same rendering opportunity in
        # Firefox. Retain them in the raw trace and count that timestamp once.
        gaps.extend(t for t in readings(trip["frames"], zero=True) if t)
        diagnostics["coalesced_frames"] += trip["frames"].count(0)
    for series in (cold, warm, cpu, transfer):
        readings(series, count=count)
    require(all(type(x) is int for x in transfer), "invalid byte count")
    require(len(gaps) >= count * 6, "missing active frames")
    readings(record["scroll"], count=30 if smoke else RUN["frames"])
    soak_run = record["soak"]
    initial, final = (median(readings(soak_run[k], count=10)) for k in ("initial", "final"))
    rounds = soak_run["rounds"]
    require(len(rounds) == cycles(config, smoke), "incomplete sustained run")
    elapsed = readings([r["elapsed_s"] for r in rounds])
    retained = readings([r["rss_mib"] for r in rounds])
    endpoints = [readings(soak_run[name + "_at_ms"], count=10) for name in ("initial", "final")]
    idle_periods = [b - a for times in endpoints for a, b in pairwise(times)]
    require(
        all(x > 0 for x in idle_periods)
        and endpoints[0][-1] < 1000 * elapsed[0]
        and 1000 * elapsed[-1] < endpoints[1][0]
        and endpoints[1][-1] <= 1000 * soak_run["duration_s"],
        "memory window timing",
    )
    diagnostics.update(idle_sample_p95_ms=nearest(idle_periods, 95), idle_sample_max_ms=max(idle_periods))
    require(
        number(soak_run["duration_s"])
        and elapsed[-1] <= soak_run["duration_s"]
        and all(a < b for a, b in pairwise(elapsed)),
        "sustained timing mismatch",
    )
    if config["workload"] == "workspace" and not smoke:
        require(
            soak_run["duration_s"] >= 60 * config["size"]
            and all(i * 5 <= r["elapsed_s"] < (i + 1) * 5 for i, r in enumerate(rounds)),
            "missed workspace cadence",
        )
    batches = [action_times(row, config, seed, i * 6) for i, row in enumerate(rounds)]
    require(
        all(r["actions"][-1]["settled"] < s["actions"][0]["start"] for r, s in pairwise(rounds)),
        "sustained document restarted",
    )
    width = max(1, len(batches) // 5)
    first = median(x for batch in batches[:width] for x in batch)
    last = median(x for batch in batches[-width:] for x in batch)
    missed = sum(max(0, math.floor(ms * 60 / 1000 + 0.5) - 1) for ms in gaps)
    metrics = dict(
        interaction_p95_ms=nearest(interactions, 95),
        cold_ready_ms=median(cold),
        repeat_ready_ms=median(warm),
        median_rss_mib=median(rss),
        peak_rss_mib=max(rss),
        retained_mib=max(0, final - initial),
        cpu_ms_per_journey=median(cpu),
        frame_p95_ms=nearest(gaps, 95),
        missed_pct=100 * missed / (len(gaps) + missed),
        transfer_kib=median(transfer) / 1024,
        slowdown_pct=max(0, 100 * (last / first - 1)),
        release_kib=release_bytes / 1024,
    )
    require(("burst" in record) == (config["workload"] == "dynamic"), "server coverage mismatch")
    if config["workload"] == "dynamic":
        burst_run = record["burst"]
        n = config["size"]
        issued = readings(burst_run["issued_ms"], count=n, zero=True)
        ttfb = readings(burst_run["first_ms"], count=n)
        ends = readings(burst_run["complete_ms"], count=n)
        server_cpu, server_memory, server_jitter = counters(burst_run)
        require(
            all(a <= b <= c for a, b, c in zip(issued, ttfb, ends, strict=True))
            and burst_run["verified_users"] == list(range(1, n + 1))
            and len(burst_run["http_chunks"]) == len(burst_run["body_bytes"]) == n
            and len(burst_run["body_sha256"]) == len(set(burst_run["body_sha256"])) == n
            and all(sha(x) for x in burst_run["body_sha256"])
            and all(type(x) is int and x > 0 for x in burst_run["body_bytes"])
            and all(type(x) is int and x >= 0 for x in burst_run["http_chunks"]),
            "invalid SSR responses",
        )
        require(burst_run["sample_ms"][-1] + 5 >= max(ends), "truncated server sampling window")
        diagnostics["server_dispatch_ms"] = max(issued)
        diagnostics["server_sample_max_ms"] = max(server_jitter)
        diagnostics["server_sample_p95_ms"] = nearest(server_jitter, 95)
        diagnostics["server_work_median_ms"] = median(burst_run["sample_work_ms"])
        work_samples.extend(burst_run["sample_work_ms"])
        diagnostics["server_responses_per_s"] = 1000 * n / max(ends)
        diagnostics["server_first_ms"] = median(ttfb)
        diagnostics["server_first_p95_ms"] = nearest(ttfb, 95)
        diagnostics["server_tail_ms"] = median(b - a for a, b in zip(ttfb, ends, strict=True))
        diagnostics["server_response_kib"] = median(burst_run["body_bytes"]) / 1024
        diagnostics["server_multichunk_pct"] = 100 * sum(x > 1 for x in burst_run["http_chunks"]) / n
        metrics.update(
            server_p95_ms=nearest(ends, 95), server_cpu_ms=server_cpu / n, server_peak_mib=max(server_memory)
        )
    actions = [item for v in visits for item in v["journey"]["actions"]]
    events = [e for v in visits for e in v["journey"]["events"] if e["kind"] == "click"]
    for event in events:
        require(
            all(number(event[key]) for key in ("start", "duration", "processing", "presentation")),
            "invalid event timing",
        )
    for k in ("lcp_ms", "fcp_ms", "ttfb_ms"):
        samples = [v["journey"]["lcp"] if k == "lcp_ms" else v["cold"][k] for v in visits]
        if all(number(x) for x in samples):
            diagnostics[k] = median(samples)
    diagnostics.update(
        sample_work_median_ms=median(work_samples),
        sample_work_p95_ms=nearest(work_samples, 95),
        soak_peak_mib=max(retained),
        soak_duration_s=soak_run["duration_s"],
        interaction_median_ms=median(interactions),
        interaction_max_ms=max(interactions),
        first_window_ms=first,
        last_window_ms=last,
        long_tasks=sum(len(v["journey"]["longTasks"]) for v in visits),
        long_frames=sum(len(v["journey"]["longFrames"]) for v in visits),
        cold_requests=median(v["cold"]["requests"] for v in visits),
        repeat_transfer_kib=median(v["repeat"]["transfer_bytes"] for v in visits) / 1024,
        delay_ms=median(a["dispatch"] - a["start"] for a in actions),
        update_ms=median(a["commit"] - a["click"] for a in actions),
        dispatch_to_click_ms=median(a["click"] - a["dispatch"] for a in actions),
        handler_ms=median(a["handlerEnd"] - a["click"] for a in actions),
        post_presentation_ms=median(a["settled"] - a["present"] for a in actions),
        presentation_proxy_ms=median(a["present"] - a["commit"] for a in actions),
        settle_proxy_ms=median(a["settled"] - a["start"] for a in actions),
        event_timing_count=len(events),
        retained_delta_mib=final - initial,
        sample_p95_ms=nearest(jitter, 95),
        sample_max_ms=max(jitter),
        scroll_frame_p95_ms=nearest(record["scroll"], 95),
    )
    if events:
        diagnostics["observed_click_processing_ms"] = median(e["processing"] for e in events)
    for phase in ("document_ms", "dom_loaded_ms"):
        diagnostics[phase] = median(v["cold"][phase] for v in visits)
    for phase, samples in zip(
        ("load_cpu_ms", "action_cpu_ms", "reload_cpu_ms"),
        zip(*(cpu_phases(v) for v in visits), strict=True),
        strict=True,
    ):
        diagnostics[phase] = median(samples)
    diagnostics["script_kib"] = (
        median(
            sum(
                x["body"]
                for x in v["delivery"]
                if x["kind"] == "script" or x["path"].endswith((".js", ".mjs"))
            )
            for v in visits
        )
        / 1024
    )
    diagnostics["deferred_requests"] = median(len(v["delivery"]) - v["cold"]["requests"] for v in visits)
    for key in ("peak_processes", "peak_threads", "storage_bytes"):
        values = [visit.get(key) for visit in visits]
        if all(x is not None for x in values):
            require(
                all(type(v) is int and v >= (0 if key == "storage_bytes" else 1) for v in values),
                "invalid resource diagnostic",
            )
            diagnostics[key] = max(values) if key.startswith("peak_") else median(values)
    energy = package_joules(record["environment"])
    if energy is not None:
        diagnostics["system_package_joules"] = energy
    axes = score(metrics, config["workload"])
    return dict(metrics=metrics, diagnostics=diagnostics, axes=axes, index=total(axes))
