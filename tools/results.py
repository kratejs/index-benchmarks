"""Read and validate dated public inputs. No collection, private reports or browser code."""

from datetime import date
import json
import os
from pathlib import Path
import tempfile

from tools.matrix import HOSTS, POLICY, aggregate, grid
from tools.protocol import PROFILES, REG, digest, label, read, require, sha, validate_configuration

META = {"track", "date", "mode", "version", "scale", "conditions"}
FIELDS = META | {"campaign", "policy", "hardware", "counts", "seed", "entrants",
                 "reviewer", "evidence", "records_sha256", "browsers"}


def valid_date(stamp):
    require(label(stamp) and date.fromisoformat(stamp).isoformat() == stamp, "invalid results date")


def campaign_views(info, records, by_id, check_link):
    """Verify the allowlist, then recompute every view from matched blocks."""
    require(isinstance(info, dict) and set(info) == FIELDS, "invalid campaign metadata")
    track = info["track"]
    valid_date(info["date"])
    require(sha(info["campaign"]) and sha(info["conditions"]), "invalid campaign identity")
    require(info["version"] == REG["version"] and info["policy"] == POLICY, "unsupported campaign revision")
    require(label(info["mode"]) and info["scale"] in REG["scales"], "invalid workload")
    require(label(info["reviewer"]) and type(info["seed"]) is int, "missing reviewer or seed")
    check_link(info["evidence"], repository=True)
    require(isinstance(records, dict) and digest(records) == info["records_sha256"], "block digest mismatch")
    cells = grid(track)
    machines, browsers = info["hardware"], info["browsers"]
    require(isinstance(machines, dict) and set(machines) == set(HOSTS)
            and all(map(label, machines.values())), "invalid machine labels")
    require(isinstance(browsers, dict) and set(browsers) == {c["browser"] for c in cells.values() if c["browser"]}
            and all(map(label, browsers.values())), "invalid browser versions")
    entrants = info["entrants"]
    require(isinstance(entrants, dict) and len(entrants) >= 2, "missing campaign entrants")
    for key, entry in entrants.items():
        require(key in by_id and track in by_id[key]["tabs"], "unregistered tool or workload")
        require(isinstance(entry, dict) and set(entry) == {"version", "configuration"}
                and label(entry["version"]), "invalid entrant metadata")
        config = entry["configuration"]
        require(isinstance(config, dict) and label(config.get("toolchain")), "missing toolchain")
        validate_configuration({k: v for k, v in config.items() if k != "toolchain"})
    counts = info["counts"]
    require(isinstance(counts, dict) and set(cells) == set(records) == set(counts), "incomplete schedule")
    for key, job in records.items():
        require(isinstance(job, dict) and set(job) == set(entrants), "job roster mismatch")
        active = [blocks for blocks in job.values() if blocks != "unsupported"]
        n = counts[key]
        require(len(active) >= 2 and type(n) is int and n >= 6 and n % len(active) == 0,
                "unbalanced campaign blocks")
        require(all(isinstance(blocks, list) and len(blocks) == n for blocks in active), "partial campaign")
    require(all(any(isinstance(job[key], list) for job in records.values()) for key in entrants),
            "entrant has no observations")
    meta = {k: info[k] for k in META}
    for result in aggregate(meta, entrants, records, machines, counts, info["seed"]):
        yield dict(result, reviewer=info["reviewer"], evidence=info["evidence"],
                   campaign=info["campaign"], browsers=browsers)


def sources(root):
    """Associate each dated result with exactly one campaign or standalone study."""
    files = {}
    for directory in ("campaigns", "results"):
        base = root / directory
        require(not base.is_symlink(), "unsafe input directory")
        for path in sorted(base.rglob("*.json")):
            require(path.resolve() == path.absolute(), "unsafe input path")
            key = path.relative_to(root)
            require(len(key.parts) == (2 if directory == "campaigns" else 3), "invalid shard path")
            if directory == "results":
                require(key.parts[1] in PROFILES, "unknown result directory")
            valid_date(path.stem)
            rows = read(path)
            require(isinstance(rows, list) and rows, "expected nonempty dated results")
            files[key] = rows
    return files


def unpack(files):
    campaigns, results, standalone = {}, {}, []
    for path, rows in files.items():
        for item in rows:
            require(isinstance(item, dict), "invalid dated input")
            if path.parts[0] == "campaigns":
                key = item.get("campaign")
                require(sha(key) and key not in campaigns and item.get("date") == path.stem,
                        "duplicate or misdated campaign")
                campaigns[key] = item
            elif "campaign" in item:
                key = item["campaign"]
                require(sha(key) and key not in results and set(item) == {"campaign", "records"},
                        "duplicate or malformed campaign results")
                results[key] = (path, item["records"])
            else:
                require(item.get("track") == path.parts[1] and item.get("date") == path.stem,
                        "study in wrong shard")
                standalone.append(item)
    require(campaigns.keys() == results.keys(), "unmatched campaign and result files")
    paired = []
    for key, info in campaigns.items():
        path, records = results[key]
        require(info.get("track") == path.parts[1] and info["date"] == path.stem, "campaign in wrong shard")
        paired.append((info, records))
    return standalone, paired


def save_pair(root, files, info, records, validate):
    """Validate the entire prospective dataset before replacing either dated file."""
    valid_date(info["date"])
    require(info["track"] in PROFILES, "unknown workload")
    filename = info["date"] + ".json"
    changes = {
        Path("campaigns") / filename: info,
        Path("results") / info["track"] / filename: dict(campaign=info["campaign"], records=records),
    }
    updated = dict(files)
    for name, row in changes.items():
        updated[name] = [*files.get(name, []), row]
    validate(updated)
    staged, originals, installed = {}, {}, []
    try:
        for name in changes:
            target = root / name
            require(target.resolve() == target.absolute(), "unsafe output path")
            target.parent.mkdir(parents=True, exist_ok=True)
            originals[target] = target.read_bytes() if target.exists() else None
            require((read(target) if target.exists() else None) == files.get(name), "input changed during import")
            with tempfile.NamedTemporaryFile(dir=target.parent, delete=False, mode="w", encoding="utf-8") as f:
                staged[target] = Path(f.name)
                json.dump(updated[name], f, ensure_ascii=False, indent=2, allow_nan=False)
                f.write("\n")
        for target, tmp in staged.items():
            os.replace(tmp, target)
            installed.append(target)
    except BaseException:
        for target in installed:
            if originals[target] is None:
                target.unlink()
            else:
                target.write_bytes(originals[target])
        raise
    finally:
        for tmp in staged.values():
            tmp.unlink(missing_ok=True)
    return list(changes)
