# Framework benchmark lab

Run commands from the checkout root. `./index` and `python3 -B -m tools.lab` use the same CLI. Offline inspection, planning, replay and analysis require Python 3.10 or newer and its standard library. The six-workload suite has its own protocol in [suites/web/protocol.json](../../suites/web/protocol.json). Keep the historical single-catalogue results separate.

## Try the historical study

```sh
./index verify web-2026-12-29
./index compare krate vite-react --preset responsive
./index report web-2026-12-29 --directory private-runs/catalogue-report
```

Open `private-runs/catalogue-report/index.html` directly. The portable report works offline and exports measurements, a study record and custom weights. In a checkout, [docs/lab.html](../../docs/lab.html) exposes the same historical comparison and an interactive command builder. The original study contains seven blocks from one Mac, 49 matched observations and 21 pairwise contrasts. Lukas contributes to Krate. Automated conformance checks cannot establish independent review.

For an independently retained, public `study.json`, add `--published /path/to/study.json` to verify the historical block scores, category averages, and all 168 original interval and difference records. The original 0.7.0 replay preserves its zero floor. `--curve 0.8.0` reproduces the intermediate bounded scale. `--curve 0.9.0` re-evaluates those same inputs with the current unbounded logarithm. None of these modes creates a new measurement.

## Inspect projects without executing them

```sh
./index describe
./index generate private-runs/inspect --framework astro --workload data --scale large
./index queue --framework krate vite-react --devices mac-arm64/chromium --networks local --out private-runs/jobs.json
```

Projects include generated framework components, deterministic models, HTML, CSS and the exact package manifests and lockfiles. The JSON queue goes to the selected path and its canonical SHA-256 goes to stderr. Use a new path for each run. Keep study folders outside the repository or under its ignored `private-runs/` directory. Keep independent copies of plan pins and all session receipts. A digest kept only beside its own inputs cannot establish provenance.

## Collect a study

Use an isolated machine and a fresh directory. A build runs third-party compilers and a live study runs the resulting code. Review the pinned [package manifests](../../suites/web/pins) first. Collection needs Node and npm, the pinned Python packages and the selected Playwright browser. The development configuration used Node 26.15.1, npm 12.2.3, Python 3.14.11, psutil 7.2.2 and Playwright 1.66.1. Record the actual versions used for any comparison.

```sh
python3 -m venv private-runs/lab-env
. private-runs/lab-env/bin/activate
python3 -m pip install -r tools/requirements.txt
python3 -m playwright install chromium firefox webkit
./index calibrate --engine chromium --network local --execute --out private-runs/instruments.json
```

Use the environment's Python executable on Windows. Edge requires the installed browser. Offline verification works without these dependencies. Read the `checks.issues` array even when calibration returns successfully. The command records failures for diagnosis. Correct the conditions before starting a pilot. Keep the machine on AC power, with an active stable display, a known power mode and no concurrent load. Never run two copies of the same WebKit build on macOS. Measurement does not change the display, energy settings or process priority.

```sh
./index benchmark private-runs/trial --framework krate vite-react --workload commerce \
  --scale small --track standard --network mobile --mode smoke --install --execute \
  --out private-runs/trial-pins.json
```

`--install` uses the committed locks with `npm ci --ignore-scripts`. For an isolated preinstalled build use `--dependencies DIRECTORY` instead. That directory needs a subdirectory for each framework ID and `tracer`, each with `node_modules` installed from its matching package and lockfile. The collector checks dependency versions and lock entries, including optional packages. Only use a trusted cache. Lock metadata cannot certify the contents of an independently supplied installation.

Every smoke run is unranked. With two or more frameworks it exercises a full balanced order cycle, one cold and repeat visit per turn, a short scroll trace and two rounds of sustained activity. A large dynamic run still issues 1,000 real client requests per turn. A workspace smoke trace does **not** run for two hours. Inspect a run using the two digests in its pin file.

```sh
./index verify private-runs/trial --pin "$PLAN" --receipts "$RECEIPT"
./index report private-runs/trial --pin "$PLAN" --receipts "$RECEIPT" \
  --directory private-runs/trial-report
```

