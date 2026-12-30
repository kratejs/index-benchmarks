"""Build the static directory from explicit, reviewed inputs. No collection imports."""

import argparse
import re
import sys
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools import results as store
from tools.assets import write_assets
from tools.diagnostics import RECIPES_BY_REF
from tools.protocol import (
    HARDWARE,
    PROFILES,
    REG,
    ROOT,
    compare_scores,
    digest,
    label,
    number,
    read,
    require,
    sha,
    summarize,
    validate_configuration,
    validate_diagnostics,
    validate_registry,
)


def load(filename):
    return read(ROOT / filename)


def link(value, *, repository=False):
    require(label(value) and not re.search(r'[\s\\<>"\x00-\x1f]', value), "invalid public URL")
    url = urlsplit(value)
    require(
        url.scheme == "https" and url.hostname and not (url.username or url.password),
        "public evidence must use HTTPS",
    )
    if repository:
        require(
            url.netloc == "github.com"
            and re.fullmatch(r"/lksslbh/index/[\w./-]+", url.path)
            and ".." not in url.path
            and not (url.query or url.fragment),
            "invalid study evidence URL",
        )


def public_context(context, by_id, definitions):
    """Editorial observations are deliberately outside the scoring pipeline."""
    require(isinstance(context, dict) and set(context) <= set(by_id), "unknown context project")
    units = {k: pair[0] for group in definitions.values() for k, pair in group.items()}
    for key, values in context.items():
        require(isinstance(values, dict) and set(values) <= set(units), f"{key}: invalid profile field")
        for name, field in values.items():
            require(
                isinstance(field, dict) and set(field) == {"value", "as_of", "source", "scope"},
                f"document evidence and scope for {name}",
            )
            require(
                number(field["value"]) and label(field["scope"]) and len(field["scope"]) <= 320,
                f"invalid {name}",
            )
            if units[name] == "%":
                require(field["value"] <= 100, "invalid context percentage")
            if units[name] in ("lines", "files", "count"):
                require(type(field["value"]) is int, "integer required")
            require(date.fromisoformat(field["as_of"]).isoformat() == field["as_of"], "invalid date")
            link(field["source"])
    return context


BASE_FIELDS = {
    "track",
    "environment",
    "plan",
    "evidence",
    "version",
    "entries",
    "reviewer",
    "study_size",
    "seed",
}
STUDY_FIELDS = {"date", "hardware", "os_arch", "mode", "scale", "conditions"}


