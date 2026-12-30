"""Offline review ledger. A receipt binds a decision, never authenticates its author."""

import re
from datetime import date, datetime, timezone
from itertools import combinations

from tools.build import link
from tools.protocol import digest, require, sha

from .spec import RUN
from .study import clock

GATES = (
    "registration",
    "equivalence",
    "source",
    "budget",
    "calibration",
    "schedule",
    "failures",
    "conflicts",
    "methodology",
    "reproduction",
    "redaction",
)
STAGES = ("experimental", "reproducible", "reviewed", "replicated", "verified")


def person(value):
    require(isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9-]{1,39}", value), "GitHub reviewer handle")
    return value.lower()


def eligibility(plan, report):
    return (
        plan["mode"] == report["mode"] == "study"
        and report["plan"] == digest(plan)
        and report["analysis"]
        and not report["issues"]
        and not report["analysis"]["failed"]
        and report["analysis"]["sessions"] >= RUN["minimum_sessions"]
        and set(report["analysis"]["entries"]) == set(plan["ids"])
    )


def template(plan, report, package):
    return dict(
        plan=digest(plan),
        receipts=report["receipts"],
        summary=digest(report),
        package=package,
        operator="",
        maintainers={k: [] for k in plan["ids"]},
        package_url="",
        registration=dict(at="", url="", contract=plan["contract"], plan=digest(plan)),
        implementations={
            k: dict(
                source=plan["builds"][k]["source"],
                minutes=0 if plan["config"]["track"] == "standard" else None,
                changes="",
                url="",
            )
            for k in plan["ids"]
        },
        attempts=[],
        decisions=[],
        corrections=[],
        replication=None,
    )


def decision_target(ledger):
    """Changes to disclosures invalidate old decisions. A subsequent replica is separate."""
    return digest({k: v for k, v in ledger.items() if k not in {"decisions", "replication"}})


def pending(ledger, author):
    """A blank decision is never an approval."""
    return dict(
        author=person(author),
        date="",
        evidence="",
        decision="pending",
        checks=dict.fromkeys(GATES, False),
        summary=ledger["summary"],
        target=decision_target(ledger),
        previous=digest(ledger["decisions"][-1]) if ledger["decisions"] else None,
    )


def disclosures(plan, report, ledger):
    item = ledger["registration"]
    require(
        set(item) == {"at", "url", "contract", "plan"}
        and item["contract"] == plan["contract"]
        and item["plan"] == report["plan"]
        and item["at"]
        and clock(plan["created"]) <= clock(item["at"]) < clock(report["windows"][0]["start"]),
        "registration must precede timing",
    )
    link(item["url"], repository=True)
    require(item["url"] != ledger["package_url"], "provide distinct preregistration evidence")
    require(set(ledger["implementations"]) == set(plan["ids"]), "missing implementation disclosure")
    for key, entry in ledger["implementations"].items():
        require(
            set(entry) == {"source", "minutes", "changes", "url"}
            and entry["source"] == plan["builds"][key]["source"]
            and type(entry["minutes"]) is int
            and 0 <= entry["minutes"] <= plan["tuning"]["minutes"]
            and entry["changes"].strip(),
            "implementation source or budget mismatch",
        )
        link(entry["url"], repository=True)
    seen = {report["plan"]}
    require(isinstance(ledger["attempts"], list), "attempts must be a list")
    for row in ledger["attempts"]:
        require(
            set(row) == {"plan", "reason", "url"}
            and sha(row["plan"])
            and row["plan"] not in seen
            and row["reason"].strip(),
            "invalid earlier attempt",
        )
        link(row["url"], repository=True)
        seen.add(row["plan"])


