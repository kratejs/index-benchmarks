"""Recreate the unreviewed, single-Mac dashboard data from measured block inputs."""

import csv
import json
from collections import Counter

from tools.assets import write_assets
from tools.build import organize_studies, snapshot, summarize_study
from tools.protocol import (
    PROFILES, REG, ROOT, axes, digest, interval, measures, read, require, sha, weighted,
)

SOURCE = ROOT / "data/observations/web/2026-12-29-seven.json"
DEST = ROOT / "private-runs/mac-study"


def calculate(source):
    """Keep the exploratory study separate from reviewed imports and multi-device campaigns."""
    profile = PROFILES["web"]
    # Explicit migration for the saved observations. Measurements and weights did not change.
    origin = source["scoring_version"]
    require(origin == REG["version"] or (origin, REG["version"]) == ("0.7.0", "0.9.0"),
            "unexpected scoring version")
    require(source["checks"] == profile["required"], "missing correctness checks")
    require(sha(source["plan_digest"]), "invalid collection plan")
    ids = list(source["artifacts"])
    count = source["blocks"]
    require(len(ids) >= 2 and all(sha(v) for v in source["artifacts"].values()), "invalid releases")
    require(set(ids) == set(source["configurations"]) <= set(source["versions"]), "incomplete roster")
    require(type(count) is int and count >= 6 and count % len(ids) == 0, "incomplete rotation")
    # The historical two-build export predates the stored rotation schedule.
    if source.get("collection_version") != "0.6.0 category-only":
        require(source.get("collection_version") == origin, "unexpected collection version")
        require("order" in source, "missing rotation schedule")
    if "order" in source:
        order = source["order"]
        require(len(order) == count and all(sorted(row) == sorted(ids) for row in order), "invalid order")
        balance = {key: count // len(ids) for key in ids}
        require(all(Counter(col) == balance for col in zip(*order)), "unbalanced rotation")
    rows = source["measurements"]
    require(all(set(r) == {"block", "tool", "metrics", "failed"} for r in rows), "unexpected score input")
    expected = [(i, key) for i in range(1, count + 1) for key in ids]
    require(all(type(r["block"]) is int for r in rows), "invalid block number")
    require(sorted((r["block"], r["tool"]) for r in rows) == sorted(expected), "missing or repeated slot")
    entries = {}
    detail = []
    for key in ids:
        blocks = []
        for r in sorted((r for r in rows if r["tool"] == key), key=lambda r: r["block"]):
            blocks.append(dict(metrics=r["metrics"], failed=r["failed"]))
            scores = axes(profile, r["metrics"])
            detail.append(dict(r, axes=scores, index=weighted(profile, scores)))
        entries[key] = dict(blocks=blocks, version=source["versions"][key],
                            configuration=source["configurations"][key], diagnostics={})
    cell = dict(platform="macOS", device="mac-arm64", hardware=source["hardware"], architecture="arm64",
                browser="Chromium", blocks=count, weight=1)
    plan = source["plan_digest"]
    view = summarize_study(dict(
        track="web", version=REG["version"], date=source["date"], plan=plan, batch=plan,
        scope=dict(platform="", device="", browser=""), policy="single-configuration",
        environment=f"{source['hardware']} · macOS · Chromium", hardware=source["hardware"],
        os_arch=source["os"], mode="Static export", scale="medium", study_size=count,
        cells={"mac-arm64-chromium": cell}, browsers={"Chromium": source["browser"].split()[1]},
        seed=source["seed"], entries=entries, conditions=digest([cell, source["browser"], source["os"]]),
    ))
    for entry in view["entries"].values():
        require(entry["index"] is not None, "failed checks prevent publishing this comparison")
        entry.update(measured=1, status="measured")
    detail.sort(key=lambda r: (r["block"], r["tool"]))
    summary = {"index": {key: entry["index"] for key, entry in view["entries"].items()}}
    for axis in profile["weights"]:
        summary[axis] = {key: entry["axes"][axis] for key, entry in view["entries"].items()}
    study = dict(source, version=REG["version"], scoring_version=REG["version"],
                 original_scoring_version=origin, scoring=REG["scoring"],
                 weights=profile["weights"], summary=summary,
                 definitions={m["name"]: m for m in measures(profile)}, measurements=detail,
                 pairs=view["pairs"])
    return view, study


def build(dest=DEST, source_path=SOURCE):
    source = read(source_path)
    view, study = calculate(source)
    # Keep the Index intervals from the standard scorer and add descriptive intervals by axis.
    series = {key: [r["axes"] for r in study["measurements"] if r["tool"] == key]
              for key in view["entries"]}
    for pair in view["pairs"]:
        pair["categories"] = {}
        a, b = pair["a"], pair["b"]
        for axis in study["weights"]:
            diff = [x[axis] - y[axis] for x, y in zip(series[a], series[b], strict=True)]
            low, high = interval(diff, source["seed"])
            pair["categories"][axis] = dict(delta=study["summary"][axis][a] - study["summary"][axis][b],
                                             low=low, high=high)
    data = snapshot(include_results=False)
    data["tools"] = [dict(t, tabs=["web"]) for t in data["tools"] if t["id"] in view["entries"]]
    data["icons"] = [t["icon"] for t in data["tools"]]
    data["colors"] = {key: data["colors"][key] for key in data["icons"]}
    data["profiles"] = {"web": PROFILES["web"]}
    data["context"] = {k: v for k, v in data["context"].items() if k in view["entries"]}
    data["hardware"] = {k: dict(v, tracks=["web"]) for k, v in data["hardware"].items()
                        if "web" in v["tracks"] or "*" in v["tracks"]}
    data["recipes"] = {k: v for k, v in data["recipes"].items() if k in data["hardware"]}
    require({t["id"] for t in data["tools"]} == set(view["entries"]), "unknown framework")
    data["study"] = {k: source[k] for k in ("date", "blocks", "seed", "browser", "os", "hardware",
                                             "viewport", "versions", "configurations")}
    data["study"]["collection_version"] = source["collection_version"]
    data["study"]["review"] = source["review"]
    data["study"]["sponsor"] = source.get("sponsor", "")
    data["results"] = organize_studies([view])
    write_assets(dest, data)
    (dest / "study.json").write_text(json.dumps(study, ensure_ascii=False, allow_nan=False, indent=2)+"\n",
                                     encoding="utf-8")
    with (dest / "measurements.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["block", "tool", *study["definitions"], *study["weights"], "index"])
        for row in study["measurements"]:
            writer.writerow([row["block"], row["tool"], *(row["metrics"][k] for k in study["definitions"]),
                             *(row["axes"][k] for k in study["weights"]), row["index"]])
    return study


if __name__ == "__main__":
    print(build()["summary"]["index"])
