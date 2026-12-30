"""Fixed cross-platform policy. Reduce complete matched cells before combining scores."""

from collections import Counter
from itertools import combinations, repeat
from operator import add, itemgetter, mul, sub
from random import Random

from tools.protocol import PROFILES, REG, digest, measures, require, summarize

POLICY = "equal-platforms-v1"
# A hardware slot is one pinned machine in a campaign. Labels are independent of its local path.
HOSTS = {
    "mac-arm64": ("macOS", "arm64"),
    "win-x64": ("Windows", "x86-64"),
    "linux-x64": ("Linux", "x86-64"),
    "linux-arm64": ("Linux", "arm64"),
}
ENGINES = ("Chromium", "WebKit", "Gecko")
MISSING = {"untested", "unsupported", "incomplete"}
DRAWS = 2000


def grid(track):
    require(track in PROFILES, "unknown workload")
    return {
        device + ("-" + engine.lower() if engine else ""): dict(
            platform=os, device=device, architecture=arch, browser=engine
        )
        for device, (os, arch) in HOSTS.items()
        for engine in (ENGINES if track == "web" else ("",))
    }


def scopes(cells):
    """Enumerate choices from the registered schedule, including jobs with no observations."""
    for browser in dict.fromkeys([""] + [c["browser"] for c in cells.values()]):
        choices = [("", "")]
        for platform in dict.fromkeys(c["platform"] for c in cells.values()):
            choices.append((platform, ""))
            devices = {c["device"] for c in cells.values() if c["platform"] == platform}
            if len(devices) > 1:
                choices.extend((platform, d) for d in sorted(devices))
        for platform, device in choices:
            selected = {
                key: c for key, c in cells.items()
                if (not platform or c["platform"] == platform)
                and (not device or c["device"] == device)
                and (not browser or c["browser"] == browser)
            }
            devices = Counter(c["device"] for c in selected.values())
            platforms = Counter(HOSTS[d][0] for d in devices)
            weights = {
                key: 1 / (len(platforms) * platforms[c["platform"]] * devices[c["device"]])
                for key, c in selected.items()
            }
            yield dict(platform=platform, device=device, browser=browser), weights


def reduce_cell(profile, entries, count, seed):
    # One schedule per cell shared by all entrants preserves within-block pairing.
    rng = Random(seed)
    draws = [itemgetter(*rng.choices(range(count), k=count)) for _ in range(DRAWS)]
    reduced, distribution = {}, {}
    for key, record in entries.items():
        if isinstance(record, str):
            require(record in MISSING, "unknown coverage status")
            reduced[key] = dict(status=record)
            continue
        require(len(record) == count, "unmatched block count")
        summary, totals = summarize(profile, record)
        reduced[key] = dict(summary, status="failed" if summary["failed"] else "measured")
        if not summary["failed"]:
            distribution[key] = [sum(draw(totals)) / count for draw in draws]
    return reduced, distribution


def combine(profile, identity, cells, weights):
    statuses = Counter(r["status"] for r in cells.values())
    missing = [s for s in statuses if s != "measured"]
    status = "measured" if not missing else missing[0] if len(missing) == 1 else "incomplete"
    failed = sorted({f for row in cells.values() for f in row.get("failed", [])})
    result = dict(**identity, index=None, axes={}, metrics={}, diagnostics={}, status=status,
                  measured=statuses["measured"], failed=failed)
    if missing:
        return result
    result["index"] = sum(w * cells[k]["index"] for k, w in weights.items())
    result["axes"] = {
        axis: sum(w * cells[k]["axes"][axis] for k, w in weights.items())
        for axis in profile["weights"]
    }
    # A limit must hold on every selected host and engine. Keep the original units.
    for metric in measures(profile):
        worst = min if metric["stat"] == "rate" else max
        name = metric["name"]
        result["metrics"][name] = worst(row["metrics"][name] for row in cells.values())
    return result


def intervals(entries, distributions, weights):
    values = {}
    for key, row in entries.items():
        if row["index"] is None:
            continue
        if len(weights) == 1:
            values[key] = distributions[next(iter(weights))][key]
            continue
        scores = [0.] * DRAWS
        for cell, w in weights.items():
            scores = list(map(add, scores, map(mul, repeat(w), distributions[cell][key])))
        values[key] = scores
    pairs = []
    for a, b in combinations(values, 2):
        ordered = sorted(map(sub, values[a], values[b]))
        low, high = ordered[49], ordered[1949]
        verdict = ("above +2" if low > 2 else "below -2" if high < -2 else
                   "within ±2" if low >= -2 and high <= 2 else "unresolved")
        pairs.append(dict(a=a, b=b, delta=entries[a]["index"] - entries[b]["index"],
                          low=low, high=high, verdict=verdict))
    return pairs


def aggregate(meta, identities, records, hardware, counts, seed):
    """One frozen campaign, one cohort per selectable scope. Inputs are block lists or gap codes."""
    track = meta["track"]
    profile, cells = PROFILES[track], grid(track)
    require(meta["version"] == REG["version"], "incompatible protocol")
    require(set(hardware) == set(HOSTS), "missing machine")
    require(set(cells) == set(counts) == set(records), "matrix does not match schedule")
    summaries, distributions = {}, {}
    for key, cell in cells.items():
        require(set(records[key]) == set(identities) and counts[key] >= 6, "incomplete job roster or design")
        cell["hardware"] = hardware[cell["device"]]
        cell["blocks"] = counts[key]
        summaries[key], distributions[key] = reduce_cell(
            profile, records[key], counts[key], digest([POLICY, seed, key])
        )
    batch = digest([POLICY, meta, identities, cells, seed, records])
    for scope, weights in scopes(cells):
        entries = {
            name: combine(profile, dict(identity, date=meta["date"]),
                          {key: summaries[key][name] for key in weights}, weights)
            for name, identity in identities.items()
        }
        device, platform = scope["device"], scope["platform"]
        if platform and not device:
            devices = {cells[k]["device"] for k in weights}
            if len(devices) == 1:
                device = next(iter(devices))
        label = " · ".join(filter(None, [platform or "Overall", hardware.get(device), scope["browser"]]))
        yield dict(
            **{k: meta[k] for k in ("track", "version", "mode", "scale", "date")},
            environment=label, hardware=hardware.get(device, ""), os_arch=platform,
            conditions=digest([meta["conditions"], POLICY, scope, cells, weights]),
            plan=digest([batch, scope]), batch=batch, policy=POLICY, scope=scope,
            cells={k: dict(cells[k], weight=w) for k, w in weights.items()},
            study_size=sum(counts[k] for k in weights), entries=entries,
            pairs=intervals(entries, distributions, weights)
        )
