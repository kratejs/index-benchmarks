"""Offline audit of the original seven-build experiment. No retroactive certification."""

import math
from statistics import mean

from tools.mac_study import SOURCE, calculate
from tools.protocol import (
    PROFILES,
    axes,
    digest,
    interval,
    metric_values,
    read,
    require,
)
from tools.study import file_hash

from .analysis import analyze

HISTORIC = "web-2026-12-29"
INPUT_PIN = "89aaba72d1e67137edc1a726302f6cc9565d0bdf501ef4903694632b1387df6a"


def presets():
    # Seven historical categories were collected before the new eight-axis
    # definition. Never invent a loading or interaction split after collection.
    weights = PROFILES["web"]["weights"]
    return dict(
        study=weights,
        equal=dict.fromkeys(weights, 100 / len(weights)),
        responsive=dict(speed=55, memory=10, cpu=10, output=5, graphics=15, io=0, stability=5),
        memory=dict(speed=15, memory=50, cpu=10, output=10, graphics=5, io=5, stability=5),
        delivery=dict(speed=15, memory=10, cpu=10, output=30, graphics=5, io=25, stability=5),
        mobile=dict(speed=25, memory=20, cpu=10, output=5, graphics=10, io=25, stability=5),
        network=dict(speed=15, memory=10, cpu=10, output=10, graphics=5, io=45, stability=5),
    )


def original_axes(metrics, curve="0.7.0"):
    """Historical versions are available only for explicitly labeled reproduction."""
    if curve == "0.9.0":
        return axes(PROFILES["web"], metrics)

    def point(m):
        x = metrics[m["name"]] + m["offset"]
        r = m["reference"] + m["offset"]
        if curve == "0.8.0":
            return 100 * (r / (r + x))
        require(curve == "0.7.0", "unsupported historical curve")
        return max(0.0, 100 + 25 * (math.log2(r) - math.log2(x)))

    return {k: mean(point(m) for m in ms) for k, ms in PROFILES["web"]["metrics"].items()}


def original_rows(source, curve):
    weights = PROFILES["web"]["weights"]
    rows = []
    for row in source["measurements"]:
        axes = original_axes(row["metrics"], curve)
        value = math.fsum(axes[k] * w for k, w in weights.items()) / 100
        rows.append(dict(row, session=1, axes=axes, index=value))
    return sorted(rows, key=lambda r: (r["block"], r["tool"]))


def historical_report(curve="0.7.0"):
    source = read(SOURCE)
    require(digest(source) == INPUT_PIN, "historical input changed")
    _, updated = calculate(source)
    rows = original_rows(source, curve)
    weights = updated["weights"]
    by_slot = {(r["block"], r["tool"]): r for r in rows}
    for b, order in enumerate(source["order"], 1):
        for i, tool in enumerate(order, 1):
            by_slot[b, tool]["position"] = i
    summary = analyze(rows, source["seed"], weights)
    for name, model in presets().items():
        if name not in {"study", "equal"}:
            summary["sensitivity"][name] = {
                key: math.fsum(entry["axes"][axis] * w for axis, w in model.items()) / 100
                for key, entry in summary["entries"].items()
            }

    def values(tool, category):
        return [
            (r["index"] if category == "index" else r["axes"][category]) for r in rows if r["tool"] == tool
        ]

    for pair in summary["pairs"]:
        pair["original_intervals"] = {}
        for category in ["index", *weights]:
            diff = [
                a - b for a, b in zip(values(pair["a"], category), values(pair["b"], category), strict=True)
            ]
            # The historical nearest-rank percentiles are asymmetric on reversal.
            # Reproduce the original roster direction before orienting the display.
            original_order = list(source["artifacts"])
            if original_order.index(pair["a"]) > original_order.index(pair["b"]):
                lo, hi = interval([-x for x in diff], source["seed"])
                bounds = [-hi, -lo]
            else:
                bounds = interval(diff, source["seed"])
            pair["original_intervals"][category] = bounds
    original = {k: e["index"] for k, e in summary["entries"].items()}
    differences = {k: updated["summary"]["index"][k] - value for k, value in original.items()}
    return dict(
        id=HISTORIC,
        plan=source["plan_digest"],
        input_pin=INPUT_PIN,
        status="experimental",
        scope={
            k: source[k]
            for k in (
                "hardware",
                "browser",
                "os",
                "workload",
                "date",
                "review",
                "network",
                "sponsor",
                "configurations",
                "versions",
                "collection_version",
                "supporting_unverified",
                "checks",
                "artifacts",
                "seed",
            )
        },
        scoring_version=curve,
        analysis=summary,
        rows=rows,
        latest_score_change=differences,
    )


