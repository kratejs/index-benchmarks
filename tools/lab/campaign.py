"""Prepare a release queue and combine only complete, comparable study returns."""

import itertools
import math
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean

from tools.protocol import digest, nearest, read, require, sha
from tools.study import file_hash

from .analysis import (
    cluster_means,
    contrasts,
    critical_t,
    guarded_interval,
    paired_rows,
    resamples,
    sensitivity,
    verdict,
)
from .evidence import contract, method
from .governance import eligibility
from .spec import (
    PACKAGES,
    PINS,
    RUN,
    SPEC,
    SSR,
    WEIGHTS,
    WORKLOADS,
    configuration,
    seed_for,
    total,
)
from .study import clock


def versions():
    return {
        tool: dict(
            version=read(PINS / tool / "package.json")["dependencies"][package],
            lock=file_hash(PINS / tool / "package-lock.json"),
        )
        for tool, package in PACKAGES.items()
    }


def release_queue(ids, *, tracks, workloads, scales, networks, devices, previous=None):
    """One job per cell. Each release re-tests its full control cohort, even unchanged tools."""
    require(len(ids) >= 2 and set(ids) <= PACKAGES.keys(), "choose pinned entrants")
    pairs = [item.split("/") for item in devices]
    for device, engine in pairs:
        require(engine in SPEC["devices"][device], "unregistered device and browser pair")
    for values in (ids, tracks, workloads, scales, networks, devices):
        require(values and len(values) == len(set(values)), "empty or duplicate selection")
    releases = {k: v for k, v in versions().items() if k in ids}
    changed = [k for k in releases if previous is None or releases[k] != previous["releases"].get(k)]
    jobs = {}
    for track, task, scale, net, (device, engine) in itertools.product(
        tracks, workloads, scales, networks, pairs
    ):
        config = configuration(task, scale, track, net)
        excluded = {k: "No production SSR adapter" for k in ids if task == "dynamic" and k not in SSR}
        admitted = [k for k in ids if k not in excluded]
        native = device.startswith(("ios", "android")) or engine == "safari"
        remote = (
            native or device.startswith("windows-") or (net != "local" and engine not in ("chromium", "edge"))
        )
        key = ".".join((track, task, scale, net, device, engine))
        jobs[key] = dict(
            config=config,
            device=device,
            engine=engine,
            ids=admitted,
            excluded=excluded,
            adapter="external" if remote else "local",
            runnable=len(admitted) >= 2,
        )
    return dict(
        version=SPEC["version"],
        contract=contract(),
        method=method(),
        releases=releases,
        changed=changed,
        prior=digest(previous) if previous else None,
        method_changed=bool(previous and previous.get("method") != method()),
        policy="equal-os-within-workload-v1",
        aggregation=file_hash(Path(__file__)),
        ids=ids,
        jobs=jobs,
    )


def validate_queue(queue):
    """Rebuild the full design to detect hand-edited exclusions or missing combinations."""
    jobs = list(queue["jobs"].values())

    def values(key):
        return list(dict.fromkeys(j["config"][key] for j in jobs))

    expected = release_queue(
        queue["ids"],
        tracks=values("track"),
        workloads=values("workload"),
        scales=values("scale"),
        networks=values("network"),
        devices=list(dict.fromkeys(j["device"] + "/" + j["engine"] for j in jobs)),
    )
    changes = {"prior", "changed", "method_changed"}
    require(
        set(queue) == set(expected) and all(queue[k] == expected[k] for k in expected.keys() - changes),
        "campaign differs from the full registered design or current release pins",
    )
    changed = queue["changed"]
    require(
        type(queue["method_changed"]) is bool
        and type(changed) is list
        and len(changed) == len(set(changed))
        and set(changed) <= set(queue["ids"])
        and (
            sha(queue["prior"])
            if queue["prior"] is not None
            else all(queue[k] == expected[k] for k in changes)
        ),
        "invalid release ancestry",
    )