### Test implementations across browsers

A single-framework smoke command runs one unranked diagnostic. It prints a `sha256` for `verify-apps`. The independent oracle still checks content, accessibility and behaviour, and the report explicitly marks the absence of a peer for visual comparison. Pilots, registered comparisons and campaigns require at least two entrants.

```sh
./index benchmark private-runs/astro-quick --framework astro --workload dashboard --install --execute
./index check-apps private-runs/notebook --framework krate vite-react --workloads workspace \
  --scales medium --tracks standard --engines chromium --full --install --execute \
  --out private-runs/notebook-pin.json
```

The `--full` flag uses five fresh visits with repeat navigation, the full scroll test and all sustained rounds once per selected implementation and browser. This is still a functional and instrumentation check. It has no calibrated session, balanced blocks or score. The medium notebook example takes at least 60 minutes. Large takes 120 minutes for **each** framework, browser and track. `--probe` uses one visit and two rounds. In either mode `--seed` controls the timed sequence while the separate conformance challenge stays hidden until after the build. `--network` selects a profile for timed traces on Chromium or Edge. Other local engines require loopback.

```sh
./index check-apps private-runs/checks --framework astro krate vite-react \
  --workloads commerce dashboard --scales small --tracks standard optimized \
  --engines chromium firefox webkit --probe --install --execute --out private-runs/checks-pin.json
./index verify-apps --run private-runs/checks "$CHECKS_SHA" --directory private-runs/checks-report
```

Use the `sha256` property from the first command. Omit `--probe` for conformance alone. Repeat `--run DIRECTORY SHA` for disjoint grids from the same frozen method and releases. For the full coverage grid omit `--framework` and `--workloads`, select all three scales and include both tracks. This builds 252 projects and performs 756 checks with three browsers. Split large runs by workload and scale to keep each group comparable. The portable report retains every image by hash and identifies timing warnings separately from functional checks. Add `--package private-runs/checks.zip` to `verify-apps` to export those exact groups and their raw traces. The returned `package_sha256` identifies the archive. Use `verify-package private-runs/checks.zip --pin "$ZIP" --directory private-runs/rechecked` to re-run every check and recreate the report offline.

### From pilot to matched study

```sh
./index benchmark private-runs/pilot --framework krate astro vite-react \
  --workload dashboard --mode pilot --seed 421 --install --execute --out private-runs/pilot-pins.json
./index verify private-runs/pilot --pin "$PILOT_PLAN" --receipts "$PILOT_RECEIPT"
./index prepare private-runs/study --framework krate astro vite-react \
  --workload dashboard --mode study --seed 422 --precision 2 --pilot private-runs/pilot \
  --pilot-pin "$PILOT_PLAN" --pilot-receipt "$PILOT_RECEIPT" --install --execute \
  --out private-runs/study-pin.json
./index collect private-runs/study --pin "$PLAN" --execute --out private-runs/session-1.json
```

Use the `pin` and `receipt` from the pilot, then the new `pin` returned by `prepare`. Run `collect` once per planned session with a new output file, on separate UTC dates. Leave the entire tree and the original builds intact. A new session can start only on a date after the previous one finished. Budget time using the schedule. A large workspace turn alone includes 120 minutes of sustained use. The schedule multiplies that duration by the number of entrants, blocks and sessions.

The collector checks machine identity, the independent pilot, the generated sources, release inventories, challenge and schedule before timing. It warms every application, then executes complete matched blocks. A failed, interrupted or partial session remains in place. Keep the evidence and register a new complete study under a new path. Never replace just a slow turn, reuse a failed pilot, remove an outlier after inspecting the result or overwrite a receipt.

```sh
./index audit private-runs/study --pin "$PLAN" --receipts "$R1" "$R2" "$R3"
./index compare krate vite-react --study private-runs/study --workload dashboard \
  --pin "$PLAN" --receipts "$R1" "$R2" "$R3" --preset responsive
./index report private-runs/study --pin "$PLAN" --receipts "$R1" "$R2" "$R3" \
  --directory private-runs/study-report
```