def compare_published(report, published):
    """Verify all scores and original bounds in a supplied study.json (including pair orientation)."""

    def equal(a, b):
        require(
            type(a) in (float, int)
            and type(b) in (float, int)
            and math.isclose(a, b, rel_tol=1e-12, abs_tol=1e-10),
            "published reading mismatch",
        )

    require(
        published["plan_digest"] == report["plan"]
        and published["scoring_version"] == report["scoring_version"],
        "wrong historical study",
    )
    for k in ("seed", "artifacts", "versions", "collection_version"):
        require(published[k] == report["scope"][k], "historical metadata mismatch")
    expected = {(row["block"], row["tool"]): row for row in report["rows"]}
    require(published["weights"] == report["analysis"]["weights"], "historical weight mismatch")
    for row in published["measurements"]:
        slot = row["block"], row["tool"]
        require(slot in expected, "unexpected historical slot")
        match = expected.pop(slot)
        require(
            row["metrics"] == match["metrics"] and row["failed"] == match["failed"],
            "historical input mismatch",
        )
        equal(row["index"], match["index"])
        for axis, v in match["axes"].items():
            equal(row["axes"][axis], v)
    require(not expected, "missing historical slot")
    for k, e in report["analysis"]["entries"].items():
        for category, v in dict(e["axes"], index=e["index"]).items():
            equal(published["summary"][category][k], v)
    pairs = {(p["a"], p["b"]): p for p in report["analysis"]["pairs"]}
    for pair in published["pairs"]:
        a, b = pair["a"], pair["b"]
        key = tuple(sorted((a, b)))
        require(key in pairs, "unknown or duplicate comparison")
        match = pairs.pop(key)
        for axis, (lo, hi) in match["original_intervals"].items():
            if key[0] != a:
                lo, hi = -hi, -lo
            result = pair if axis == "index" else pair["categories"][axis]
            equal(result["low"], lo)
            equal(result["high"], hi)
            equal(result["delta"], published["summary"][axis][a] - published["summary"][axis][b])
    require(not pairs, "missing comparisons")
    return dict(block_scores=49, intervals=168)


def numeric_traces(archive):
    """Allowlist numeric series and required booleans only. Do not export raw run folders."""
    source = read(SOURCE)
    require(digest(source) == INPUT_PIN, "wrong historical input")
    slots = {(r["block"], r["tool"]): r for r in source["measurements"]}
    folder = archive / "seven" / "run01"
    seen = read(folder / "observations.json")
    require(seen["plan_sha256"] == source["plan_digest"], "plan mismatch")
    traces = []
    for i, entry in enumerate(seen["rows"], 1):
        path = folder / f"slot-{i:05d}" / "record.json"
        require(file_hash(path) == entry["sha256"], "record mismatch")
        record = read(path)
        key = record["block"], record["id"]
        require(
            key in slots
            and record["plan_sha256"] == source["plan_digest"]
            and (record["block"] - 1) * 7 + record["position"] == i
            and source["order"][key[0] - 1][record["position"] - 1] == key[1],
            "schedule mismatch",
        )
        require(all(record["checks"][k] is True for k in source["checks"]), "required failure")
        samples = record["samples"]
        require(metric_values("web", samples) == slots.pop(key)["metrics"], "raw evidence mismatch")
        traces.append(dict(tool=key[1], block=key[0], samples=samples))
    require(not slots, "missing raw trace")
    return traces


def verify_traces(traces, report):
    expected = {(r["block"], r["tool"]): r["metrics"] for r in report["rows"]}
    for trace in traces:
        key = trace["block"], trace["tool"]
        require(
            key in expected and metric_values("web", trace["samples"]) == expected.pop(key), "trace mismatch"
        )
    require(not expected, "missing raw evidence")
