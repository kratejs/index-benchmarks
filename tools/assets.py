"""Static, demand-loaded result bundles for both HTTP and local file navigation."""

from collections import defaultdict
import json

from tools.protocol import digest, require

LOCAL = "if (location.protocol === 'file:' || ['localhost','127.0.0.1','[::1]'].includes(location.hostname)) "


def encode(value):
    return json.dumps(value, ensure_ascii=True, allow_nan=False, separators=(",", ":")).replace("<", "\\u003c")


def compile_assets(data, *, local=False):
    prefix = LOCAL if local else ""
    files, routes = {}, {}
    days, archives, series = defaultdict(list), defaultdict(list), defaultdict(list)

    def chunk(track, stem, value):
        version = digest(value)[:20]
        path = f"results/{track}/{stem}.js"
        files[path] = prefix + "window.registerResults(" + encode(version) + "," + encode(value) + ");\n"
        return f"{path}?v={version}"

    for study in data["results"]:
        track = study["track"]
        row = dict(study, entries={key: dict(entry) for key, entry in study["entries"].items()})
        days[track, study.get("date", "undated")].append(row)
        summary = {k: v for k, v in study.items() if k not in {"pairs", "cells", "entries"}}
        summary["configurations"] = len(study.get("cells", {}))
        summary["entries"] = {
            key: dict(version=entry["version"], configuration=entry.get("configuration", {}))
            for key, entry in study["entries"].items()
        }
        archives[track].append(summary)
        if "date" in study and not study.get("archived"):
            series[study["series"]].append(row)

    # Profiles only need a count and baseline. History charts request one matched series.
    for key, views in series.items():
        if len(views) < 2:
            continue
        history = defaultdict(list)
        for view in reversed(views):
            for name, entry in view["entries"].items():
                if entry["index"] is None or entry["failed"]:
                    continue
                rows = history[entry["series"]]
                if rows:
                    entry["past"] = dict(count=len(rows) + 1, first=rows[0]["index"])
                rows.append({k: entry[k] for k in ("index", "axes", "metrics", "version", "date")})
        if any(len(rows) > 1 for rows in history.values()):
            url = chunk(views[0]["track"], "history-" + key, history)
            for view in views:
                if any("past" in entry for entry in view["entries"].values()):
                    view["history"] = url

    for track, summaries in archives.items():
        routes[track] = dict(archive=chunk(track, "archive", summaries), days=[])
    for (track, stamp), views in days.items():
        plans = [{k: row[k] for k in ("plan", "scope", "policy", "archived") if k in row} for row in views]
        routes[track]["days"].append(dict(date=stamp, file=chunk(track, stamp, views), plans=plans))

    index = dict(data, results=[])
    if routes:
        index["datasets"] = routes
    files["snapshot.js"] = prefix + "window.KRATE_INDEX = " + encode(index) + ";\n"
    return files


def write_assets(dest, data, *, local=False, check=False):
    files = compile_assets(data, local=local)
    for name, contents in files.items():
        target = dest / name
        require(target.resolve() == target.absolute(), "unsafe asset path")
        if check:
            require(target.is_file() and target.read_text(encoding="utf-8") == contents, f"rebuild {name}")
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(contents, encoding="utf-8", newline="\n")
    # Only remove stale generated payloads carrying our own marker.
    for path in (dest / "results").glob("*/*.js"):
        if path.relative_to(dest).as_posix() not in files:
            require(not check and path.resolve() == path.absolute() and
                    path.read_text(encoding="utf-8").startswith((LOCAL if local else "") + "window.registerResults("),
                    f"unexpected or stale result file {path}")
            path.unlink()