def shares(jobs):
    """Workload share, then equal OS, device, browser, scale and network within the selected design."""
    paths = {}
    children = defaultdict(set)
    for name, job in jobs.items():
        c = job["config"]
        path = (
            c["workload"],
            job["device"].split("-")[0],
            job["device"],
            job["engine"],
            c["scale"],
            c["network"],
        )
        paths[name] = path
        for i, k in enumerate(path):
            children[path[:i]].add(k)
    denom = sum(WORKLOADS[w]["weight"] for w in children[()])
    answer = {}
    for name, path in paths.items():
        fraction = WORKLOADS[path[0]]["weight"] / denom
        for depth in range(1, len(path)):
            fraction /= len(children[path[:depth]])
        answer[name] = fraction
    require(math.isclose(sum(answer.values()), 1), "invalid shares")
    return answer


def validate_binding(queue, key, plan, queue_pin):
    expected = queue["jobs"][key]
    require((plan["adapter"] == "local") == (expected["adapter"] == "local"), "wrong collector")
    require(plan["queue"] == [queue_pin, key], "return not bound to this preregistration")
    require(expected["runnable"], "no comparable cohort")
    require(
        plan["contract"] == queue["contract"]
        and plan["config"] == expected["config"]
        and plan["ids"] == expected["ids"]
        and plan["machine"].get("device") == expected["device"]
        and plan["engine"] == expected["engine"],
        "return for wrong campaign cell",
    )
    for tool, meta in plan["builds"].items():
        require(
            dict(version=meta["version"], lock=meta["lock"]) == queue["releases"][tool], "release mismatch"
        )


def validate_return(queue, key, plan, report, queue_pin):
    require(eligibility(plan, report), "unqualified return")
    validate_binding(queue, key, plan, queue_pin)


def check_returns(queue, returns):
    """Check the entire submission, including partially filled tracks."""
    validate_queue(queue)
    require(returns.keys() <= queue["jobs"].keys(), "unknown campaign cell")
    pin = digest(queue)
    devices, engines = {}, {}
    windows = defaultdict(list)
    for key, (plan, report) in returns.items():
        validate_return(queue, key, plan, report, pin)
        machine = plan["machine"]
        label = machine["device"]
        hw = {k: machine[k] for k in ("system", "cpu", "cores", "ram_mib", "os", "architecture")}
        require(devices.setdefault(label, hw) == hw, "mixed hardware in a single slot")
        slot = label, machine["engine"]
        settings = {
            k: machine.get(k)
            for k in (
                "browser",
                "graphics",
                "viewport",
                "presentation",
                "node",
                "npm",
                "python",
                "playwright",
                "psutil",
            )
        }
        require(engines.setdefault(slot, settings) == settings, "mixed browser builds or rendering settings")
        require(len(report["windows"]) == report["analysis"]["sessions"], "missing campaign sessions")
        for window in report["windows"]:
            windows[label].append((clock(window["start"]), clock(window["stop"])))
    for events in windows.values():
        last = None
        for start, stop in sorted(events):
            require(start < stop and (last is None or last <= start), "overlapping measurement on one device")
            last = stop
    return pin


def components(jobs, returns, policy, included):
    """Descriptive slices retain fixed relative shares within each selected condition."""
    by_level = defaultdict(lambda: defaultdict(list))
    for key, job in jobs.items():
        settings = {k: job["config"][k] for k in ("workload", "scale", "network")}
        settings.update(device=job["device"], engine=job["engine"])
        for dimension, level in settings.items():
            by_level[dimension][level].append(key)
    result = []
    for dimension, groups in by_level.items():
        if len(groups) < 2:
            continue
        for level, cells in groups.items():
            share = math.fsum(policy[k] for k in cells)
            scores = {
                i: math.fsum(policy[k] * returns[k][1]["analysis"]["entries"][i]["index"] for k in cells)
                / share
                for i in included
            }
            result.append(
                dict(dimension=dimension, level=level, share=share, cells=len(cells), scores=scores)
            )
    return result


