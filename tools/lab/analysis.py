"""Matched inference and transparent scoring. Never use a click as an independent trial."""

import math
import random
from collections import defaultdict
from fractions import Fraction
from functools import lru_cache
from itertools import combinations
from statistics import NormalDist, mean, median, variance

from tools.protocol import nearest, number, require

from .spec import RUN, SPEC, WEIGHTS, cycle_length, seed_for, total, weights_for


def sample_sd(values):
    """Compute exact sample variance, round once to binary64, then take the square root.

    Python versions differ in where statistics.stdev rounds. Even a one-bit
    difference changes a replay digest and can propagate into a confidence band.
    """
    return math.sqrt(variance(map(Fraction, values)))


@lru_cache(maxsize=256)
def critical_t(n, comparisons=1):
    """Two-sided Student critical value, Bonferroni over a declared family.

    With v=n-1 degrees of freedom, x=sqrt(v)*tan(theta) turns the density
    into a multiple of cos(theta)**(v-1). Integrate by parts from the v=1
    or v=2 CDF, then invert by bisection. No scientific runtime is required.
    """
    require(type(n) is int and n >= 2, "need independent observations")
    require(type(comparisons) is int and comparisons > 0, "empty comparison family")
    v = n - 1
    target = 1 - 0.05 / comparisons
    require(target < 1, "comparison family too large")

    def central(x):
        c2 = v / (v + x * x)
        s = x / math.sqrt(v + x * x)
        if v % 2:
            base = 2 * math.atan(x / math.sqrt(v)) / math.pi
            term = 2 * s * math.sqrt(c2) / math.pi
        else:
            base, term = 0.0, s
        parts = [base]
        for k in range(1 if v % 2 else 0, v - 1, 2):
            parts.append(term)
            term *= c2 * (k + 1) / (k + 2)
        return math.fsum(parts)

    low, high = 0.0, 1.0
    while central(high) < target:
        high *= 2
    for _ in range(60):
        mid = (low + high) / 2
        if central(mid) < target:
            low = mid
        else:
            high = mid
    # Round outwards at a fixed precision for portable reports.
    return math.ceil(high * 1e8) / 1e8


def describe(values):
    mu = mean(values)
    sd = sample_sd(values) if len(values) > 1 else None
    return dict(
        n=len(values),
        mean=mu,
        median=median(values),
        sd=sd,
        cv_pct=100 * sd / abs(mu) if sd is not None and mu else None,
        min=min(values),
        max=max(values),
    )


def verdict(lo, hi, margin=RUN["margin"]):
    if lo > margin:
        return "ahead"
    if hi < -margin:
        return "behind"
    if lo >= -margin and hi <= margin:
        return "practical tie"
    return "unresolved"


def paired_rows(rows):
    """A single missing observation invalidates the matched comparison."""
    roster = sorted({r["tool"] for r in rows})
    require(len(roster) >= 2, "need a comparison")
    blocks = defaultdict(dict)
    for r in rows:
        key = r["session"], r["block"]
        require(r["tool"] not in blocks[key], "duplicate entrant in block")
        blocks[key][r["tool"]] = r
    require(all(set(b) == set(roster) for b in blocks.values()), "unmatched observations")
    sessions = defaultdict(list)
    for (session, _), block in sorted(blocks.items()):
        sessions[session].append(block)
    require(len({len(s) for s in sessions.values()}) == 1, "unequal session sizes")
    require(len(blocks) >= 2, "at least two independent blocks required")
    return roster, list(sessions.values())


def plan_size(pilot, precision=2, minimum_sessions=3):
    """Approximate simultaneous precision plan from a separate, frozen pilot."""
    require(number(precision) and precision > 0, "positive target half-width required")
    ids, sessions = paired_rows(pilot)
    require(not any(r["failed"] for r in pilot), "failed pilot")
    units = cluster_means(sessions, ids, WEIGHTS)
    pairs = list(combinations(ids, 2))
    worst = max(sample_sd([u[a] - u[b] for u in units]) for a, b in pairs)
    z = NormalDist().inv_cdf(1 - 0.025 / len(pairs))
    needed = math.ceil((z * worst / precision) ** 2)
    length = cycle_length(len(ids))
    if len(sessions) == 1:
        count = max(RUN["minimum_blocks"], needed)
    else:
        count = max(RUN["minimum_blocks"], len(sessions[0]))
        minimum_sessions = max(minimum_sessions, needed)
    return dict(
        worst_paired_sd=worst,
        target_half_width=precision,
        pilot_unit="session" if len(sessions) > 1 else "block",
        blocks_per_session=length * math.ceil(count / length),
        sessions=max(RUN["minimum_sessions"], minimum_sessions),
    )