Pass every session digest in schedule order. `verify` checks integrity and recomputes qualification. `audit` also returns calibration and inference details. `reproduce` recalculates from the saved raw evidence without executing any entrant. A fresh collection is a separate experiment. If scores differ, compare protocol and lock digests, browsers and graphics backends, device and operating system, network, calibration, session dates, schedule and uncertainty before attributing the change to a release.

## What the suite compares

The [versioned contract](../../suites/web/protocol.json) is authoritative. Both tracks use the same functional requirements. **Standard** uses production defaults with a common interaction model and no entrant-specific tuning. **Optimized** allows up to 120 minutes of documented tuning per implementation before registration. Both use framework components, native event dispatch and reactive updates. The optimized projects precompute immutable derived data, index lookups or skip unrelated row updates where applicable. The ceiling is a review rule. The software cannot certify human time spent.

| Workload | Small | Medium | Large | Share |
| --- | ---: | ---: | ---: | ---: |
| Documentation | 10 articles | 1,000 | 10,000 | 15% |
| Commerce | 100 products | 1,000 | 10,000 | 20% |
| Dashboard | 10 widgets | 50 | 200 | 20% |
| Data grid | 1,000 rows | 10,000 | 100,000 | 15% |
| Dynamic feed | 10 simultaneous requests | 100 | 1,000 | 15% |
| Notebook | 5 minutes | 30 | 120 | 15% |

The generated apps cover filtering and bookmarking, a multi-item cart and checkout, chart updates, sorting and paging, personalized server rendering, and editing, saving and undo. Large data sets are paged. The number of rows describes the input. The DOM contains the current page. The static corpus includes the deep-link documents in the deployment charge. Deep links use shared generated HTML. Client navigation and the home view run in the entrant's application. The server test preconnects loopback clients in batches and releases their requests together, independent of browser network shaping. It checks every user ID, body hash and completion. Streaming diagnostics include first byte, remaining delivery time and HTTP chunk counts. Chunk boundaries alone cannot establish when meaningful content was painted.

### Independent equivalence checks

The Python [oracle](conformance.py) computes expected states without calling the app model. Builds complete before the held-out seed is drawn. Replay checks public and held-out actions, all expected visible rows, accessible structure, keyboard input, history and reload, data integrity, invalid input, narrow layouts, request inventory and recovery from a controlled stylesheet failure. The commerce challenge changes product IDs and quantities. Both implementation tracks in a joint check receive the same seed. A held-out sequence tests generalization within the fixture. It cannot establish full accessibility compliance or resistance to every form of benchmark-specific tuning.

Each browser group has initial, changed and narrow screenshots. Every distinct image pair for each state must have matching dimensions, PNG colour format, metadata and alpha. Up to 100 pixels per million, capped at 64 per image, may differ by at most one level per 8-bit RGB channel. This handles integer rounding along antialiased edges. [Visual verification](visual.py) compares decoded pixels and preserves the exact SHA-256 for each original file. Any alteration to a retained file invalidates its existing receipt.

### Timed boundaries and diagnostics

- The driver launches a fresh browser for each of five visits per full turn. A fresh profile isolates the browser cache. The operating system file cache can stay warm. Each visit includes a cold load, six trusted pointer interactions and a repeat navigation. The final visit adds 120 scroll frames and a sustained activity window in one document. The notebook performs one six-action round every five seconds. Other workloads use five rounds.
- [The in-page probe](probe.js) records pointer timestamp and dispatch, click entry and end of event propagation, DOM revision, a rendering opportunity followed by a posted task, then a distinct frame with the expected state. These are presentation and settling proxies. They cannot establish physical input-to-photon time or completion of unrelated background work. Event Timing, long tasks, long animation frames, first contentful paint and largest contentful paint depend on browser support and censoring.
- The browser process tree includes workers. The server and the controller have separate boundaries. macOS WebKit includes attributable XPC services belonging to the launched distribution. CPU and simultaneous process RSS are sampled at a 10 ms target through cold load, actions and reload. RSS can double count shared pages. Short-lived processes may fall between samples. The idle windows each require ten fresh, timestamped readings. The sustained sampler keeps a bounded buffer and the webpage releases its action records after each round. Storage counters and Linux whole-package energy deltas are optional diagnostics.
- Browser Resource Timing covers the cold document and application requests completed through the first journey. The byte count uses browser-reported transfer sizes. These can differ by browser and cache policy. Production size uses a file manifest, including the runtime dependencies of a self-contained SSR deployment. Source maps and build caches are excluded. Browser and server CPU, RSS, frame gaps, loading and delivery retain separate raw evidence.