def clustered_draws(returns, policy, included, averages, queue_pin):
    """Resample a shared machine-day once, preserving dependence between cells.

    A day contributes the sum of its centered session means at the frozen cell
    weights. In a complete balanced design this is ordinary paired resampling of
    whole days. Centering in each cell retains its exact share on sparse days.
    """
    calendar = defaultdict(list)
    independent = []
    sizes = []
    for key, w in policy.items():
        plan, report = returns[key]
        _, sessions = paired_rows(report["rows"])
        units = cluster_means(sessions, included, WEIGHTS)
        windows = report["windows"]
        require(len(units) == len(windows) >= RUN["minimum_sessions"], "session evidence incomplete")
        sizes.append(len(units))
        centers = {k: mean(u[k] for u in units) for k in included}
        for unit, window in zip(units, windows, strict=True):
            start, stop = clock(window["start"]), clock(window["stop"])
            require(start < stop, "invalid collection window")
            residual = {k: w * (unit[k] - centers[k]) / len(units) for k in included}
            calendar[plan["machine"]["device"]].append((start, stop, residual, len(units)))
    n = RUN["resamples"]
    draws = {k: [total(averages[k])] * n for k in included}
    counts = {}
    for device, events in sorted(calendar.items()):
        groups, last = [], None
        for start, stop, residual, size in sorted(events, key=lambda x: x[0]):
            require(last is None or last <= start, "overlapping measurement on one device")
            if last is None or last.date() < start.date():
                groups.append(dict.fromkeys(included, 0.0))
                independent.append(dict.fromkeys(included, 0.0))
            for key in included:
                groups[-1][key] += residual[key]
                # A single cell must reduce to the ordinary sample SD / sqrt(n).
                # Sum on the shared day before squaring to retain covariance.
                independent[-1][key] += residual[key] * math.sqrt(size / (size - 1))
            last = stop
        count = len(groups)
        require(count >= RUN["minimum_sessions"], "insufficient independent machine days")
        counts[device] = count
        for j, indices in enumerate(resamples(count, seed_for(queue_pin, device, "days"), n)):
            for k in included:
                draws[k][j] += math.fsum(groups[i][k] for i in indices)
    return draws, counts, independent, min(sizes)


def combine(queue, returns, track, workload=None):
    return _combine(queue, returns, track, workload, check_returns(queue, returns))


def all_views(queue, returns, track, workload):
    """Produce every registered view with a single pass over the returned studies."""
    pin = check_returns(queue, returns)
    planned = {(j["config"]["track"], j["config"]["workload"]) for j in queue["jobs"].values()}
    views = [_combine(queue, returns, track, workload, pin)]
    for t in SPEC["tracks"]:
        for w in (None, *WORKLOADS):
            if (t, w) != (track, workload) and (
                (t, w) in planned or (not w and any(pair[0] == t for pair in planned))
            ):
                views.append(_combine(queue, returns, t, w, pin))
    return views