def cluster_means(sessions, ids, weights):
    # Whole independent sessions preserve within-session correlations. With one
    # session we can only describe variation between matched blocks on that host.
    units = sessions if len(sessions) > 1 else [[block] for block in sessions[0]]
    return [{k: mean(total(b[k]["axes"], weights) for b in unit) for k in ids} for unit in units]


def correlation(rows, ids):
    """Spearman on entrant averages. Equal values receive their average rank."""

    def ranks(v):
        order = sorted(v)
        result = [(order.index(x) + (order.count(x) - 1) / 2) - (len(v) - 1) / 2 for x in v]
        length = math.hypot(*result)
        return [r / length for r in result] if length else None

    if len(ids) < 3:
        return []
    vectors = {
        m: ranks([mean(r["metrics"][m] for r in rows if r["tool"] == i) for i in ids])
        for m in sorted(rows[0]["metrics"])
    }
    pairs = []
    for a, b in combinations(vectors, 2):
        if vectors[a] and vectors[b]:
            rho = math.fsum(x * y for x, y in zip(vectors[a], vectors[b], strict=True))
            pairs.append(dict(a=a, b=b, rho=round(rho, 10), n=len(ids)))
    return sorted(pairs, key=lambda p: -abs(p["rho"]))


def sensitivity(averages, weights):
    models = {"equal": dict.fromkeys(weights, 100 / len(weights))}
    if weights.keys() == WEIGHTS.keys():
        models.update({name: weights_for(name) for name in SPEC["presets"]})
    for axis, w in weights.items():
        if 0 < w < 100:
            models["without " + axis] = {
                k: (0 if k == axis else 100 * v / (100 - w)) for k, v in weights.items()
            }
    return {name: {i: total(a, model) for i, a in averages.items()} for name, model in models.items()}


def resamples(n, seed, draws):
    """Common draw indices for offline inference and the interactive preview."""
    rng = random.Random(seed)
    for _ in range(draws):
        yield rng.choices(range(n), k=n)


def bootstrap(units, ids, seed, draws):
    require(1000 <= draws <= 100000, "insufficient or excessive resamples")
    n = len(units)
    replicates = {k: [] for k in ids}
    for indices in resamples(n, seed, draws):
        sample = [units[i] for i in indices]
        for k in ids:
            replicates[k].append(math.fsum(b[k] for b in sample) / n)
    return replicates


def interval(samples):
    return [nearest(samples, 2.5), nearest(samples, 97.5)]


def guarded_interval(samples, center, se, n):
    """Retain the percentile endpoints and widen to cover the t interval."""
    lo, hi = interval(samples)
    width = critical_t(n) * se
    return [min(lo, center - width), max(hi, center + width)]


def contrasts(replicates, averages, weights, units, *, cluster_size=None):
    """Bootstrap maximum error plus a finite-sample guard on every contrast.

    Study units are paired observations. For a campaign, each unit is a
    pre-scaled machine-day contribution and cluster_size is the smallest
    number of independent sessions contributing to any one cell.
    """
    pairs = list(combinations(sorted(averages), 2))
    centers = {k: total(v, weights) for k, v in averages.items()}
    n = len(next(iter(replicates.values())))
    max_errors = []
    top = dict.fromkeys(centers, 0.0)
    simulated_ranks = defaultdict(list)
    for j in range(n):
        scores = {k: v[j] for k, v in replicates.items()}
        errors = [v - centers[k] for k, v in scores.items()]
        max_errors.append(max(errors) - min(errors))
        best = max(scores.values())
        ties = sum(math.isclose(v, best, rel_tol=0, abs_tol=1e-10) for v in scores.values())
        for k, v in scores.items():
            simulated_ranks[k].append(1 + sum(x > v + 1e-10 for x in scores.values()))
            if math.isclose(v, best, rel_tol=0, abs_tol=1e-10):
                top[k] += 1 / ties
    bootstrap_radius = nearest(max_errors, 95)
    count = cluster_size or len(units)
    critical = critical_t(count, len(pairs)) if pairs else None
    results = []
    defeated_by = defaultdict(set)
    defeats = defaultdict(set)
    for a, b in pairs:
        contributions = {k: (averages[a][k] - averages[b][k]) * weights[k] / 100 for k in weights}
        delta = centers[a] - centers[b]
        diff = [u[a] - u[b] for u in units]
        sd = sample_sd(diff) if cluster_size is None else None
        se = sd / math.sqrt(count) if sd is not None else math.sqrt(math.fsum(d * d for d in diff))
        radius = max(bootstrap_radius, critical * se)
        lo, hi = delta - radius, delta + radius
        comparison = verdict(lo, hi)
        if comparison in {"ahead", "behind"}:
            winner, other = (a, b) if comparison == "ahead" else (b, a)
            defeated_by[other].add(winner)
            defeats[winner].add(other)
        results.append(
            dict(
                a=a,
                b=b,
                delta=delta,
                low=lo,
                high=hi,
                verdict=comparison,
                paired_interval=interval([x - y for x, y in zip(replicates[a], replicates[b], strict=True)]),
                paired_sd=sd,
                standard_error=se,
                bootstrap_radius=bootstrap_radius,
                critical_t=critical,
                standard_effect=delta / sd if sd else None,
                contributions=contributions,
            )
        )
    # A partial order does not force an unresolved pair into an equivalence class.
    ranks = {
        k: dict(
            best=1 + len(defeated_by[k]),
            worst=len(centers) - len(defeats[k]),
            first_pct=100 * top[k] / n,
            rank_interval=interval(simulated_ranks[k]),
        )
        for k in centers
    }
    return results, ranks


