"""Opt-in production integration checks. Retain compact evidence and no rankings."""

import secrets
import shutil
import sys
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.protocol import digest, read, require, sha
from tools.study import file_hash, private_target, write

from . import visual
from .apps import check_provenance, compile_project, project, provenance, source_digest
from .browser import ENGINES, launch
from .calibration import LIMITS
from .conformance import (
    acceptance,
    challenge_hash,
    check_proof,
    expected_views,
    inspect,
)
from .external import check_machine
from .hosting import deployment, manifest, serve
from .machine import identity, utc
from .measurement import measure, reduce_record
from .spec import PACKAGES, PINS, SPEC, configuration, entrants
from .study import clock, contract, digest_tree, turn_issues


def check_batch(batch, folders):
    """Only groups with multiple implementations can establish visual agreement."""
    if len(batch) == 1:
        check_proof(next(iter(batch.values())))
        return visual.compare(batch, folders)
    result = {}
    acceptance(batch, folders, visual_results=result)
    return result


def validate_trace(probe, full, seed, network, engines):
    require(type(probe) is bool and type(full) is bool and (probe or not full), "invalid trace mode")
    require(type(seed) is int and 0 <= seed < 2**53, "invalid trace seed")
    require(
        network in SPEC["network"]
        and (network == "local" or (probe and set(engines) <= {"chromium", "edge"})),
        "network shaping requires a Chromium trace",
    )


def exercise(
    directory,
    ids,
    tasks,
    scales,
    tracks,
    engines,
    dependencies,
    install,
    probe,
    *,
    full=False,
    seed=421,
    network="local",
):
    """Run the same checks as prepare against identical releases in each selected browser."""
    from playwright.sync_api import sync_playwright

    private_target(directory)
    validate_trace(probe, full, seed, network, engines)
    directory = directory.resolve()
    require(bool(install) != bool(dependencies), "choose one dependency source")
    for group in (tasks, scales, tracks, engines):
        require(group and len(group) == len(set(group)), "duplicate selection")
    directory.mkdir(mode=0o700, parents=True, exist_ok=False)
    result = dict(
        contract=contract(),
        engines=engines,
        ids=ids,
        checks={},
        ranked=False,
        start=utc(),
        workloads=tasks,
        scales=scales,
        tracks=tracks,
        probe=probe,
        full=full,
        seed=seed,
        network=network,
        machines={},
    )
    with sync_playwright() as pw:
        for task, scale in product(tasks, scales):
            peers = {engine: {} for engine in engines}
            challenge = secrets.randbits(52)
            for track in tracks:
                cfg = configuration(task, scale, track, network)
                entrants(ids, cfg, minimum=1)
                dynamic = task == "dynamic"
                for tool in ids:
                    name = ".".join((task, scale, track, tool))
                    print(name, file=sys.stderr, flush=True)
                    dest = directory / name
                    dest.mkdir()
                    with TemporaryDirectory(dir=directory) as tmp:
                        root = Path(tmp) / tool
                        project(root, tool, cfg)
                        require(digest_tree(root) == source_digest(tool, cfg), "project drift")
                        try:
                            compile_project(root, dependencies=dependencies, install=install)
                            release = manifest(root, tool, dynamic, dest / "release.json")
                            build = provenance(root, tool, dynamic)
                            for engine in engines:
                                folder = dest / engine
                                folder.mkdir()
                                with (
                                    launch(pw, engine) as (browser, _),
                                    serve(root, tool, dynamic) as (url, _),
                                ):
                                    if engine not in result["machines"]:
                                        host = identity(browser, engine, directory)
                                        check_machine(host, engine)
                                        result["machines"][engine] = host
                                    else:
                                        require(
                                            browser.version == result["machines"][engine]["browser"],
                                            "browser version changed",
                                        )
                                    proof = inspect(browser, url, cfg, challenge, folder)
                                write(folder / "checks.json", proof)
                                require(proof["views"] == expected_views(cfg, challenge), "output drift")
                                peers[engine][name] = proof
                                if probe:
                                    raw = measure(pw, root, tool, cfg, engine, seed, smoke=not full)
                                    write(folder / "raw.json", raw)
                                    reduced = reduce_record(raw, cfg, seed, release["bytes"], smoke=not full)
                                    write(folder / "diagnostics.json", reduced["diagnostics"])
                            require(manifest(root, tool, dynamic) == release, "release mutated during checks")
                            result["checks"][name] = dict(
                                release=release,
                                build=build,
                                challenge=challenge,
                                evidence=digest_tree(dest),
                                source=source_digest(tool, cfg),
                            )
                        except BaseException:
                            for log in root.glob("*.log"):
                                shutil.copyfile(log, dest / log.name)
                            raise
                for engine, batch in peers.items():
                    check_batch(batch, {name: directory / name / engine for name in batch})
    require(result["contract"] == contract(), "collector changed during integration checks")
    result["stop"] = utc()
    write(directory / "checks.json", result)
    audit(directory, digest(result))
    return dict(
        releases=len(result["checks"]),
        engines=engines,
        measurements=probe,
        trace="full" if full else "short" if probe else "none",
        visual_peers=len(ids) * len(tracks) - 1,
        conformance=len(engines) * len(result["checks"]),
        sha256=digest(result),
        ranked=False,
    )


