"""Private browser-test data. Never use fixtures to populate the public site."""

import sys
from pathlib import Path

from test_lab_campaign import cell, pilots, queue
from test_lab_evidence import make_plan, record

from tools.lab import campaign, report, study, validation
from tools.protocol import digest


def build(folder):
    report.overview(folder / "pilots", "pilots", validation.pilot_matrix(pilots()))
    q = queue(tracks=["standard", "optimized"], scales=["small", "large"])
    cases = {k: cell(q, k, shift=-6 if ".large." in k else 12) for k in q["jobs"] if k.startswith("standard")}
    report.overview(
        folder / "campaign", "campaign", dict(queue=q, views=campaign.all_views(q, cases, "standard", None))
    )
    k = next(iter(cases))
    name = q["releases"]["krate"]
    name.update(version="test-new", lock=digest("test-new"))
    later = cell(q, k, seed=7, day=6, shift=-8)
    series = campaign.history([cases[k], later])
    report.overview(folder / "history", "history", dict(series=series))
    first, second = folder / "pilot", folder / "study"
    pilot = make_plan(first, "pilot")
    receipts = record(first, pilot)
    report.render(folder / "pilot-report", *study.verify(first, pilot, receipts))
    plan = make_plan(second, "study", day=2, seed=52, prior=(first, pilot, receipts[0]))
    report.render(folder / "study-report", *study.verify(second, plan, record(second, plan, day=3)))


if __name__ == "__main__":
    build(Path(sys.argv[1]).resolve())