### Calibration and rejection

[Calibration](calibration.py) tests an empty reference, six pairs of instant and delayed interactions, 500 DOM insertions per trial with instrumentation off/on/on/off, a 100 ms CPU loop, three touched and retained 16 MiB allocations, known upload and download payloads, and a 75 ms frame stall. It checks both the extra commit delay and the change in the visible proxy. Idle monitoring precedes every session. Continuous monitoring covers each timed turn.

The registered rules include a 25% idle CPU ceiling, at least 2 GiB available memory and storage, stable AC power with power saving off, known thermal status without serious pressure, and a 60 Hz reference within 2.5 ms. Blank-page controls bracket visits and the soak. The sampler's 95th percentile interval may reach 25 ms and a single gap may reach 100 ms. Additional checks bound sampler work, observer overhead, concurrent dispatch spread, calibration accuracy and environment gaps. A pilot tightens the allowed idle, readiness and display ranges on that machine. `--mode smoke` exposes problems even on unqualified hosts. A failed calibration or missing required telemetry prevents a qualified comparison.

### Scores and uncertainty

For a lower-is-better cost `x`, reference `r` and registered offset `s` the score is

```text
100 + 25 × log2((r + s) / (x + s))
```

There is no clip, ceiling or floor. The reference earns 100 and halving an adjusted cost adds 25. Zero-capable retained MiB, missed frame percentage and slowdown percentage use an offset of one in their own units. The other inputs must be positive. Metric scores are averaged within each category. The Index is the weighted mean of category scores. Each matched turn is scored first. Raw metrics, medians and means are reported separately.

| Category | Weight | Scored inputs |
| --- | ---: | --- |
| Responsiveness | 20% | 95th percentile input to presentation proxy |
| Loading | 15% | Median cold and repeat readiness, plus server response p95 for dynamic |
| Memory | 15% | Median RSS, peak RSS, retained RSS growth, plus peak server RSS for dynamic |
| CPU | 15% | Median CPU time per visit including actions and reload, plus server CPU per request for dynamic |
| Rendering | 10% | Active frame interval p95 and missed deadlines |
| Delivery | 10% | Cold transfer through the first journey |
| Sustained | 10% | Positive slowdown from the first to last fifth of rounds |
| Deployment | 5% | Required production KiB |

The independent pilot uses at least six matched blocks, rounded up to a complete Williams cycle. Planning uses the largest paired standard deviation and a Bonferroni-adjusted normal quantile for a target half-width, then rounds up to a balanced cycle. A single-day pilot cannot estimate variation across days. The target guides sample planning and does not guarantee the interval achieved. Each study uses at least three separately dated sessions. Use `--sessions 7` on `prepare`, `benchmark` or `stage-device` in study mode to plan seven independent days. The allowed range is 3 to 30. The session count and all orders are frozen before collection. Choose the number based on expected day-to-day variation and resources. Extra blocks within a day cannot replace additional days. Positions and ordered neighbours balance over each complete cycle. Cooldowns are five seconds before the first turn of each block and two seconds between other turns.

