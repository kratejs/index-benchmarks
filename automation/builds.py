"""Hosted static packaging diagnostic. The guide pages are pre-generated HTML assets."""
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time

from tools.lab.apps import check_dependencies, environment, project, release, sources
from tools.lab.spec import configuration
from tools.protocol import require

COMMANDS = {"astro": ["astro", "build"], "next-js": ["next", "build"], "sveltekit": ["vite", "build"],
            "nuxt": ["nuxt", "generate"], "krate": ["krate", "build"]}
CONFIG = configuration("content", "medium")
EDIT = "guide/507/index.html"
PHASES = ("clean", "warm", "edited")


def corpus():
    pages = {k.removeprefix("public/"): v for k, v in sources("astro", CONFIG).items()
             if k.startswith("public/guide/")}
    require(len(pages) == 1000, "unexpected corpus size")
    for n in range(1, 1001):
        page = pages[f"guide/{n}/index.html"]
        require(f"<h1>Guide {n}</h1>".encode() in page and b'<a href="/">Return home</a>' in page,
                "invalid guide or return link")
    return pages


def edit(pages):
    changed = pages[EDIT].replace(b"Chapter 507 covers", b"Revised chapter 507 covers")
    require(changed != pages[EDIT], "edit did not apply")
    return {**pages, EDIT: changed}


def digest(pages):
    return sha256(b"".join(sha256(pages[name]).digest() for name in sorted(pages))).hexdigest()


def verify(report):
    pages = corpus()
    require(report["ranked"] is False and set(report["builds"]) == set(COMMANDS), "incomplete cohort")
    for tool in COMMANDS:
        rows = report["builds"][tool]
        require([r["phase"] for r in rows] == list(PHASES), "missing build")
        for row in rows:
            expected = edit(pages) if row["phase"] == "edited" else pages
            require(row["corpus"] == digest(expected) and row["pages"] == 1000, "wrong guide pages")
            require(row["elapsed_ms"] > 0 and row["max_rss_kib"] > 0 and row["cpu_s"] >= 0
                    and row["output_bytes"] >= sum(map(len, expected.values())), "invalid measurement")


def build(tool, folder):
    root = project(folder / tool, tool, CONFIG)
    env = environment(root)
    release_dir = release(root, tool, False)
    static = root / ("static" if tool == "sveltekit" else "public")
    data = corpus()
    rows = []
    with (folder / (tool + ".log")).open("x") as log:
        opts = dict(cwd=root, env=env, check=True, timeout=600, stdout=log, stderr=subprocess.STDOUT)
        subprocess.run(["npm", "ci", "--ignore-scripts", "--no-audit", "--no-fund"], **opts)
        installed = check_dependencies(root)
        for phase in PHASES:
            if phase == "edited":
                data = edit(data)
                (static / EDIT).write_bytes(data[EDIT])
            timing = folder / f"{tool}-{phase}.txt"
            executable, *args = COMMANDS[tool]
            command = ["/usr/bin/time", "-f", "%U %S %M", "-o", timing,
                       root / "node_modules/.bin" / executable, *args]
            start = time.perf_counter_ns()
            subprocess.run(command, **opts)
            elapsed = (time.perf_counter_ns() - start) / 1e6
            user, system, memory = timing.read_text().split()
            require(check_dependencies(root) == installed, "compiler changed dependencies")
            require((release_dir / "index.html").stat().st_size > 0, "missing homepage")
            pages = {path.relative_to(release_dir).as_posix(): path.read_bytes()
                     for path in (release_dir / "guide").rglob("index.html")}
            require(pages == data, f"{tool} {phase} failed guide verification")
            rows.append(dict(phase=phase, corpus=digest(pages), pages=len(pages), elapsed_ms=elapsed,
                             cpu_s=float(user) + float(system), max_rss_kib=int(memory),
                             output_bytes=sum(p.stat().st_size for p in release_dir.rglob("*") if p.is_file())))
            print(tool, phase, "verified all 1,000 pages", flush=True)
    return rows


def main(folder):
    folder.mkdir(parents=True, exist_ok=False)
    tools = list(COMMANDS)
    offset = int(os.environ.get("GITHUB_RUN_NUMBER", "0")) % len(tools)
    report = dict(ranked=False, revision=os.getenv("GITHUB_SHA"), image=os.getenv("ImageVersion"),
                  host=platform.platform(), node=subprocess.check_output(["node", "-v"], text=True).strip(),
                  fixture="Static packaging of pre-generated guides", builds={})
    for tool in tools[offset:] + tools[:offset]:
        report["builds"][tool] = build(tool, folder)
        (folder / "builds.json").write_text(json.dumps(report, indent=2) + "\n")
    verify(report)


if __name__ == "__main__":
    path = Path(sys.argv[1]).resolve()
    if sys.argv[2:] == ["--verify"]:
        verify(json.loads(path.read_text()))
    else:
        main(path)
