"""Render real, labelled studies. Never write a private observation into a public dataset."""

from tools.assets import encode
from tools.protocol import ROOT, read, require
from tools.study import private_target

from .analysis import resamples
from .history import historical_report, presets
from .spec import PACKAGES, SPEC, seed_for, weights_for

DOCS = ROOT / "docs"


def data(plan, report):
    roster = read(ROOT / "data/roster.json")["tools"]
    names = {r["id"]: r["name"] for r in roster if r["id"] in PACKAGES}
    if plan:
        mode = plan["mode"]
        machine = plan["machine"]
        scope = dict(
            hardware=machine["cpu"],
            graphics=machine["graphics"],
            npm=machine["npm"],
            runtime=machine["node"],
            browser=machine["engine"] + " " + machine["browser"],
            os=machine["system"] + " " + machine["os"],
            date=report["finished"][:10],
            versions={k: m["version"] for k, m in plan["builds"].items()},
            review=(
                "Local measurement. No independent review"
                if "ledger" not in report
                else "Review ledger records " + str(len(report["ledger"]["decisions"])) + " approvals"
            ),
            sponsor=" / ".join(k + " · " + ", ".join(v) for k, v in plan["conflict"].items())
            or "Local study",
            workload=plan["config"]["workload"],
            network=plan["config"]["network"],
            adapter=plan["adapter"],
            scale=plan["config"]["scale"],
            track=plan["config"]["track"],
            seed=plan["seed"],
        )
        report = dict(report, mode=mode, scope=scope, scoring_version=plan["version"])
        if not report["analysis"]:
            report["rows"] = []
    indices = []
    if report["analysis"]:
        analysis = report["analysis"]
        count = analysis[analysis["resampling"]]
        indices = list(resamples(count, seed_for(report["scope"]["seed"], "paired"), analysis["draws"]))
    return dict(
        report=report,
        protocol=SPEC,
        names=names,
        indices=indices,
        models={k: weights_for(k) for k in SPEC["presets"]} if plan else presets(),
    )


def public_data(*, check=False):
    payload = "window.indexLab = " + encode(data(None, historical_report())) + ";\n"
    path = DOCS / "lab-data.js"
    if check:
        require(path.read_text(encoding="utf-8") == payload, "rebuild the historical lab snapshot")
    else:
        path.write_text(payload, encoding="utf-8", newline="\n")


INLINE_LIMIT = 16 * 1024 * 1024


def render(dest, plan, report, *, bundle=None):
    """Attach only a caller-verified reproduction ZIP. Large files stay beside the page."""
    private_target(dest)
    payload = data(plan, report)
    sibling = None
    if bundle:
        import base64
        import hashlib
        from pathlib import Path

        src, pin = Path(bundle[0]), bundle[1]
        name = "index-" + pin[:16] + ".zip"
        content = None
        if src.stat().st_size <= INLINE_LIMIT:
            raw = src.read_bytes()
            require(hashlib.sha256(raw).hexdigest() == pin, "download changed")
            content = base64.b64encode(raw).decode("ascii")
        else:
            sibling = dest / name
        payload["download"] = dict(name=name, sha256=pin, bytes=src.stat().st_size, content=content)
    payload = encode(payload)
    template = (DOCS / "lab.html").read_text(encoding="utf-8")
    css = (DOCS / "lab.css").read_text(encoding="utf-8")
    template = template.replace('<link rel="stylesheet" href="lab.css">', "<style>" + css + "</style>")
    template = template.replace('href="index.html"', 'href="https://lksslbh.github.io/index/"')
    for name in ("theme", "lab-data", "lab"):
        source = (
            "window.indexLab = " + payload + ";"
            if name == "lab-data"
            else (DOCS / (name + ".js")).read_text(encoding="utf-8")
        )
        template = template.replace(f'<script src="{name}.js"></script>', "<script>" + source + "</script>")
    dest.mkdir(mode=0o700, parents=True, exist_ok=False)
    if sibling:
        import shutil

        from tools.study import file_hash

        with src.open("rb") as source, sibling.open("xb") as target:
            shutil.copyfileobj(source, target)
        require(file_hash(sibling) == pin, "download changed")
    (dest / "index.html").write_text(template, encoding="utf-8", newline="\n")


def overview(destination, kind, payload):
    """Embed only the supplied, verified selections. No server, CDN or remote fonts."""
    private_target(destination)
    from .spec import LAB

    roster = read(ROOT / "data/roster.json")["tools"]
    names = {r["id"]: r["name"] for r in roster if r["id"] in PACKAGES}
    title = {
        "checks": "Implementation checks",
        "campaign": "Framework coverage",
        "history": "Release history",
        "pilots": "Pilot validation",
    }[kind]
    data = encode(dict(kind=kind, report=payload, names=names, protocol=SPEC))
    css = (DOCS / "lab.css").read_text(encoding="utf-8")
    theme = (DOCS / "theme.js").read_text(encoding="utf-8")
    app = (LAB / "overview.js").read_text(encoding="utf-8")
    template = (LAB / "overview.html").read_text(encoding="utf-8")
    document = (
        template.replace("__TITLE__", title)
        .replace("__STYLE__", css)
        .replace("__THEME__", theme)
        .replace("__APP__", app)
        .replace("__DATA__", data)
    )
    destination.mkdir(mode=0o700, parents=True, exist_ok=False)
    (destination / "index.html").write_text(document, encoding="utf-8", newline="\n")


def integration(groups, directory=None):
    """One visible row for each checked deployment and browser, including all receipt pins."""
    import base64
    import hashlib

    rows = []
    runs = []
    machines = {}
    examples = {}
    seen = set()
    methods = {group["contract"] for _, group in groups}
    require(len(methods) == 1, "collector mismatch")
    for path, group in groups:
        runs.append({k: group[k] for k in ("pin", "start", "stop")})
        for row in group["rows"]:
            engine = row["engine"]
            host = group["machines"][engine]
            device = host["device"]
            key = device + "/" + engine
            require(machines.setdefault(key, host) == host, "changed browser or machine within a test cell")
            slot = (key, row["workload"], row["scale"], row["track"], row["tool"], row["network"])
            require(slot not in seen, "duplicate integration result")
            seen.add(slot)
            rows.append(dict(row, run=group["pin"], device=device))
            if directory:
                build = ".".join(slot[1:5])
                for state, fingerprint in row["images"].items():
                    if fingerprint in examples:
                        continue
                    raw = (path / build / engine / (state + ".png")).read_bytes()
                    require(
                        raw.startswith(b"\x89PNG\r\n\x1a\n")
                        and hashlib.sha256(raw).hexdigest() == row["images"][state],
                        "changed preview",
                    )
                    examples[fingerprint] = "data:image/png;base64," + base64.b64encode(raw).decode("ascii")
    summary = dict(
        contract=methods.pop(),
        ranked=False,
        pins=runs,
        machines=machines,
        releases=sum(
            len({(r["workload"], r["scale"], r["track"], r["tool"]) for r in g["rows"]}) for _, g in groups
        ),
        conformance=len(rows),
        measurements=sum("diagnostics" in r for r in rows),
        full_traces=sum(r.get("trace") == "full" for r in rows),
        visual_comparisons=sum(bool(r["visual_peers"]) for r in rows),
        instrument_warnings=sum(bool(r.get("warnings")) for r in rows),
        verified_users=sum(r.get("verified_users", 0) for r in rows),
        timed_actions=sum(r.get("actions", 0) for r in rows),
    )
    if directory:
        overview(directory, "checks", dict(summary, rows=rows, examples=examples))
    return summary