Sample standard deviations use the exact sample variance of the recorded inputs rounded to binary64 before taking the square root. This fixes the rounding order across Python versions. Analysis resamples whole paired sessions 4,000 times. The single-session historical study can resample only matched blocks. Clicks never become independent replicates. The middle 95% of pair resamples is a diagnostic. A bootstrap alone can give falsely narrow intervals with very few independent observations. Individual score intervals include both the percentile endpoints and the two-sided 95% Student t interval. For each pair, start with the 95th percentile of the largest absolute centered error over all pairs in a draw. Widen that half-width to at least the paired standard error times the two-sided Student t critical value with `n − 1` degrees of freedom and Bonferroni level `0.05 / pairs`. Categories use a separate family across all categories and pairs, taking the larger of the maximum standardized bootstrap error quantile and the corresponding adjusted t critical value. The interactive weights reuse the same rule. Historical publication intervals are preserved separately.

The t calculation assumes independent units with approximately normal differences. Few days, extreme skew, dependent observations and unrepresentative hardware can still mislead. The bands are estimates conditional on the design. The [simulated coverage check](../../tests/test_lab_analysis.py) enumerates all 27 possible resamples for each of 50,000 three-day experiments with a known zero mean and normally distributed paired differences. It tests this specific case. It cannot validate a different distribution.

A simultaneous band wholly inside ±2 points supports a practical tie. A band wholly beyond either side establishes a direction. Other comparisons remain unresolved. Rank bounds count only demonstrated pairwise wins and losses. Fraction first in draws describes stability within these data. Small samples and hardware selection can materially limit generalization.

Use `--preset balanced`, `responsive`, `low-end`, `mobile`, `memory`, `network` or `server` for the new suite. A custom `--weights weights.json` must contain every category exactly once and nonnegative weights totaling 100. The explorer normalizes sliders and reuses the paired draws for the selected weights. Leave-one-category-out and preset reversals are exploratory. Choosing weights after viewing results gives no new confirmatory comparison.

## Validate weighting assumptions

Use a JSON array of study references for `validate-pilots` and `history`. Each reference uses the path to an intact study directory and the independently saved digests. Paths are resolved from the working directory. The example values below are placeholders.

```json
[
  {"study":"private-runs/pilot-a","pin":"PLAN_A","receipts":["RECEIPT_A"]},
  {"study":"private-runs/pilot-b","pin":"PLAN_B","receipts":["RECEIPT_B"]}
]
```

```sh
./index validate-pilots private-runs/pilots.json --directory private-runs/correlations \
  --out private-runs/validation.json
```

Provide two or more independent qualified pilots with at least three entrants each. The report computes Spearman correlations between entrant means within each pilot, then summarizes coefficients across pilots with equal weight. It does the same separately for scored categories. Constant inputs have no correlation estimate. A repeated absolute median of at least 0.80 with at least 80% sign agreement prompts inspection. Clicks, unlike units and differently sized workloads are never pooled to create a large apparent sample. Inspect the sample sizes, omitted workloads and sensitivity of every ordering. Strong associations warrant investigation on further independent applications. Any decision to change weights requires a new version and fresh qualification.

## Run a release campaign

```sh
./index queue --out private-runs/all-jobs.json
./index queue --previous private-runs/all-jobs.json --out private-runs/next-release.json
./index queue --framework krate astro vite-react --tracks standard optimized \
  --devices mac-arm64/chromium --networks local --scales small --out private-runs/selected.json
```

A queue records exact releases, the collection and aggregation code identities, changed versions and lockfiles, and the full product of the selected conditions. Save its canonical digest separately. For a release update review the changed manifests and locks, run the production checks, generate a fresh queue with `--previous` and retest the entire control cohort. A method change starts a new series. Planning runs locally and never installs a scheduled service, fetches releases or publishes a result.

The full design has 19 device and browser pairs, four network conditions, three scales, six workloads and two tracks, for 2,736 jobs. The supported combinations are listed in [protocol.json](../../suites/web/protocol.json). These are scheduled targets. Real coverage comes only from verified returns.

| Network | Download | Upload | Round trip |
| --- | ---: | ---: | ---: |
| Local | Loopback | Loopback | Unshaped |
| Broadband | 100 Mbps | 20 Mbps | 20 ms |
| Mobile | 20 Mbps | 5 Mbps | 60 ms |
| Constrained | 5 Mbps | 1 Mbps | 150 ms |