def check_replication(plan, report, replica):
    other, second = replica
    require(
        eligibility(other, second)
        and report["plan"] != second["plan"]
        and not set(report["receipts"]).intersection(second["receipts"]),
        "independent replication required",
    )
    for k in ("version", "contract", "config", "engine", "ids", "machine", "tuning", "instrument"):
        require(plan[k] == other[k], f"replication differs in {k}")
    require(plan["seed"] != other["seed"] and plan["challenge"] != other["challenge"], "same trial design")
    require(
        all(plan["pilot"][field] != other["pilot"][field] for field in ("pin", "receipt")),
        "replica reused the pilot",
    )
    for k in plan["ids"]:
        require(plan["builds"][k]["source"] == other["builds"][k]["source"], "replica source changed")
    # Equivalence of paired leads is checked across two studies.
    # Do not promote merely because the point estimates have the same order.
    a, b = report["analysis"]["pairs"], second["analysis"]["pairs"]
    require(len(a) == len(b) == len(list(combinations(plan["ids"], 2))), "replica coverage")
    for first, last in zip(a, b, strict=True):
        require((first["a"], first["b"]) == (last["a"], last["b"]), "replica pair mismatch")
        require(
            first["low"] - last["high"] >= -RUN["margin"] and first["high"] - last["low"] <= RUN["margin"],
            "replication unresolved",
        )


def assess(plan, report, package, ledger=None, replica=None):
    """The caller verifies the actual package, plan and all session pins first."""
    status = "experimental"
    if ledger is None:
        return status
    expected = template(plan, report, package)
    require(
        set(ledger) == set(expected)
        and sha(package)
        and all(ledger[k] == expected[k] for k in ("plan", "receipts", "summary", "package")),
        "wrong decision target",
    )
    require(eligibility(plan, report), "unqualified run can never be promoted")
    link(ledger["package_url"], repository=True)
    status = "reproducible"
    operator = person(ledger["operator"])
    conflicts = {operator}
    require(set(ledger["maintainers"]) == set(plan["ids"]), "missing conflicts")
    for tool, people in ledger["maintainers"].items():
        require(type(people) is list and people, "record all implementation maintainers")
        names = {person(p) for p in people}
        require(set(plan["conflict"].get(tool, [])) <= names, "unreported conflict")
        conflicts.update(names)
    require(
        type(ledger["decisions"]) is list and type(ledger["corrections"]) is list,
        "expected ordered review records",
    )
    if ledger["decisions"]:
        disclosures(plan, report, ledger)
    previous = None
    previous_date = clock(report["finished"]).date()
    target = decision_target(ledger)
    superseded = set()
    for change in ledger["corrections"]:
        require(
            set(change) == {"superseded", "reason", "url"}
            and sha(change["superseded"])
            and change["superseded"] not in superseded
            and change["superseded"] != package
            and change["reason"].strip(),
            "invalid correction",
        )
        link(change["url"], repository=True)
        superseded.add(change["superseded"])
    reviewers = set()
    decisions = {ledger["package_url"], ledger["registration"]["url"]}
    decisions.update(row["url"] for row in ledger["implementations"].values())
    for item in ledger["decisions"]:
        require(
            set(item) == {"author", "date", "evidence", "checks", "previous", "decision", "summary", "target"}
            and item["target"] == target
            and item["previous"] == previous
            and item["summary"] == ledger["summary"],
            "broken decision history",
        )
        previous = digest(item)
        name = person(item["author"])
        require(name not in conflicts and name not in reviewers, "reviewer is not independent")
        require(
            previous_date <= date.fromisoformat(item["date"]) <= datetime.now(timezone.utc).date(),
            "review date",
        )
        previous_date = date.fromisoformat(item["date"])
        link(item["evidence"], repository=True)
        require(item["evidence"] not in decisions, "duplicated review evidence")
        decisions.add(item["evidence"])
        require(
            set(item["checks"]) == set(GATES)
            and all(v is True for v in item["checks"].values())
            and item["decision"] == "approve",
            "unresolved review findings",
        )
        reviewers.add(name)
    if reviewers:
        status = "reviewed"
    require(bool(replica) == (ledger["replication"] is not None), "independent replica missing")
    if ledger["replication"] is not None:
        record = ledger["replication"]
        require(
            reviewers
            and replica
            and set(record) == {"operator", "summary", "url", "package"}
            and person(record["operator"]) not in (conflicts | reviewers)
            and record["summary"] == digest(replica[1])
            and record["package"] == replica[2]
            and sha(record["package"])
            and record["package"] != package
            and record["url"] not in decisions,
            "independent replica missing",
        )
        link(record["url"], repository=True)
        check_replication(plan, report, replica[:2])
        status = "verified" if len(reviewers) >= 2 else "replicated"
    return status