def category_intervals(pairs, sessions, averages, weights, seed, draws):
    """Use the same draws for each category. Keep this family separate from the Index."""
    ids = list(averages)
    if len(ids) < 2:
        return
    clusters = sessions if len(sessions) > 1 else [[row] for row in sessions[0]]
    # Categories can have very different variation. Standardize each paired
    # deviation using its observed SE before taking the maximum over the family.
    errors = [0.0] * draws
    for pair in pairs:
        pair["categories"] = {}
    for axis, weight in weights.items():
        units = [{i: mean(row[i]["axes"][axis] for row in cluster) for i in ids} for cluster in clusters]
        dist = bootstrap(units, ids, seed, draws)
        for pair in pairs:
            a, b = pair["a"], pair["b"]
            delta = averages[a][axis] - averages[b][axis]
            values = [u[a] - u[b] for u in units]
            sd = sample_sd(values)
            samples = [x - y for x, y in zip(dist[a], dist[b], strict=True)]
            bounds = interval(samples)
            se = sd / math.sqrt(len(values))
            if se:
                for j, x in enumerate(samples):
                    errors[j] = max(errors[j], abs(x - delta) / se)
            pair["categories"][axis] = dict(
                delta=delta,
                paired_interval=bounds,
                weighted_interval=[x * weight / 100 for x in bounds],
                standard_error=se,
                paired_sd=sd,
                standard_effect=delta / sd if sd else None,
            )
    critical = critical_t(len(clusters), len(pairs) * len(weights))
    radius = max(nearest(errors, 95), critical)
    for pair in pairs:
        for category in pair["categories"].values():
            delta = category["delta"]
            width = radius * category["standard_error"]
            lo, hi = delta - width, delta + width
            category.update(low=lo, high=hi, critical_t=critical, verdict=verdict(lo, hi))


def analyze(rows, seed, weights=WEIGHTS, draws=RUN["resamples"]):
    roster, sessions = paired_rows(rows)
    failed = {i: sorted({f for r in rows if r["tool"] == i for f in r["failed"]}) for i in roster}
    ids = [i for i in roster if not failed[i]]
    result = dict(
        weights=weights,
        sessions=len(sessions),
        blocks=len(sessions[0]) * len(sessions),
        resampling="sessions" if len(sessions) > 1 else "blocks",
        draws=draws,
        failed={k: v for k, v in failed.items() if v},
        entries={},
        pairs=[],
        sensitivity={},
        correlations=[],
    )
    if not ids:
        return result
    units = cluster_means(sessions, ids, weights)
    replicates = bootstrap(units, ids, seed_for(seed, "paired"), draws)
    averages = {}
    for i in ids:
        subset = [r for r in rows if r["tool"] == i]
        averages[i] = {k: mean(r["axes"][k] for r in subset) for k in weights}
        distribution = describe([u[i] for u in units])
        center = total(averages[i], weights)
        se = distribution["sd"] / math.sqrt(len(units))
        result["entries"][i] = dict(
            index=center,
            axes=averages[i],
            interval=guarded_interval(replicates[i], center, se, len(units)),
            bootstrap_interval=interval(replicates[i]),
            distribution=distribution,
            metrics={k: describe([r["metrics"][k] for r in subset]) for k in subset[0]["metrics"]},
        )
    result["pairs"], ranks = contrasts(replicates, averages, weights, units)
    category_intervals(result["pairs"], sessions, averages, weights, seed_for(seed, "paired"), draws)
    for i in ids:
        result["entries"][i]["rank"] = ranks[i]
    result.update(sensitivity=sensitivity(averages, weights), correlations=correlation(rows, ids))
    return result
