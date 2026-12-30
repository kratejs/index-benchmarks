"""Check weight assumptions across independently registered pilot sessions."""

from collections import defaultdict
from itertools import combinations
from statistics import mean, median

from tools.protocol import digest, require

from .analysis import correlation, describe, paired_rows, sensitivity
from .spec import WEIGHTS, WORKLOADS, total
from .study import clock


def pilot_matrix(studies):
    """Stratify before estimating correlation so workload size does not dominate."""
    require(len(studies) >= 2, "need two or more separate pilots")
    method = studies[0][0]["method"]
    results = []
    positions = defaultdict(list)
    seen = set()
    receipts = set()
    by_host = defaultdict(list)
    for plan, report in studies:
        pin = report["plan"]
        require(
            plan["mode"] == report["mode"] == "pilot"
            and plan["method"] == method
            and not report["issues"]
            and report["rows"]
            and pin == digest(plan)
            and pin not in seen
            and len(report["receipts"]) == len(report["windows"]) == 1
            and report["receipts"][0] not in receipts,
            "duplicate, different or unqualified pilot",
        )
        seen.add(pin)
        receipts.add(report["receipts"][0])
        window = report["windows"][0]
        start, stop = clock(window["start"]), clock(window["stop"])
        device = plan["machine"]["device"]
        require(
            start < stop and all(stop <= a or start >= b for a, b in by_host[device]),
            "overlapping pilot sessions on one device",
        )
        by_host[device].append((start, stop))
        rows = report["rows"]
        ids, sessions = paired_rows(rows)
        require(
            len(ids) >= 3 and set(ids) == set(plan["ids"]) and not any(r["failed"] for r in rows),
            "three or more conforming frameworks needed per pilot",
        )
        require(len(sessions) == 1, "unexpected pilot design")
        pairs = correlation(rows, ids)
        categories = correlation([dict(row, metrics=row["axes"]) for row in rows], ids)
        # Equal contribution per pilot. No mixing milliseconds from different
        # hardware or treating clicks as independent observations.
        averages = {
            i: {axis: mean(r["axes"][axis] for r in rows if r["tool"] == i) for axis in WEIGHTS} for i in ids
        }
        baseline = {i: total(averages[i]) for i in ids}
        for name, scores in sensitivity(averages, WEIGHTS).items():
            comparisons = [
                (baseline[a] - baseline[b], scores[a] - scores[b]) for a, b in combinations(ids, 2)
            ]
            positions[name].append(sum(x * y < 0 for x, y in comparisons) / len(comparisons))
        results.append(
            dict(
                pin=pin,
                config=plan["config"],
                device=device,
                engine=plan["engine"],
                entrants=len(ids),
                blocks=len(sessions[0]),
                correlations=pairs,
                categories=categories,
                receipt=report["receipts"][0],
                window=window,
            )
        )
    covered = {r["config"]["workload"] for r in results}
    return dict(
        method=method,
        ranked=False,
        studies=results,
        missing_workloads=sorted(WORKLOADS.keys() - covered),
        pairs=summarize(results, "correlations"),
        category_pairs=summarize(results, "categories"),
        reversed_pair_pct={k: 100 * mean(items) for k, items in positions.items()},
        interpretation="Exploratory within-pilot Spearman correlations. Inspect repeated absolute median correlation of 0.8 or more with direction agreement of at least 80%. Reversals compare point estimates. These diagnostics cannot change the registered weights.",
    )


def summarize(results, field):
    pools = defaultdict(list)
    for result in results:
        for row in result[field]:
            pools[row["a"], row["b"]].append(row["rho"])
    metrics = []
    for (a, b), values in pools.items():
        rho = median(values)
        consistent = sum(v * rho > 0 for v in values) / len(values)
        metrics.append(
            dict(
                a=a,
                b=b,
                pilots=len(values),
                rho=describe(values),
                direction_agreement=consistent,
                inspect=len(values) >= 2 and abs(rho) >= 0.8 and consistent >= 0.8,
            )
        )
    return sorted(metrics, key=lambda r: (-int(r["inspect"]), -abs(r["rho"]["median"]), r["a"], r["b"]))
