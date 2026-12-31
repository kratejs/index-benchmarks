"""Local customer-facing scenarios across independent production applications.

Run with Node 24 and the Playwright 1.66.1 Chromium shell in a clean workspace.
Only dependency preparation needs network access. Never deploy these fixtures.
"""

from pathlib import Path
import json
import os
import shutil
import subprocess
import sys
from pins import pins
from install import install, deps

HERE = Path(__file__).resolve().parent
WORK = Path(os.getenv("CHECKS_WORK", "extras-fixtures")).resolve()
OUT = Path(os.getenv("CHECKS_OUT", "extras-results.json")).resolve()
EXTRA = {
    "krate": "@krate/base-docs-theme@0.6.0",
    "next-js": "@next/mdx@16.5.3 @mdx-js/loader@3.2.0 @mdx-js/react@3.2.0 sass@1.97.3 @fontsource/inter@6.0.2 next-intl@4.17.5",
    "angular": "@angular/localize@22.3.4",
    "astro": "astro-icon@1.2.0",
    "sveltekit": "@sveltejs/enhanced-img@1.0.2",
    "qwik-city": "",
    "nuxt": "@nuxt/image@2.2.1 @nuxtjs/i18n@10.8.0",
    "solidstart": "",
    "tanstack-start": "",
    "gatsby": "gatsby-plugin-image@3.16.1 gatsby-plugin-sharp@5.16.1 gatsby-transformer-sharp@5.16.1 gatsby-source-filesystem@5.16.1",
}
for name, packages in EXTRA.items():
    pins[name] += " " + packages + " playwright@1.66.1"


def prepare(tool):
    root = WORK / tool
    if not (root / "node_modules").is_dir():
        install(root, tool)
    for name, expected in deps(tool).items():
        actual = json.loads((root / "node_modules" / name / "package.json").read_text())["version"]
        if expected != actual:
            raise ValueError(f"{name} expected {expected}, got {actual}")
    for path in [
        "probes/check.mjs",
        "probes/fixture.mjs",
        "journeys/host.mjs",
        "depth/support.mjs",
        "extras/photo.mjs",
    ]:
        shutil.copyfile(HERE / path, root / Path(path).name)
    return root


def run(tool):
    root = prepare(tool)
    shutil.copyfile(HERE / "extras" / f"{tool}.mjs", root / "verify.mjs")
    env = {
        **os.environ,
        "CI": "1",
        "NEXT_TELEMETRY_DISABLED": "1",
        "NUXT_TELEMETRY_DISABLED": "1",
        "GATSBY_TELEMETRY_DISABLED": "1",
        "GATSBY_CPU_COUNT": "2",
        "GATSBY_DISABLE_CACHE_PERSISTENCE": "1",
        "ASTRO_TELEMETRY_DISABLED": "1",
        "NG_CLI_ANALYTICS": "false",
        "NO_UPDATE_NOTIFIER": "1",
    }
    version = next(iter(deps(tool).values()))
    rows = {}
    for i in (1, 2):
        print(tool, version, "trial", i, file=sys.stderr, flush=True)
        out = subprocess.run(
            ["node", "verify.mjs"], cwd=root, env=env, stdout=subprocess.PIPE, text=True, timeout=300
        )
        if out.returncode:
            print(out.stdout[-2000:], file=sys.stderr)
            out.check_returncode()
        seen = set()
        for line in out.stdout.splitlines():
            if not line.startswith("CHECK "):
                continue
            item = json.loads(line[6:])
            observation = item.pop("observed")
            key = (item["track"], item["name"])
            if key in seen:
                raise ValueError(f"Duplicate check {key}")
            seen.add(key)
            if i == 1:
                rows[key] = dict(id=tool, version=version, **item, actual=[])
            if any(rows[key][k] != v for k, v in item.items()):
                raise ValueError(f"Inconsistent trials {key}")
            rows[key]["actual"].append(observation)
        if not seen or seen != set(rows):
            raise ValueError(f"Incomplete trial for {tool}")
    return list(rows.values())


def main(tools):
    rows = []
    issues = []
    for tool in tools:
        try:
            rows.extend(run(tool))
        except Exception as exc:
            print(tool, exc, file=sys.stderr)
            issues.append(tool)
    OUT.parent.mkdir(exist_ok=True, parents=True)
    OUT.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n")
    failures = [r for r in rows if r["actual"] != [r["expected"]] * 2]
    for row in failures:
        print(row, file=sys.stderr)
    print(len(rows), "checks,", len(failures), "mismatches,", len(issues), "incomplete fixtures")
    if issues:
        raise SystemExit(1)


if __name__ == "__main__":
    main(sys.argv[1:] or list(EXTRA))
