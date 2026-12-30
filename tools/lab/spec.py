"""The versioned web contract. No profile can be changed by an entrant."""

import itertools
import math
import random
from collections import Counter
from pathlib import Path

from tools.protocol import REG, ROOT, digest, number, points, read, require

SUITE = ROOT / "suites/web"
LAB = Path(__file__).resolve().parent
SPEC = read(SUITE / "protocol.json")
WORKLOADS = SPEC["workloads"]
WEIGHTS = SPEC["weights"]
RUN = SPEC["runs"]
PINS = SUITE / "pins"
PACKAGES = {
    "astro": "astro",
    "krate": "@krate/core",
    "next-js": "next",
    "nuxt": "nuxt",
    "react-router": "react-router",
    "sveltekit": "@sveltejs/kit",
    "vite-react": "vite",
}
# Only production server adapters belong here. Never serve a static export as SSR.
SSR = frozenset(PACKAGES)
METRICS = {
    key: dict(reference=ref, offset=offset, stat="cost")
    for group in SPEC["metrics"].values()
    for key, (ref, offset) in group.items()
}


def validate_spec():
    require(SPEC["curve"] == REG["scoring"], "scoring curve drift")
    require(sum(w["weight"] for w in WORKLOADS.values()) == 100, "invalid workload weights")
    require(sum(WEIGHTS.values()) == 100 and WEIGHTS.keys() == SPEC["metrics"].keys(), "invalid axes")
    require(len(METRICS) == sum(map(len, SPEC["metrics"].values())), "duplicate metric")
    for row in WORKLOADS.values():
        require(len(row["sizes"]) == len(SPEC["scales"]) and len(row["actions"]) == 6, "invalid task")
    for row in SPEC["presets"].values():
        require(len(row) == len(WEIGHTS) and sum(row) == 100 and all(map(number, row)), "invalid preset")
    require(dict(zip(WEIGHTS, SPEC["presets"]["balanced"], strict=True)) == WEIGHTS, "balanced preset drift")


def configuration(workload, scale="small", track="standard", network="local"):
    require(workload in WORKLOADS and scale in SPEC["scales"], "unknown workload or scale")
    require(network in SPEC["network"] and track in SPEC["tracks"], "unknown network or track")
    return dict(
        workload=workload,
        scale=scale,
        track=track,
        network=network,
        size=WORKLOADS[workload]["sizes"][SPEC["scales"].index(scale)],
    )


def entrants(ids, config, *, minimum=2):
    require(
        minimum <= len(ids) == len(set(ids)) and set(ids) <= set(PACKAGES), "select distinct pinned entrants"
    )
    if config["workload"] == "dynamic":
        require(set(ids) <= SSR, "unsupported SSR adapter, declare the exclusion before planning")
    return list(ids)


def cycle_length(n):
    require(type(n) is int and n >= 2, "need at least two entrants")
    return n * (2 if n % 2 else 1)


def rotations(ids, blocks, seed):
    """Randomized Williams design. Balance all ordered neighbours within each block."""
    n = len(ids)
    length = cycle_length(n)
    require(type(blocks) is int and blocks >= length and blocks % length == 0, "incomplete Williams cycle")
    require(len(set(ids)) == n and type(seed) is int, "invalid roster or seed")
    rng = random.Random(seed)
    order = []
    offsets = [0] + [(i + 1) // 2 if i % 2 else -(i // 2) for i in range(1, n)]
    for _ in range(blocks // length):
        names = rng.sample(list(ids), n)
        rows = [[names[(i + delta) % n] for delta in offsets] for i in range(n)]
        if n % 2:
            rows += [row[::-1] for row in rows]
        rng.shuffle(rows)
        order.extend(rows)
    check_order(ids, order)
    return order


def check_order(ids, order):
    n = len(ids)
    require(len(order) > 0 and len(order) % cycle_length(n) == 0, "incomplete schedule")
    require(all(sorted(row) == sorted(ids) for row in order), "appointment mismatch")
    expected = len(order) // n
    require(
        all(set(Counter(col).values()) == {expected} for col in zip(*order, strict=True)),
        "position imbalance",
    )
    pairs = Counter(pair for row in order for pair in itertools.pairwise(row))
    require(all(pairs[a, b] == expected for a, b in itertools.permutations(ids, 2)), "carryover imbalance")


def validate_weights(weights, axes):
    require(
        isinstance(weights, dict)
        and weights.keys() == axes.keys()
        and all(map(number, weights.values()))
        and math.isclose(math.fsum(weights.values()), 100, abs_tol=1e-9, rel_tol=0),
        "weights must total 100",
    )
    return {k: weights[k] for k in axes}


def weights_for(name="balanced"):
    if isinstance(name, str):
        require(name in SPEC["presets"], "unknown weighting preset")
        name = dict(zip(WEIGHTS, SPEC["presets"][name], strict=True))
    return validate_weights(name, WEIGHTS)


def definitions(workload):
    require(workload in WORKLOADS, "unknown task")
    extra = SPEC["ssr_metrics"] if workload == "dynamic" else {}
    return {axis: {**group, **extra.get(axis, {})} for axis, group in SPEC["metrics"].items()}


def score(metrics, workload):
    groups = definitions(workload)
    require(metrics.keys() == {k for g in groups.values() for k in g}, "incomplete metric set")
    return {
        axis: math.fsum(
            points(dict(reference=ref, offset=s, stat="cost"), metrics[k]) for k, (ref, s) in group.items()
        )
        / len(group)
        for axis, group in groups.items()
    }


def total(axes, weights=WEIGHTS):
    require(axes.keys() == weights.keys(), "invalid category coverage")
    return math.fsum(axes[k] * w / 100 for k, w in weights.items())


def seed_for(*values):
    return int(digest(values)[:13], 16)


validate_spec()
