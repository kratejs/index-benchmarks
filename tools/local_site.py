"""Generate an unlisted, local-only site for design work. Never writes to docs or data."""

import random
import shutil
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.assets import write_assets
from tools.build import organize_studies, snapshot, summarize_study
from tools.matrix import aggregate, grid
from tools.protocol import REG, ROOT, digest

DEST = ROOT / "private-runs" / "local-site"
# Illustrative application configurations, not statements about product support.
CONFIGS = {
    "astro": ("Islands", "Static", "CDN"),
    "gatsby": ("Components", "Static", "CDN"),
    "vite-react": ("Components", "Client", "CDN"),
    "angular": ("Components", "Client", "CDN"),
    "fresh": ("Islands", "Server", "Edge"),
    "qwik-city": ("Resumable", "Server", "Edge"),
    "sveltekit": ("Compiled", "Server", "Node.js"),
    "solidstart": ("Compiled", "Server", "Edge"),
    "krate": ("Full-stack", "Server", "Binary"),
}


def series(track, profile, key):
    rng = random.Random(f"layout-{track}-{key}")
    base = rng.uniform(-0.72, 0.88)
    metrics = {}
    for group in profile["metrics"].values():
        shift = 0.56 * base + rng.uniform(-0.86, 0.86)
        for m in group:
            power = shift + rng.uniform(-0.35, 0.35)
            metrics[m["name"]] = m["reference"] * 2 ** (-power if m["stat"] == "rate" else power)
    records = []
    for month in range(7, 13):
        for name in metrics:
            metrics[name] *= rng.uniform(0.84, 1.13)
        metrics["peak_rss_mib"] = max(metrics["median_rss_mib"] * 1.12, metrics["peak_rss_mib"])
        for idle in ("idle_tree_mib", "idle_rss_mib"):
            if idle in metrics:
                metrics[idle] = min(metrics[idle], metrics["median_rss_mib"] * 0.85)
        records.append(metrics.copy())
    return records


def layout_study(track, profile, readings, month, alternate=False):
    """Exercise the same reducers as reviewed data, without fabricating review or evidence URLs."""
    n = len(readings)
    count = ((6 + n - 1) // n) * n
    stamp = f"2026-{month:02d}-{27 if alternate else 28}"
    hardware, os_arch = ("Notebook", "Linux · x86-64") if alternate else ("Desktop", "macOS · arm64")
    entries = {}
    for key, records in readings.items():
        rng = random.Random(f"blocks-{key}-{stamp}")
        config = {"toolchain": "Production build"}
        if track == "web":
            values = CONFIGS.get(key, ("Full-stack", "Server", "Node.js"))
            config.update(zip(("architecture", "rendering", "deployment"), values))
        blocks = []
        for _ in range(count):
            shift = rng.uniform(-0.12, 0.12) + (0.1 if alternate else 0)
            metrics = {
                k: v * (1 - shift if k == "valid_rps" else 1 + shift) for k, v in records[month - 7].items()
            }
            failed = []
            if alternate and key == "astro":
                metrics["cold_lcp_ms"] = 1
                failed = [profile["required"][0]]
            blocks.append({"metrics": metrics, "failed": failed})
        entries[key] = {
            "version": f"r{month:02d}",
            "configuration": config,
            "diagnostics": {},
            "blocks": blocks,
        }
    result = {
        "track": track,
        "version": REG["version"],
        "date": stamp,
        "entries": entries,
        "hardware": hardware,
        "os_arch": os_arch,
        "mode": "Production",
        "scale": "medium",
        "environment": hardware + " · " + os_arch,
        "conditions": digest([track, hardware]),
        "plan": digest(["layout", track, stamp]),
        "seed": 421,
        "study_size": count,
    }
    return summarize_study(result) if alternate else result


DEVICES = {
    "mac-arm64": "Apple M5 Pro",
    "win-x64": "Ryzen 9 9900X",
    "linux-x64": "Ryzen 9 9900X",
    "linux-arm64": "Ampere Altra",
}
# Illustrative gaps exercise the eligibility rules. Never use these as compatibility claims.
GAPS = {
    ("web", "linux-arm64-webkit", "fresh"): "unsupported",
    ("web", "win-x64-gecko", "gatsby"): "untested",
    ("native", "linux-arm64", "wails"): "failed",
    ("server", "mac-arm64", "gin"): "incomplete",
}


def layout_matrix(track, profile, readings, month):
    base = layout_study(track, profile, readings, month)
    identities = {k: dict(version=v["version"], configuration=v["configuration"])
                  for k, v in base["entries"].items()}
    jobs, counts = {}, {}
    for cell in grid(track):
        jobs[cell] = {}
        counts[cell] = base["study_size"]
        for key, entry in base["entries"].items():
            gap = GAPS.get((track, cell, key))
            if gap and gap != "failed":
                jobs[cell][key] = gap
                continue
            rng = random.Random(f"{cell}-{key}")
            offsets = {name: 2 ** rng.uniform(-0.33, 0.33) for name in entry["blocks"][0]["metrics"]}
            offsets["peak_rss_mib"] = offsets["median_rss_mib"]
            blocks = []
            for block in entry["blocks"]:
                metrics = {k: v * offsets[k] for k, v in block["metrics"].items()}
                blocks.append(dict(metrics=metrics, failed=[profile["required"][0]] if gap else []))
            jobs[cell][key] = blocks
    return aggregate(base, identities, jobs, DEVICES, counts, base["seed"])


def local_data():
    data = snapshot(include_results=False)
    studies = []
    for track, profile in data["profiles"].items():
        readings = {t["id"]: series(track, profile, t["id"]) for t in data["tools"] if track in t["tabs"]}
        for month in range(7, 13):
            studies.extend(layout_matrix(track, profile, readings, month))
        if track == "web":
            studies.append(layout_study(track, profile, readings, 11, alternate=True))
    data["results"] = organize_studies(studies)
    return data


def build_local(*, html=None):
    if DEST.resolve() != DEST or (DEST.exists() and not (DEST / ".local-site").is_file()):
        raise ValueError("Choose a clean local output directory")
    DEST.mkdir(parents=True, exist_ok=True)
    (DEST / ".local-site").touch()
    shutil.copytree(ROOT / "docs", DEST, dirs_exist_ok=True, ignore=shutil.ignore_patterns("snapshot.js", "results"))
    if html is not None:
        (DEST / "index.html").write_bytes(html)
    write_assets(DEST, local_data(), local=True)
    print(DEST / "index.html")


if __name__ == "__main__":
    build_local()