def audit(directory, pin):
    """Recheck a complete integration grid and every recorded diagnostic without running an app."""
    require(not directory.is_symlink(), "invalid integration path")
    index = read(directory / "checks.json")
    require(sha(pin) and digest(index) == pin, "integration receipt mismatch")
    require(
        index["contract"] == contract() and index["ranked"] is False and type(index["probe"]) is bool,
        "wrong integration method",
    )
    start, stop = clock(index["start"]), clock(index["stop"])
    require(start < stop <= clock(utc()), "invalid integration clock")
    ids, engines = index["ids"], index["engines"]
    full, seed, network = index["full"], index["seed"], index["network"]
    validate_trace(index["probe"], full, seed, network, engines)
    for group, allowed in (
        ("workloads", SPEC["workloads"]),
        ("scales", SPEC["scales"]),
        ("tracks", SPEC["tracks"]),
        ("engines", ENGINES),
    ):
        chosen = index[group]
        require(
            chosen and set(chosen) <= set(allowed) and len(chosen) == len(set(chosen)), "invalid test grid"
        )
    require(set(index["machines"]) == set(engines), "machine coverage")
    for name, host in index["machines"].items():
        check_machine(host, name)
    require(
        {p.name for p in directory.iterdir()} == set(index["checks"]) | {"checks.json"},
        "unexpected integration files",
    )
    checked = set()
    rows = []
    for task, scale in product(index["workloads"], index["scales"]):
        peers = {engine: {} for engine in engines}
        for track in index["tracks"]:
            cfg = configuration(task, scale, track, network)
            entrants(ids, cfg, minimum=1)
            for tool in ids:
                key = ".".join((task, scale, track, tool))
                require(key in index["checks"], "incomplete integration grid")
                checked.add(key)
                item = index["checks"][key]
                folder = directory / key
                require(
                    digest_tree(folder) == item["evidence"] and item["source"] == source_digest(tool, cfg),
                    "changed integration evidence",
                )
                require(
                    {p.name for p in folder.iterdir()} == set(engines) | {"release.json"}, "invalid engines"
                )
                challenge = item["challenge"]
                require(type(challenge) is int and 0 <= challenge < 2**52, "invalid challenge")
                build = deployment(read(folder / "release.json"), task == "dynamic", cfg)
                require(item["release"] == build, "release drift")
                check_provenance(item["build"], tool, task == "dynamic")
                version = read(PINS / tool / "package.json")["dependencies"][PACKAGES[tool]]
                for engine in engines:
                    path = folder / engine
                    expected = {"initial.png", "changed.png", "narrow.png", "checks.json"}
                    if index["probe"]:
                        expected.update(("raw.json", "diagnostics.json"))
                    require({p.name for p in path.iterdir()} == expected, "unexpected check files")
                    proof = read(path / "checks.json")
                    require(
                        proof["challenge"] == challenge_hash(cfg, challenge)
                        and proof["views"] == expected_views(cfg, challenge),
                        "integration states differ",
                    )
                    for state in ("initial", "changed", "narrow"):
                        with (path / (state + ".png")).open("rb") as image:
                            require(
                                image.read(16) == b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR", "invalid screenshot"
                            )
                        require(
                            file_hash(path / (state + ".png")) == proof["images"][state], "screenshot drift"
                        )
                    peers[engine][key] = proof
                    row = dict(
                        tool=tool,
                        version=version,
                        engine=engine,
                        workload=task,
                        scale=scale,
                        track=track,
                        network=network,
                        visual_peers=len(ids) * len(index["tracks"]) - 1,
                        release=build,
                        images=proof["images"],
                        states=len(proof["views"]),
                        resources=len(set(proof["requests"])),
                        evidence=item["evidence"],
                        source=item["source"],
                    )
                    if index["probe"]:
                        raw = read(path / "raw.json")
                        require(
                            start <= clock(raw["start"]) < clock(raw["stop"]) <= stop, "invalid trace clock"
                        )
                        reduced = reduce_record(raw, cfg, seed, build["bytes"], smoke=not full)
                        require(
                            digest(reduced["diagnostics"]) == digest(read(path / "diagnostics.json")),
                            "diagnostic mismatch",
                        )
                        row.update(
                            diagnostics=reduced["diagnostics"],
                            trace="full" if full else "short",
                            visits=len(raw["visits"]),
                            rounds=len(raw["soak"]["rounds"]),
                            warnings=turn_issues(raw, reduced, LIMITS),
                            actions=sum(len(v["journey"]["actions"]) for v in raw["visits"])
                            + sum(len(r["actions"]) for r in raw["soak"]["rounds"]),
                            verified_users=len(raw.get("burst", {}).get("verified_users", [])),
                        )
                    rows.append(row)
        for engine, batch in peers.items():
            visual_results = check_batch(batch, {name: directory / name / engine for name in batch})
            for row in rows:
                if (row["engine"], row["workload"], row["scale"]) == (engine, task, scale):
                    row["visual"] = visual_results
    require(checked == set(index["checks"]), "unexpected grid cell")
    return dict(
        contract=index["contract"],
        pin=pin,
        ranked=False,
        start=index["start"],
        stop=index["stop"],
        machines=index["machines"],
        checks=[c for c in SPEC["checks"] if c != "visual" or rows[0]["visual_peers"]],
        rows=rows,
    )