Local Chromium-based collection uses browser network shaping, calibrated against actual requests. Playwright WebKit and Firefox run locally on loopback only. Shaped WebKit or Firefox, Windows qualification, actual Safari, iPhones and Android phones use the external evidence path. A mobile *network* on a desktop remains a desktop measurement.

### Schedule and reconcile

```sh
./index next private-runs/selected.json --pin "$QUEUE" --device mac-arm64 --runs private-runs/attempt-1
./index next private-runs/selected.json --pin "$QUEUE" --device mac-arm64 --runs private-runs/attempt-1 \
  --progress private-runs/mac-progress.json --out private-runs/next.json
```

`next` plans one action at a time for the selected device. It prints an argument list without launching anything. Inspect the arguments before running them. Add `--dependencies PATH` to plan against a reviewed local cache. The default plan proposes the locked install. A new local cell starts with `prepare` for its pilot. A physical device starts with `stage-device` and requires the external handoff below. Keep plan pins and receipts outside the run tree. After freezing a plan, add its reference to a private JSON file with one entry per active or completed cell on this device. A newly prepared plan has an empty receipt list.

```json
{
  "standard.dashboard.small.local.mac-arm64.chromium": {
    "study": "private-runs/attempt-1/standard.dashboard.small.local.mac-arm64.chromium/pilot",
    "pin": "REPLACE_WITH_PLAN_SHA256",
    "receipts": []
  }
}
```

Append each independently saved receipt in order and run `next` again. A qualifying pilot unlocks a separate study plan. Replace its progress entry with the new study reference after freezing that plan. Preserve both evidence trees. The planner prioritizes ready sessions, records the earliest eligible UTC date for other sessions, and replays completed evidence. The `returns` object contains completed study references for `combine`. A missing receipt, interrupted session or changed file blocks progress. Retain the failure and register the entire replacement attempt under a fresh path.

Use the exact queue key and framework order printed by `queue`. Add `--job QUEUE PIN CELL` to a local `prepare` or `benchmark` command, for example `--job private-runs/selected.json "$QUEUE" standard.dashboard.small.local.mac-arm64.chromium`. Use the study and pilot steps above for each runnable cell. An unrunnable entry must retain its declared exclusion. A short check cannot fill a campaign cell.

For `--returns`, supply a JSON object keyed by cell name. Each value has the same `study`, `pin` and ordered `receipts` fields as a study reference. An empty object shows the entire outstanding workload. To inspect history, supply an array of qualified study references across releases.

```sh
./index combine private-runs/selected.json --pin "$QUEUE" --returns private-runs/returns.json \
  --directory private-runs/coverage --out private-runs/combined.json
./index history private-runs/releases.json --directory private-runs/trends \
  --out private-runs/history.json
```

The JSON selection defaults to the Standard overall comparison. Set `--track optimized` or `--workload content` for a different view. The HTML report includes all planned views. Every return is rechecked against its job, hardware, software and timestamps. Each device slot represents one machine. Use separate campaigns for distinct machines of the same class. Concurrent sessions on a device are rejected across both implementation tracks.

Weighting starts with the workload share, then divides equally by registered operating system, device within that system, browser within that device, scale and network. The report shows the selected scope and every missing cell. A workload comparison requires its entire selection. An overall comparison requires all six workloads, complete registered coverage and at least two entrants in common. Unsupported entrants retain their valid workload results without receiving an invented zero. Standard and Optimized always have separate comparisons. The point estimates by condition hold relative weights fixed within that condition.

The combined calculation resamples shared machine-days, preserving covariance between sessions run on the same host and day. Centering within cells keeps the design shares fixed when measurement dates differ. For the t calculation, each cell contributes its centered values times its weight divided by `sqrt(n × (n − 1))`. Sum these contributions on each shared machine-day before squaring, then take the square root of the total sum of squares for the clustered standard error. Use the smallest session count in the contrast minus one for the degrees of freedom. This is an approximation for sparse or unbalanced designs.