def validate_study(cohort, by_id):
    require(
        isinstance(cohort, dict) and set(cohort) in (BASE_FIELDS, BASE_FIELDS | STUDY_FIELDS),
        "only reviewed public summaries may be published",
    )
    track = cohort["track"]
    require(
        label(track) and track in PROFILES and label(cohort["version"]), "unknown track or missing protocol"
    )
    revision = cohort["version"]
    require(re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", revision), "invalid protocol version")
    if revision != REG["version"]:
        require(
            tuple(map(int, revision.split("."))) < tuple(map(int, REG["version"].split("."))),
            "unsupported protocol version",
        )
    require(label(cohort["environment"]) and label(cohort["reviewer"]), "name environment and reviewer")
    require(sha(cohort["plan"]), "invalid plan digest")
    link(cohort["evidence"], repository=True)
    dated = "date" in cohort
    if dated:
        stamp = cohort["date"]
        require(label(stamp) and date.fromisoformat(stamp).isoformat() == stamp, "invalid study date")
        require(all(label(cohort[k]) for k in ("hardware", "os_arch", "mode")), "missing test environment")
        require(cohort["scale"] in REG["scales"] and sha(cohort["conditions"]), "invalid study scope")
    entries, n = cohort["entries"], cohort["study_size"]
    require(isinstance(entries, dict) and len(entries) >= 2, "need paired results")
    require(type(n) is int and n >= 6 and n % len(entries) == 0, "unbalanced study")
    require(type(cohort["seed"]) is int, "missing registered seed")
    fields = {"version", "blocks", "diagnostics"} | ({"configuration"} if dated else set())
    for key, entry in entries.items():
        require(key in by_id and track in by_id[key]["tabs"], "invalid project")
        require(
            isinstance(entry, dict) and set(entry) == fields and label(entry["version"]),
            f"{key}: invalid entry",
        )
        require(isinstance(entry["blocks"], list) and len(entry["blocks"]) == n, "partial publication")
        if dated:
            config = entry["configuration"]
            require(isinstance(config, dict) and label(config.get("toolchain")), "missing toolchain")
            validate_configuration({k: v for k, v in config.items() if k != "toolchain"})


def summarize_study(cohort):
    """Recompute every score. Only allowlisted metadata and reduced values leave this function."""
    track = cohort["track"]
    public, totals = {}, {}
    for key, entry in cohort["entries"].items():
        summary, scores = summarize(PROFILES[track], entry["blocks"])
        if not summary["failed"]:
            totals[key] = scores
        validate_diagnostics(track, entry["diagnostics"], aggregate=True)
        public[key] = dict(summary, version=entry["version"], diagnostics=entry["diagnostics"])
        if "date" in cohort:
            public[key].update(configuration=entry["configuration"], date=cohort["date"])
    return dict(cohort, entries=public, pairs=compare_scores(totals, cohort["seed"]))


def public_cohort(cohort, by_id):
    validate_study(cohort, by_id)
    require(cohort["version"] == REG["version"], "stale protocol")
    return summarize_study(cohort)


def organize_studies(studies):
    """Preserve individual studies. Never pool scopes, dates, or unreviewed legacy snapshots."""
    seen, dates = set(), set()
    for study in studies:
        require(study["plan"] not in seen, "duplicate study plan")
        seen.add(study["plan"])
        if "date" not in study:
            study["series"] = study["plan"]
            continue
        scope = {
            k: study[k]
            for k in ("track", "version", "environment", "hardware", "os_arch", "mode", "scale", "conditions")
        }
        study["series"] = digest(scope)
        for key, entry in study["entries"].items():
            entry["series"] = digest([study["series"], key, entry["configuration"]])
            point = (entry["series"], study["date"])
            require(point not in dates, "duplicate tool date within a comparable series")
            dates.add(point)
    return sorted(studies, key=lambda c: (c.get("date", ""), c["plan"]), reverse=True)


def reviewed_studies(source, by_id):
    studies = []
    for cohort in source:
        validate_study(cohort, by_id)
        if cohort["version"] == REG["version"]:
            studies.append(summarize_study(cohort))
        else:
            # A previous protocol cannot be re-scored using today's rules.
            # Expose metadata and evidence only, never its blocks or diagnostics.
            archive = {k: v for k, v in cohort.items() if k != "entries"}
            archive["archived"] = True
            archive["entries"] = {
                key: {k: e[k] for k in ("version", "configuration") if k in e}
                for key, e in cohort["entries"].items()
            }
            studies.append(archive)
    return organize_studies(studies)


def read_results(files, legacy, by_id):
    require(isinstance(legacy, list), "expected a list of cohorts")
    standalone, campaigns = store.unpack(files)
    studies = reviewed_studies([*legacy, *standalone], by_id)
    for info, records in campaigns:
        studies.extend(store.campaign_views(info, records, by_id, link))
    return organize_studies(studies)


def snapshot(*, include_results=True):
    validate_registry()
    roster = load("data/roster.json")
    by_id, icons, colors = {}, set(), {}
    for entry in roster["tools"]:
        key = entry["id"]
        require(key not in by_id and re.fullmatch("[a-z0-9-]+", key), key)
        require(
            set(entry)
            == {"id", "repo", "tabs", "stars", "name", "language", "stack", "created", "license", "icon"},
            "unknown project property",
        )
        require(re.fullmatch(r"[\w.-]+/[\w.-]+", entry["repo"]), "invalid project path")
        require(entry["tabs"] and set(entry["tabs"]) <= set(PROFILES), key)
        require(type(entry["stars"]) is int and entry["stars"] >= 0, "invalid stars")
        require(re.fullmatch("[a-z0-9]+", entry["icon"]), key)
        path = ROOT / "docs/assets" / (entry["icon"] + ".svg")
        if path.is_file():
            icons.add(entry["icon"])
            fills = re.findall(r'fill="(#[0-9a-fA-F]{6})"', path.read_text(encoding="utf-8"))
            if fills:
                colors[entry["icon"]] = max(fills, key=fills.count).lower()
        by_id[key] = entry
    require(all(any(k in e["tabs"] for e in by_id.values()) for k in PROFILES), "empty sheet")
    results = []
    if include_results:
        legacy = load("data/results.json") if (ROOT / "data/results.json").exists() else []
        results = read_results(store.sources(ROOT / "data"), legacy, by_id)
    definitions = load("tools/references/context.json")
    values = load("data/context.json") if (ROOT / "data/context.json").is_file() else {}
    context = public_context(values, by_id, definitions)
    return dict(
        **roster,
        **REG,
        hardware=HARDWARE,
        recipes=RECIPES_BY_REF,
        contextFields=definitions,
        context=context,
        results=results,
        icons=sorted(icons),
        colors=colors,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    from tools.lab.report import public_data

    data = snapshot()
    public_data(check=args.check)
    write_assets(ROOT / "docs", data, check=args.check)
    print(f"{len(data['tools'])} candidates, {len(data['profiles'])} sheets, {len(data['results'])} cohorts")
