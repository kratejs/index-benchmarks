"""Plan distributed studies and verify returned evidence offline. No workload execution."""

import argparse
from pathlib import Path

from tools import build, results, study
from tools.build import organize_studies
from tools.matrix import POLICY, aggregate, grid
from tools.protocol import PROFILES, REG, ROOT, digest, read, require, sha
from tools.scripts.index import prepare


def init(destination, track, ids):
    study.private_target(destination)
    template = prepare(track, ids)
    destination.mkdir(mode=0o700)
    for job, cell in grid(track).items():
        path = destination / job
        path.mkdir()
        template["mode"] = "manual"
        template["matrix"] = dict(job=job, browser_version="", unsupported={})
        template["scope"]["os_arch"] = cell["platform"] + " " + cell["architecture"]
        study.write(path / "draft.json", template)


def identities(plan):
    return {
        item["id"]: dict(version=item["version"], configuration=dict(
            item.get("configuration", {}), toolchain=item["toolchain"]))
        for item in plan["entrants"]
    }


def shared(bundle):
    plan = bundle["plan"]
    scope = plan["scope"]
    return dict(
        track=plan["profile"], version=bundle["version"], rules=bundle["rules_sha256"],
        scale=plan["scale"], collection=plan["mode"], seed=plan["seed"],
        scope={k: scope[k] for k in study.SCOPE if k not in
               {"hardware", "os_arch", "power", "clock", "reviewer", "exclusions"}},
        fixture=bundle["inputs_sha256"]["fixture"], protocol=bundle["inputs_sha256"]["protocol"],
        roster=sorted([*identities(plan), *plan["matrix"]["unsupported"]]),
    )


def lock(track, runs):
    """Freeze all job pins centrally before collection. A machine must match across engines."""
    cells = grid(track)
    require({p.name for p in runs.iterdir()} == set(cells), "expected exactly the scheduled jobs")
    machines, browsers, jobs = {}, {}, {}
    entrants = {}
    reference = None
    for key, cell in cells.items():
        path = study.relative(runs, key, directory=True)
        pin = digest(read(path / "plan.json"))
        bundle, observations = study.pinned(path, pin)
        require(observations == study.template(bundle), "lock before collecting observations")
        plan = bundle["plan"]
        slot = plan.get("matrix", {})
        require(plan["profile"] == track and slot.get("job") == key, "wrong campaign job")
        for name, identity in identities(plan).items():
            require(entrants.setdefault(name, identity) == identity, "entrant revision or configuration differs")
        common = shared(bundle)
        if reference is None:
            reference = common
        require(common == reference, "incompatible workload, snapshot, entrant, mode or controls")
        host = {k: plan["scope"][k] for k in ("hardware", "os_arch", "power", "clock")}
        require(machines.setdefault(cell["device"], host) == host, "machine differs across engines")
        version = slot["browser_version"]
        require(browsers.setdefault(cell["browser"], version) == version, "engine versions differ")
        jobs[key] = dict(pin=pin, blocks=plan["blocks"], harness=bundle["inputs_sha256"]["harness"],
                         unsupported=slot["unsupported"])
    require(sorted(entrants) == reference["roster"], "each entrant needs at least one planned study")
    return dict(policy=POLICY, shared=reference, machines=machines, browsers=browsers, jobs=jobs,
                entrants=entrants)


def inspect(path, pin):
    require(not (path / "interrupted.json").exists(), "unresolved interrupted job")
    bundle, data, proofs = study.validate(path, pin)
    job = bundle["plan"]["matrix"]["job"]
    # Bind both the schedule and every validated file, including manual observations.
    receipt = digest([job, pin, read(path / "observations.json"), proofs])
    return job, receipt, bundle, data