A release series requires matching methodology, environment, instrument, configuration, cohort, tuning and block count. Adjacent releases reuse the same machine-day draws across observed changes. Changes and differences relative to unchanged controls share one simultaneous family with the same t calculation. Unchanged builds expose drift. If unchanged controls exist, the report also subtracts their mean change. An alert requires the entire simultaneous band for a changed release or input to fall below −2 points. Neither a change nor an alert establishes what caused it.

### External device evidence

```sh
./index stage-device private-runs/device --job private-runs/all-jobs.json "$FULL_QUEUE" \
  standard.dashboard.small.local.ios-current.safari --mode smoke --seed 421 --install --execute \
  --out private-runs/ticket-pin.json
./index freeze-device private-runs/device --ticket "$TICKET" --out private-runs/device-pin.json
./index seal-device private-runs/device --pin "$PLAN" --session 1 --start "$UTC_START" \
  --stop "$UTC_STOP" --out private-runs/device-receipt.json
```

These are three separate handoffs to an external collector. The CLI neither drives a phone nor substitutes desktop emulation. A device operator supplies a reviewed native acquisition procedure with access to actual browser, system and display counters. No public listener, device credentials or manual score entry are required by Index.

1. `stage-device` builds the releases, writes `ticket.json` and `adapter-template.json`, then reveals the challenge. Keep the ticket digest independently. Copy the template to `adapter.json` and fill every field with actual evidence, including model, operator, procedure, runner SHA-256, acquisition methods, browser and OS builds, graphics, viewport and network procedure. Provide power readings with the session. Keep the queue binding intact. Native Safari and mobile browsers require a real device at its registered native viewport.
2. Acquire the untimed oracle checks for each build. Put the independent `checks.json` and original `initial.png`, `changed.png`, `narrow.png` in `conformance/ID/`. The [checker](conformance.py) defines the expected views, challenge, network inventory and retry record. `freeze-device` verifies these and the release manifests, then writes the plan. Preserve its digest before timing.
3. For each session, put `calibration.json`, `warmup.json` and one `BBBB-PP.json` per scheduled block and position inside `session-N/evidence/`. A slot contains `session`, `block`, `position`, `tool` and `record`. Use [calibration](calibration.py), [measurement](measurement.py) and [study replay](study.py) as the raw format contract. The record needs UTC start and stop, environment samples, fresh visits with control frames, browser timelines, resource inventory, counters and actions, the scroll and sustained traces, closing controls and the server burst for dynamic jobs. Never fill unavailable counters with desktop proxies.
4. Seal each complete session with the recorded UTC timestamps, then run `verify` using all receipts. A seal alone does not imply qualification. Any external study needs its own pilot from the same instrument and machine. An adapter declaration is a claim that reviewers must check against the physical device and acquisition procedure.

## Reproduce and review

```sh
./index package web-2026-12-29 --out private-runs/catalogue.zip
./index package private-runs/study --pin "$PLAN" --receipts "$R1" "$R2" "$R3" \
  --out private-runs/reproduction.zip
./index verify-package private-runs/reproduction.zip --pin "$ZIP"
./index report private-runs/study --pin "$PLAN" --receipts "$R1" "$R2" "$R3" \
  --package private-runs/reproduction.zip "$ZIP" --directory private-runs/replay-report
```

Record the returned ZIP SHA-256 outside the evidence tree. Use a matching trusted checkout to verify the original ZIP before unpacking anything. The verifier checks the archive hash, paths, exact file inventory, replay sources, every checksum, raw evidence and recalculated output without executing code from the archive. Follow the package README for offline reproduction. A complete archive includes the frozen collector, protocol, implementations and locks, screen evidence, file inventories, calibration, raw turns, embedded pilot where applicable and results. Dependencies and built executables are excluded. Inspect all evidence for private information before any release. The included scanner cannot certify anonymity.

