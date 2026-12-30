# Automated benchmark runs

Collection jobs are experimental. They upload diagnostic artifacts with read-only repository permissions. Verified exports enter the [results history](../results/) in separate commits. Keep separate records for different collectors, devices, browser builds and CI images. A passing check means the implementation and evidence passed the indicated checks. Check the instrument warnings before interpreting timings. Hosted runner power and thermal readings can be unavailable. The warning count is the number of checks affected, and each check can have several warnings.

## GitHub Actions

| Workflow | When in UTC | What it checks |
| --- | --- | --- |
| [Verify Index](https://github.com/kratejs/index-benchmarks/actions/workflows/index-checks.yml) | Pushes to main, PRs to main, Tuesdays at 05:13 | Collector tests, isolated Linux preparation, retained diagnostics, generated data and all nine archived replays |
| [Browser benchmarks](https://github.com/kratejs/index-benchmarks/actions/workflows/index-browser.yml) | Sundays at 03:37 | Linux x64, six small Standard apps, seven frameworks, Chromium, Firefox and WebKit. One job per app, up to three at once |
| [Ecosystem checks](https://github.com/kratejs/index-benchmarks/actions/workflows/index-ecosystem.yml) | Wednesdays at 04:43 | Static packaging, Opon CLI and Krate Native on hosted Linux |

Open a workflow and select **Run workflow** on main to start an extra run. The browser default checks the dashboard in Chromium. Select **all** in both menus for the 126 combinations. Only GitHub-hosted machines run repository code. The scheduled collection workflows retain artifacts for seven days. Several manual workflows keep exports for 14 days. Download a run's artifacts before expiry to retain evidence. GitHub can delay [scheduled runs](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule) and disables schedules after 60 days of public repository inactivity.

Each successful browser job saves an HTML report, raw evidence in `evidence.zip`, and JSON pins, summary and verification. The collector replays and checks the archive before reporting success. To reproduce the Linux check with the repository revision of the workflow, run the following with Python, Node and the pinned dependencies on a dedicated Linux host.

```sh
mkdir -p private-runs
python3 -B automation/prepare_linux.py . private-runs/linux
cd private-runs/linux
python3 -B index verify-package /path/to/evidence.zip --pin SHA256_FROM_SUMMARY
```

The Linux copy includes support for bounded PNG background and significant-bit metadata. The PNG file hash, checksums, pixel comparison and cross-entrant metadata comparison remain active. The original collector and archives stay unchanged.

### Additional manual runs

The [source structure pilot](quality/) checks selected upstream code on pinned revisions. It is separate from the performance studies and has no Index weight.

- [Functional compatibility](https://github.com/kratejs/index-benchmarks/actions/workflows/index-capabilities.yml) checks runtime and browser behavior. [Provider checks](https://github.com/kratejs/index-benchmarks/actions/workflows/index-providers.yml) verify source receipts and HTTP behavior. See the [coverage guide](capabilities/).
- [Extended browser sweep](https://github.com/kratejs/index-benchmarks/actions/workflows/index-sweep.yml) uses standard Linux x64 or ARM64 runners. Baseline covers six apps in the small standard configuration. Expansion covers the other five size and build combinations per app in all three browsers. Networks runs the small standard apps in Chromium under broadband, mobile and constrained profiles. Both combines expansion with networks. Single selects one complete group for troubleshooting.
- Each job publishes a verified JSON export after replay and retains raw archives separately. The [retained records](../results/diagnostics/) include the original job and artifact identifiers. Never combine these traces with pilot scores.
- [Portable CLI](https://github.com/kratejs/index-benchmarks/actions/workflows/index-cli.yml) runs launch, JSON, search and sort workloads under Opon, Bun, Deno and Node. Each process must return the independently calculated output. Eight rotations per task balance the host order. npm release integrity checks cover the Linux runtime binaries.
- [HTTP diagnostics](https://github.com/kratejs/index-benchmarks/actions/workflows/index-http.yml) compares Express, Fastify and Hono under Node on loopback with eight connections. The load generator runs in a second process on the same host. Its throughput is part of this measurement. Results do not estimate remote capacity.
- [Go and Rust HTTP diagnostics](https://github.com/kratejs/index-benchmarks/actions/workflows/index-compiled.yml) runs the same requests on Gin, Go net/http, axum and Actix Web. Each server appears twice in each position across the eight blocks. Go uses GOMAXPROCS=1. Actix uses one worker and axum runs on a current-thread Tokio runtime. The two server cohorts use separate runners. Raw timings should be interpreted within their own run.

### What the other jobs measure

- The static packaging diagnostic builds the same documentation app with Astro, Next.js, SvelteKit, Nuxt and Krate on one host. It times a clean build, a warm build and a build with one edited asset. Installation and validation are outside timing. All 1,000 guides are pre-generated HTML. This tests packaging and update propagation. It does not measure template generation or hot reload. Each output must contain the homepage and byte-identical guides including their return links. `/usr/bin/time` supplies CPU time and maximum RSS, which is not the sum of simultaneous processes. Run `python3 -B -m automation.builds builds.json --verify` from this revision to check the recorded corpus digests and completeness. Timings cannot be proved from the report alone.
- Opon default, Opon interpreter-only and Node execute the same JSON round trip in six balanced orders. All 18 fresh processes must produce the independently calculated answer. These timings include process startup.
- The desktop job checks the pinned development fixture on an Xvfb display with native CPU and system WebView separately. The virtual display cannot establish physical display latency. GPUI still needs a supported Windows setup.
- Review the pinned [upstream revisions](../.github/workflows/index-ecosystem.yml) before changing them. These diagnostics cover specific fixtures. They do not qualify a new leaderboard category.

## Dedicated Intel iMac

The Mac runs a per-user LaunchAgent. It never accepts Actions jobs, syncs branches, installs pull requests, or sends results to GitHub. It uses a reviewed local copy, a separate browser directory and a private working HOME. Dependency installation uses committed lockfiles with npm scripts disabled. The agent checks the measurement contract before each run.

- The first opportunity is 02:17 local time. While logged in and awake it checks at login and every 30 minutes. It waits for ten minutes of idle time and at least 10 GiB free. It does not turn on the Mac or change sleep settings.
- One automatic attempt per local day rotates through dashboard, content, commerce, data, dynamic and workspace. Each app has 21 short checks. A single lock prevents overlap. Timer coalescing can distort measurements, so the job uses launchd's Interactive process type during collection. It prevents idle system sleep only for the active collector.
- If the Mac is still idle after verification and it is before 05:00, it starts one balanced session. The engine rotates after every six workloads. Five tasks use a calibrated 98-turn pilot. Workspace uses a 98-turn short diagnostic to avoid the eight-hour full session. Each collector is capped at 90 minutes. The longer session checks for user activity every 30 seconds and stops if the user returns.
- `status.json` describes the latest attempt. `state` is for the browser grid. `balanced` is the separate session status. `last-verified.json` points to the last verified grid. Logs, incomplete evidence and the last 14 attempts are kept locally. Copy any evidence needed for a lasting study before it rotates out.
- Results are in `~/Library/Application Support/IndexBench/runs/<date-time-workload>/`. Open `report/index.html` for the short grid or `balanced/report/index.html` for a completed overnight session. The matching ZIP, receipt and JSON report stay alongside each report.

Run on the dedicated Mac to check the service and replay the latest verified grid.

```sh
cd "$HOME/Library/Application Support/IndexBench"
launchctl print "gui/$(id -u)/org.kratejs.index.benchmarks"
cat status.json
run=$(python/bin/python -c 'import json; print(json.load(open("last-verified.json"))["directory"])')
pin=$(python/bin/python -c 'import json,sys; print(json.load(open(sys.argv[1]))["package_sha256"])' "runs/$run/summary.json")
python/bin/python -B intel-v2/index verify-package "runs/$run/evidence.zip" --pin "$pin"
```

To pause while no job is running, use `launchctl bootout "gui/$(id -u)/org.kratejs.index.benchmarks"`. To keep it paused across logins, move the matching plist out of `~/Library/LaunchAgents/`. Restore it and use `launchctl bootstrap "gui/$(id -u)" "$HOME/Library/LaunchAgents/org.kratejs.index.benchmarks.plist"` to resume.

### Recreate or upgrade the private installation

Use the dedicated Mac only. Use the pinned collector in this checkout. The [Intel preparation script](prepare_intel.py) checks the original contract before building the Intel copy. Use a Python environment in `python/`, Node 24.24.0 in `node/`, and the browsers installed with `PLAYWRIGHT_BROWSERS_PATH="$PWD/browsers"`. Under the directory above, keep the reviewed checkout in `source/`. Run `python/bin/python -m pip install -r source/tools/requirements.txt` and `PLAYWRIGHT_BROWSERS_PATH="$PWD/browsers" python/bin/python -m playwright install chromium firefox webkit`. Copy the reviewed `prepare_intel.py`, `imac.py`, `web.py` and `balanced.py` beside the environment. Create `logs`, `home`, `cache/npm` and `runs` as private directories.

Run `python/bin/python -B prepare_intel.py source intel-v2` once for a fresh installation. The Intel copy declares the platform and requires matching browser process snapshots before measurement. Compare `python/bin/python -B intel-v2/index describe` with the expected contract in `imac.py`. Install the service from the logged-in account with `python/bin/python -B imac.py --install`. Keep older collectors available for their evidence. For updates, use a fresh directory, inspect the changes and verify the new contract before switching the agent. Do not point the agent at a moving checkout.

### One-time Intel collection

The separate sweep service shares the daily agent lock. Its local folder contains all 36 small, medium and large web groups across Standard and Optimized, plus five planned Chromium pilots. It reuses verified matching same-day dashboard and content grids. The long notebook pilot is excluded. A pause marker stops collection between jobs. The service stops after the queue finishes. A failed grid may be repeated once in full with the original attempt retained under incomplete. Failed pilots are never automatically retried. No screenshots or raw machine logs are sent by the agent. Use the local export script only for verified summaries.

## Retaining verified results

Keep each repeat under `results/diagnostics/repeats/<run>/`. Use the original GitHub run ID for hosted jobs and `intel-YYYYMMDD-HHMMSS` for a daily iMac collection. Retain only complete cohorts and replayed balanced pilots. Keep private profiles, machine paths and raw collector logs on the collector.

From the checkout root, validate incoming records and regenerate [checks.js](../results/web/checks.js) after changing its inputs.

```sh
python3 -B -m automation.check_diagnostics
python3 -B automation/preview_readings.py
python3 -B automation/preview_readings.py --check
```

Review the changed files before committing them. Repeat measurements stay separate from pilot scores. See [regression checks](../benchmarks/#regression-checks) for the full verification sequence.