def verified_inputs(manifest, pin, runs, receipts, partial=False):
    require(sha(pin) and digest(manifest) == pin, "campaign digest mismatch")
    common, jobs = manifest["shared"], manifest["jobs"]
    track = common["track"]
    require(manifest["policy"] == POLICY and common["version"] == REG["version"]
            and common["rules"] == study.rules_digest(), "campaign rules changed")
    require(set(jobs) == set(grid(track)), "invalid campaign schedule")
    require(isinstance(receipts, dict) and set(receipts) <= set(jobs)
            and {p.name for p in runs.iterdir()} == set(receipts), "unexpected or unregistered returns")
    require(partial or set(jobs) == set(receipts), "missing returns")
    entries = manifest["entrants"]
    records = {}
    for key, job in jobs.items():
        if key not in receipts:
            records[key] = {name: "unsupported" if name in job["unsupported"] else "untested"
                            for name in entries}
            continue
        path = study.relative(runs, key, directory=True)
        name, receipt, bundle, data = inspect(path, job["pin"])
        require(name == key and receipt == receipts[key], "returned evidence digest mismatch")
        require(shared(bundle) == common and job["unsupported"] == bundle["plan"]["matrix"]["unsupported"]
                and identities(bundle["plan"]) == {k: v for k, v in entries.items() if k not in job["unsupported"]},
                "incompatible return")
        records[key] = {
            entrant: "unsupported" if entrant in job["unsupported"] else [
                dict(metrics=row["metrics"], failed=row["failed"])
                for row in data["rows"] if row["id"] == entrant
            ]
            for entrant in entries
        }
    conditions = dict(common, scope={k: v for k, v in common["scope"].items() if k != "snapshot_utc"})
    del conditions["roster"]
    meta = dict(track=track, date=common["scope"]["snapshot_utc"][:10], mode=common["scope"]["mode"],
                scale=common["scale"], version=common["version"], conditions=digest([
                    conditions, manifest["machines"], manifest["browsers"],
                    {key: job["harness"] for key, job in jobs.items()}]))
    hardware = {k: v["hardware"] for k, v in manifest["machines"].items()}
    counts = {k: job["blocks"] for k, job in jobs.items()}
    return meta, entries, records, hardware, counts, common["seed"]


def report_for(inputs, pin, receipts):
    views = organize_studies(list(aggregate(*inputs)))
    return dict(campaign=pin, receipts=receipts, results=views)


def review(manifest, pin, runs, receipts, partial=False):
    return report_for(verified_inputs(manifest, pin, runs, receipts, partial), pin, receipts)


def import_review(manifest, pin, runs, receipts, report, review_pin, reviewer, evidence, root=ROOT / "data"):
    """Revalidate all returns and bind the approval to the exact private report."""
    require(sha(review_pin) and digest(report) == review_pin, "review digest mismatch")
    inputs = verified_inputs(manifest, pin, runs, receipts)
    require(digest(report_for(inputs, pin, receipts)) == review_pin, "review differs from verified evidence")
    meta, entrants, records, hardware, counts, seed = inputs
    info = dict(**meta, campaign=pin, policy=POLICY, hardware=hardware, counts=counts, seed=seed,
                entrants=entrants, records_sha256=digest(records), reviewer=reviewer, evidence=evidence,
                browsers={k: v for k, v in manifest["browsers"].items() if k})
    by_id = {item["id"]: item for item in build.load("data/roster.json")["tools"]}
    legacy = read(root / "results.json") if (root / "results.json").exists() else []
    return results.save_pair(root, results.sources(root), info, records,
                             lambda files: build.read_results(files, legacy, by_id))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="action", required=True)
    drafts = sub.add_parser("init", help="write a separate private draft per machine and engine")
    freeze = sub.add_parser("lock", help="register the complete frozen schedule before collection")
    receipt = sub.add_parser("receipt", help="validate one returned study and print its evidence pin")
    check = sub.add_parser("review", help="import the returned studies and recompute private scores")
    approve = sub.add_parser("import", help="save one independently approved campaign to dated source files")
    approve.add_argument("--review-pin", required=True)
    approve.add_argument("--reviewer", required=True)
    approve.add_argument("--evidence", required=True)
    for command in (drafts, freeze):
        command.add_argument("track", choices=PROFILES)
    drafts.add_argument("destination", type=Path)
    drafts.add_argument("--ids", nargs="+", required=True)
    for command in (freeze, check, approve):
        command.add_argument("runs", type=Path)
        command.add_argument("manifest", type=Path)
    receipt.add_argument("run", type=Path)
    for command in (check, approve):
        command.add_argument("receipts", type=Path)
    approve.add_argument("report", type=Path)
    check.add_argument("output", type=Path)
    check.add_argument("--partial", action="store_true", help="record absent jobs as untested")
    for command in (receipt, check, approve):
        command.add_argument("--pin", required=True)
    args = cli.parse_args()
    try:
        if args.action == "init":
            init(args.destination, args.track, args.ids)
        elif args.action == "lock":
            study.private_target(args.manifest)
            manifest = lock(args.track, args.runs)
            study.write(args.manifest, manifest)
            print(digest(manifest))
        elif args.action == "receipt":
            job, pin, _, _ = inspect(args.run, args.pin)
            print(job, pin)
        elif args.action == "import":
            paths = import_review(read(args.manifest), args.pin, args.runs, read(args.receipts),
                                  read(args.report), args.review_pin, args.reviewer, args.evidence)
            for path in paths:
                print(ROOT / "data" / path)
        else:
            study.private_target(args.output)
            report = review(read(args.manifest), args.pin, args.runs, read(args.receipts), args.partial)
            study.write(args.output, report)
            print(args.output, "review digest", digest(report))
    except (KeyError, TypeError, ValueError, OSError) as exc:
        cli.error(str(exc))


if __name__ == "__main__":
    main()