def _combine(queue, returns, track, workload, pin):
    jobs = {
        name: job
        for name, job in queue["jobs"].items()
        if job["config"]["track"] == track and (not workload or job["config"]["workload"] == workload)
    }
    require(jobs and set(returns) <= set(queue["jobs"]), "invalid campaign selection")
    policy = shares(jobs)
    required = {workload} if workload else set(WORKLOADS)
    missing_tasks = sorted(required - {job["config"]["workload"] for job in jobs.values()})
    included = [k for k in queue["ids"] if all(k in job["ids"] for job in jobs.values())]
    out = dict(
        track=track,
        workload=workload or "overall",
        weights=policy,
        entries={},
        pairs=[],
        queue=pin,
        evidence={
            key: dict(plan=returns[key][1]["plan"], receipts=returns[key][1]["receipts"])
            for key in jobs
            if key in returns
        },
        status="experimental",
        required_cells=len(jobs),
        valid_cells=len(jobs.keys() & returns.keys()),
        coverage_pct=100 * sum(w for k, w in policy.items() if k in returns),
        missing=sorted(set(jobs) - returns.keys()),
        missing_tasks=missing_tasks,
        excluded={
            k: [cell for cell, j in jobs.items() if k not in j["ids"]]
            for k in queue["ids"]
            if k not in included
        },
    )
    if missing_tasks or out["missing"] or len(included) < 2:
        return out
    averages = {k: dict.fromkeys(WEIGHTS, 0.0) for k in included}
    for key, w in policy.items():
        _, report = returns[key]
        for k in included:
            for axis, x in report["analysis"]["entries"][k]["axes"].items():
                averages[k][axis] += w * x
    draws, counts, units, size = clustered_draws(returns, policy, included, averages, out["queue"])
    out.update(resampling="paired machine days", clusters=counts, minimum_sessions=size)
    pairs, ranks = contrasts(draws, averages, WEIGHTS, units, cluster_size=size)
    for p in pairs:
        p.pop("paired_sd")
        p.pop("standard_effect")
    out.update(
        entries={
            k: dict(
                index=total(a),
                axes=a,
                rank=ranks[k],
                interval=guarded_interval(
                    draws[k], total(a), math.sqrt(math.fsum(u[k] ** 2 for u in units)), size
                ),
            )
            for k, a in averages.items()
        },
        pairs=pairs,
        sensitivity=sensitivity(averages, WEIGHTS),
        components=components(jobs, returns, policy, included),
    )
    return out


def series_key(plan, tool):
    # A release can change its versions and locks. Any change in method, cohort,
    # measuring adapter or deployment settings starts a new series.
    return digest(
        [
            plan["version"],
            plan["method"],
            plan["config"],
            plan["machine"],
            plan["limits"],
            plan["tuning"],
            plan.get("instrument", "local"),
            plan["ids"],
            plan["schedule"]["size"]["blocks_per_session"],
            tool,
        ]
    )


def history_draws(studies):
    """Apply each machine-day draw to every release and its controls on that day."""
    calendar = defaultdict(list)
    samples = {}
    influences = {}
    for plan, report in studies:
        pin = report["plan"]
        require(eligibility(plan, report) and pin not in samples, "duplicate or unqualified series input")
        ids, sessions = paired_rows(report["rows"])
        units = cluster_means(sessions, ids, WEIGHTS)
        centers = {k: mean(row[k] for row in units) for k in ids}
        samples[pin] = {k: [] for k in ids}
        hardware = digest(
            [plan["machine"][k] for k in ("device", "cpu", "cores", "ram_mib", "os", "architecture")]
        )
        for row, window in zip(units, report["windows"], strict=True):
            residual = {k: (row[k] - centers[k]) / len(units) for k in ids}
            calendar[hardware].append((clock(window["start"]), clock(window["stop"]), pin, residual))

    for host, events in sorted(calendar.items()):
        days = defaultdict(list)
        last = None
        count = 0
        for start, stop, pin, residual in sorted(events, key=lambda e: e[0]):
            require(
                start < stop and (last is None or start >= last),
                "overlapping history measurements on one device",
            )
            if last is None or last.date() < start.date():
                count += 1
            days[pin].append((count - 1, residual))
            last = stop
        require(count >= RUN["minimum_sessions"], "missing history sessions")
        seed = seed_for(host, sorted(days), "matched history")
        for pin, observations in days.items():
            size = len(observations)
            require(
                size == len({i for i, _ in observations}) >= RUN["minimum_sessions"],
                "missing independent history days",
            )
            influences[pin] = {
                (host, i): {k: x * math.sqrt(size / (size - 1)) for k, x in row.items()}
                for i, row in observations
            }
        for indices in resamples(count, seed, RUN["resamples"]):
            repeats = Counter(indices)
            for pin, observations in days.items():
                for tool, values in samples[pin].items():
                    values.append(math.fsum(repeats[i] * row[tool] for i, row in observations))
    return samples, influences


def change_error(before, after, tool, controls=()):
    """SE of a release contrast, preserving both paired controls and overlapping days."""

    def effect(row):
        if row is None:
            return 0.0
        return row[tool] - (mean(row[i] for i in controls) if controls else 0.0)

    return math.sqrt(
        math.fsum(
            (effect(after.get(day)) - effect(before.get(day))) ** 2 for day in before.keys() | after.keys()
        )
    )