The historical package defaults to the checked-in block observations. For the original archived seven-build experiment only, `--archive DIRECTORY` adds allowlisted historical sources, fixtures and de-identified numerical trace data. The historical export must match the fixed inventory digest and every re-derived measurement. Keep the original archive private. Passing `--package ZIP SHA` to `report` makes the verified ZIP downloadable. Up to 16 MiB is embedded in the HTML. For larger archives keep the generated sibling ZIP with the page. A local file alone grants no public status.

### Decision history and conflicts

```sh
./index review private-runs/study --pin "$PLAN" --receipts "$R1" "$R2" "$R3" \
  --package private-runs/reproduction.zip "$ZIP" --out private-runs/reviews.json
./index review private-runs/study --pin "$PLAN" --receipts "$R1" "$R2" "$R3" \
  --package private-runs/reproduction.zip "$ZIP" --ledger private-runs/reviews.json \
  --draft-reviewer "$HANDLE" --out private-runs/pending.json
```

1. Before collection, record the published protocol, full plan digest and timestamp in a durable public preregistration. The offline ledger takes its `at`, `url`, `contract` and `plan`. The timestamp must fall between plan creation and the first session. The collector never posts anything.
2. After collecting and packaging the study, generate the template with the first command. Record the operator, all implementation maintainers, conflicts and package location. The known Krate conflict includes `lksslbh`. Fill in each source hash, tuning minutes, explanation of changes and implementation review link. Retain every failed or interrupted attempt. The `attempts` array records earlier plan digests, reasons and evidence links. Explain any earlier failure before a plan existed in the registration or review record.
3. Use the second command to prepare a pending decision, with every check initially false. Each independent reviewer must inspect the actual evidence, controls, implementation parity, equal tuning budget, prior failures, conflicts, scoring, reproducibility and redaction. Append their dated decision and distinct public evidence URL to `decisions`. The target binds the disclosures and each decision links to the preceding decision digest. Unresolved findings prevent promotion. Keep prior decisions and evidence available when correcting a study.
4. Re-run the second command without `--draft-reviewer` and `--out` to validate the ledger. Add `--ledger` to `report` with the verified package to show its recorded status. Review, correction and registration URLs must identify public records in the Index GitHub repository. Check their actual content and authors independently. Local validation checks the form and consistency of these claims. It cannot authenticate identities, prove the absence of omissions or verify hosting.
5. For a replica use a study reference with an additional `"package":["PATH","SHA"]` and pass it as `--replica FILE`. The ledger's `replication` object records its independent operator, summary digest, package digest and public URL. The replica needs a fresh pilot, seed, challenge and receipts with matching conditions and sources. For every pair, the envelope of differences between simultaneous comparison bands must lie inside ±2 points. Matching winner names are insufficient.

| Recorded stage | Required evidence |
| --- | --- |
| Experimental | Default for an unreviewed result |
| Reproducible | Qualified study, verified matching package and recorded public package location with disclosed participants |
| Reviewed | Independent approval including documented registration, source and tuning review |
| Replicated | Independent matching study and package under the equivalence rule |
| Verified | All preceding gates and two independent approvals |

Neither the operator, the implementation maintainers nor a disclosed contributor can be an independent reviewer. The replication operator must also be independent of those reviewers. A correction requires complete recalculation, a fresh package and review history. Record the old package digest as `superseded`, a `reason` and a public `url` in `corrections`. Keep the old result and its exact protocol available.

## Maintenance and tests

```sh
python3 -B tools/build.py
python3 -B tools/build.py --check
python3 -B -m unittest discover -s tests
npm --prefix site run check
node tests/lab.cjs
node tests/overview.cjs
```

The Python suite uses synthetic fixtures inside disposable test directories and recalculates the real historical catalogue separately. Browser tests need the Playwright Node package and selected browser. Use `WA_BROWSER=firefox` or `WA_BROWSER=webkit` to change engines. Pass `INDEX_REPORT` to `tests/overview.cjs` to include a local implementation report. For `tests/lab.cjs`, use `INDEX_REPORT` with an exported historical page, or add `INDEX_SMOKE=1` for a short check. `INDEX_ZIP` verifies the exact bytes of a reproduction download. Test reports and incomplete studies stay private.