def history(studies):
    """Compare adjacent studies under matched conditions, exposing unchanged controls."""
    require(studies, "no studies to compare")
    residuals, influences = history_draws(studies)
    groups = defaultdict(list)
    by_study = {}
    contexts = {}
    for plan, report in studies:
        pin = report["plan"]
        by_study[pin] = {}
        contexts[pin] = {
            **plan["config"],
            **{k: plan["machine"][k] for k in ("device", "engine", "browser", "cpu", "os")},
        }
        for tool, e in report["analysis"]["entries"].items():
            build = plan["builds"][tool]
            row = dict(
                tool=tool,
                date=report["finished"],
                plan=pin,
                version=build["version"],
                lock=build["lock"],
                source=build["source"],
                index=e["index"],
                axes=e["axes"],
                interval=e["interval"],
                metrics={k: r["median"] for k, r in e["metrics"].items()},
            )
            groups[series_key(plan, tool)].append(row)
            by_study[pin][tool] = row

    output = []
    # One family for all absolute and control-adjusted contrasts in this report.
    max_errors = [0.0] * RUN["resamples"]
    deltas = []

    def revision(a, b):
        if a["version"] != b["version"]:
            return "release"
        if a["lock"] != b["lock"] or a["source"] != b["source"]:
            return "dependency or source"
        return "repeat"

    for key, items in sorted(groups.items()):
        items.sort(key=lambda x: clock(x["date"]))
        for a, b in itertools.pairwise(items):
            tool = a["tool"]
            before, after = a["plan"], b["plan"]
            first, second = by_study[before], by_study[after]
            left, right = influences[before], influences[after]
            size = min(len(left), len(right))
            change = b["change"] = dict(
                kind=revision(a, b),
                minimum_sessions=size,
                standard_error=change_error(left, right, tool),
                points=b["index"] - a["index"],
                baseline=a["version"],
                baseline_plan=before,
                raw={k: b["metrics"][k] - a["metrics"][k] for k in a["metrics"]},
                categories={k: b["axes"][k] - a["axes"][k] for k in a["axes"]},
            )
            deltas.append(change)
            controls = sorted(i for i in first if i != tool and revision(first[i], second[i]) == "repeat")
            if controls:
                shift = mean(second[i]["index"] - first[i]["index"] for i in controls)
                change["adjusted"] = dict(
                    kind=change["kind"],
                    controls=controls,
                    shift=shift,
                    points=change["points"] - shift,
                    minimum_sessions=size,
                    standard_error=change_error(left, right, tool, controls),
                )
                deltas.append(change["adjusted"])
            for j in range(RUN["resamples"]):
                error = residuals[after][tool][j] - residuals[before][tool][j]
                max_errors[j] = max(max_errors[j], abs(error))
                if controls:
                    shared = math.fsum(
                        residuals[after][i][j] - residuals[before][i][j] for i in controls
                    ) / len(controls)
                    max_errors[j] = max(max_errors[j], abs(error - shared))
        output.append(
            dict(series=key, tool=items[0]["tool"], context=contexts[items[0]["plan"]], releases=items)
        )
    bootstrap_radius = nearest(max_errors, 95)
    for delta in deltas:
        delta["critical_t"] = critical_t(delta["minimum_sessions"], len(deltas))
        delta["bootstrap_radius"] = bootstrap_radius
        radius = max(bootstrap_radius, delta["critical_t"] * delta["standard_error"])
        lo, hi = delta["points"] - radius, delta["points"] + radius
        direction = verdict(lo, hi)
        if direction in {"ahead", "behind"}:
            direction = (
                "repeat drift"
                if delta["kind"] == "repeat"
                else "improvement"
                if direction == "ahead"
                else "regression"
            )
        delta.update(lower=lo, upper=hi, alert=direction == "regression", interpretation=direction)
    return output
