# Benchmark tools

[Study method](references/methodology.md) · [Driver contract](drivers/README.md) · [Workload registry](references/profiles.json) · [Metric definitions](https://lksslbh.github.io/index/?page=metrics)

The [framework benchmark lab](lab/README.md) uses `./index`, `python3 -B -m tools.lab` or `python3 tools/scripts/index.py lab`. It has its own six-application web protocol, browser collection, qualification and reproduction commands. Only the commands with `--execute` may launch an implementation. The optional `--install` flag installs the pinned project dependencies.

The sheet tools below use Web Analysis 0.9.0 and compare one workload at a time. Those drivers use separately prepared installations. Only their `collect` command runs an implementation. Its required `--execute` flag, separate source path and independently saved plan digest distinguish execution from preparation.

## Inspect without measuring

Use Python 3.10 or later from the repository root. These commands need only the standard library and write nothing to the study.

```sh
python3 tools/scripts/index.py --help
python3 tools/scripts/index.py describe web
```

Choose `web`, `tooling`, `server`, `engine`, `runtime` or `native`. The descriptor prints the checks, their procedures, accepted sample series, score inputs, units, blank adapter and optional diagnostics. For `catalog` it prints a wider set of unscored fields. A listing carries no assumption about whether a candidate can complete a workload.

## Coordinate separate machines

Use `python3 -B -m tools.campaign` from the repository root with the same Python version and checkout on every machine. This offline coordinator prepares jobs and verifies returned directories. Only the explicit import command updates the reviewed source files. The coordinator never launches workloads or transfers files.

1. Initialise a **new** private directory per workload and date. This example creates twelve blank web plans. Other scored workloads have four.

   ```sh
   mkdir -p private-runs/study/frozen
   python3 -B -m tools.campaign init web private-runs/study/source --ids astro next-js
   ```

2. Give each host the drafts for its job names. Fill the ordinary study fields described below. Keep the job ID and OS/architecture as generated. Pin the exact machine in `scope.hardware` and the web engine version in `matrix.browser_version`. Use identical workload, acceptance rules, snapshot timestamp, entrant versions, configurations, toolchains, seed, collection mode, scale, fixture and protocol. Record platform binaries and harnesses separately. Each OS/architecture slot uses one machine across its browsers. Repeat counts can vary between jobs and must satisfy the balanced design. For a known unsupported tool, remove it from that job’s entrant list before freezing, enter its ID and reason in the `matrix.unsupported` object and rebalance the block count. Each job still needs two entrants. Each tool must be planned on at least one machine.
3. Freeze each draft with the existing study CLI. Keep each job pin separately. Arrange the frozen directories directly beneath `frozen/`, each named for its generated job ID. Before collecting any observations, review the plans, check each pin and lock the whole schedule. Store the printed campaign digest independently.

   ```sh
   python3 -B tools/scripts/index.py freeze private-runs/study/source/mac-arm64-gecko/draft.json private-runs/study/frozen/mac-arm64-gecko
   # Repeat for every other scheduled job before locking.
   python3 -B -m tools.campaign lock web private-runs/study/frozen private-runs/study/manifest.json
   ```

4. Use separate copies of the frozen plans on their designated machines. Web campaigns default to manual evidence because the built-in web driver only supports Chromium. WebKit and Gecko require external instrumentation and an equivalent measurement boundary. Leave a job unmeasured if equivalence cannot be established. Never substitute another browser. The campaign cannot attest physical hardware, timing accuracy or correct execution from file hashes.
5. After an authorised study, validate each host directory with its original job pin. Transfer the entire directory under its exact job ID into a separate `returned/` folder. Record the printed job ID and digest through an independent channel in a JSON object mapping each ID to its digest. Keep this receipts file outside the returns folder.

   ```sh
   python3 -B -m tools.campaign receipt "$JOB_DIRECTORY" --pin "$JOB_PIN"
   python3 -B -m tools.campaign review private-runs/study/returned private-runs/study/manifest.json private-runs/study/receipts.json private-runs/study/review.json --pin "$CAMPAIGN_PIN"
   ```

6. Review checks the campaign digest and schedule, validates each trace and its evidence, then recomputes scores and paired intervals from observations. The output is a **private** report. By default every return is required. With `--partial`, omit absent jobs from both the folder and receipts file. Their cells remain untested. Inconsistent, tampered or incomplete submitted evidence is always rejected. Preserve it separately for investigation. Never merge a report directly into reviewed data.

## Import an approved campaign

The review command prints a digest of the private report. Keep it with the independent review decision. Verify the workload, versions, machine names, configurations, instrument boundaries and any unsupported entries. Check all retained labels for private details. A digest checks consistency. Human review establishes whether the measurements are trustworthy.

Once approved, use the original frozen checkout and the independently retained campaign and report digests. Supply the reviewer name and an approved HTTPS evidence URL in the `lksslbh/index` repository.

```sh
python3 -B -m tools.campaign import \
  private-runs/study/returned private-runs/study/manifest.json \
  private-runs/study/receipts.json private-runs/study/review.json \
  --pin "$CAMPAIGN_PIN" --review-pin "$REVIEW_PIN" \
  --reviewer "$REVIEWER" --evidence "$PUBLIC_EVIDENCE_URL"
python3 -B tools/build.py
python3 -B tools/build.py --check
```

Import verifies the original returns, recomputes the full report and compares it with the approved digest. It rejects partial campaigns, altered evidence, unknown entrants, conflicting dates and duplicate plans. It validates the proposed dataset before updating [dated metadata](../data/campaigns/) and [workload results](../data/results/). The importer records supported block measurements and required failures, plus preregistered unsupported statuses. Raw samples, receipts, private manifests, free-text exclusion reasons and private report scores remain outside these files.

The build derives the browser files locally. None of these commands pushes changes or deploys the site. The private sample generator uses its own guarded output directory and requires no approval or import.

## Prepare a future study

Keep the source folder, immutable run and reporting directory separate. Use disposable, isolated source copies. Keep private material outside the checkout or inside ignored `private-runs/`. Start with two or more distinct project IDs. Select compatible candidates for the same task, scale and delivery mode.

```sh
mkdir -p ../study/source
python3 tools/scripts/index.py init web ../study/source/draft.json \
  --ids krate astro --harness ../study/source/harness.json
```

This creates blank configuration forms only. Fill every field. Use the same Python environment throughout. Driver mode needs the [pinned packages](requirements.txt). Browser jobs also need the matching Chromium installation. Set up the environment before registering the study.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r tools/requirements.txt
python -m playwright install chromium
```

1. In the draft, register an exact version, toolchain and lowercase `artifact_sha256` for each implementation. For a directory use a canonical, complete file manifest as the artifact. Record the actual dependency graph, build options and all shared prerequisites.
2. Complete `scope` using the [fairness rules](references/methodology.md). Use `YYYY-MM-DDTHH:MM:SSZ` for `snapshot_utc`. Set the workload size, seed and repetitions in advance. Blocks must be at least six and a multiple of the entrant count.
3. Supply nonempty files for `inputs.fixture`, `inputs.harness` and `inputs.protocol`. Paths are relative to the draft. Include the exact task definition, workload inputs, acceptance cases, feature constraints, clocks, power configuration and exclusions. List the referenced materials in the harness manifest too.
4. Fill in the [harness](drivers/README.md). The built-in drivers operate on real prepared implementations. Supply the local commands, controls and independent verifier. Record the power mode (for example, plugged in) in the study scope. No energy meter is needed. For data recorded by an external lab, choose `manual` mode in the draft and use the lab’s complete harness manifest as the input.
5. Review every command and file. A driver runs with the invoking user’s privileges. Use a clean test account with no credentials and a fixed environment. Isolate the network and test directories. Never execute an untrusted submission.

```sh
python3 tools/scripts/index.py preflight ../study/source/draft.json
python3 tools/scripts/index.py freeze ../study/source/draft.json ../study/run
```

Preflight checks the structure and hashes. It never invokes an adapter. Freeze creates `plan.json` with the exact rotation order and `observations.json` with blank slots. Save the printed SHA-256 independently, together with the revision, software environment and registration time. Use that recorded value as `$PIN` below. A changed digest invalidates the frozen plan. Do not calculate a replacement digest from an edited plan.

## Execute only after authorisation

The next command actually runs the frozen workload. `--blocks 1` pauses after one complete block. Omit it for the full study. Do not use a short block to choose an entrant, change a protocol or discard an unfavourable result.

```sh
python3 tools/scripts/index.py collect ../study/run --source ../study/source \
  --plan-sha256 "$PIN" --execute --blocks 1
```

Open `../study/run/progress.html` locally. It refreshes while running and shows the current entrant, phase and verified slot count. Use `--resume` with the same source and pin after a clean pause. Runs are serial to avoid interference. Each slot retains the job, trace, verifier response, logs, evidence manifest and hashes. A timeout, malformed record or changed input interrupts the study. Keep the evidence, investigate the cause and follow the preregistered whole-study retry policy. Do not edit slots or skip a failed entrant.

### Manual evidence

Leave every generated `block`, `position` and `id` unchanged. Place each private record under the run directory. Set its relative filename in `record` and its lowercase SHA-256 in `sha256` for the matching slot. A record has exactly these fields.

| Field | Required content |
| --- | --- |
| `plan_sha256`, `id`, `block`, `position` | The original pin and scheduled slot identity |
| `samples` | Object of raw, ordered numeric arrays as declared in `describe`. Integer counts are exact. A trailing `+` denotes a minimum. Byte readings must be integers. |
| `checks` | Every required and supporting check ID with a real boolean outcome |
| `diagnostics` | Optional hardware fields, keyed by exact `Group.field`. Use an empty object for none. |
| `evidence` | Nonempty map of relative evidence paths to lowercase SHA-256 digests. Include raw traces, acceptance evidence and actual execution boundaries. |

Supply each diagnostic as a measured scalar in the published unit or, where the descriptor lists a recipe, its object of raw inputs. An input labelled `intervals_ms[]` takes an array named `intervals_ms`. Unknown instruments stay absent. A missing primary input blocks scoring. The tool reduces and scores the samples itself.

For an unscored inventory, choose `catalog`, manual mode and zero blocks. Fill the generated fields with `unknown`, `unsupported`, `inapplicable`, `blocked` or `measured`. Only measured cells have values. Unknown cells have a null value and empty evidence. Every other status needs an evidence filename. Catalogue reports have no Index and cannot be exported as rankings.

## Verify and report privately

```sh
python3 tools/scripts/index.py validate ../study/run --plan-sha256 "$PIN"
python3 tools/scripts/index.py score ../study/run --plan-sha256 "$PIN" --out ../study/report
```

Open `report.html` for scores, equal-weight sensitivity, paired intervals, raw distributions by block, check counts, diagnostic filters and study conditions. `report.json` preserves the machine-readable results and evidence digests. Neither file is a public submission. Hashes establish consistency with the supplied record. Independent review is still needed to confirm comparable work, timing and instrument quality.

## Record a configuration

Before freezing the draft, an entrant may include a `configuration` object. Only the optional keys `architecture`, `rendering`, `deployment` and `settings` are accepted. Use short, public descriptions of the configuration actually tested. The exporter adds the frozen toolchain. A change to these fields breaks historical continuity for that tool.

## Stage a reviewed candidate

Supply a public environment description, the named reviewer and a redacted evidence link under `https://github.com/lksslbh/index/`. Export writes a new private review file. It never uploads anything.

```sh
python3 tools/scripts/index.py export ../study/run --plan-sha256 "$PIN" \
  --date "$MEASUREMENT_DATE" --environment "$PUBLIC_ENVIRONMENT" --reviewer "$REVIEWER" \
  --evidence "$PUBLIC_EVIDENCE_URL" --out ../study/candidate.json
```

Use the measurement date in YYYY-MM-DD format. Keep the environment label consistent across comparable dates. The exporter carries over the frozen hardware, OS and architecture, workload mode, scale, toolchains and per-tool configurations. It derives a conditions digest from the controlled scope, collection mode, rules, fixture and protocol. The snapshot timestamp, sponsor, reviewer and exclusions stay outside that digest. Record exclusions and conflicts in the reviewed evidence.

Review all labels for private information before approving a candidate. Append each approved standalone study to the array in `data/results/<workload>/<YYYY-MM-DD>.json` and preserve prior studies. Use the [campaign importer](#import-an-approved-campaign) for coordinated runs. Each study retains its own plan digest, reviewer, block count, evidence link and per-tool block summaries. The builder rejects repeated plan digests and duplicate points for the same tool, date and comparable configuration. Each workload opens the latest supported study. Dates tie-break by plan digest. Older protocols retain evidence and configuration metadata without new scores. Undated legacy records are isolated from trends. Newer, unsupported protocols are rejected.

A trend requires the same workload, protocol revision, environment label, hardware, OS, mode, scale, conditions digest and tool configuration. A product version change by itself is allowed. Missing or failed results do not contribute. The browser compares only within a study for paired intervals. Rebuild and check the static snapshot as described in the [site guide](../README.md).

### Reproduce the single-Mac comparison

Run `python3 -B -m tools.mac_study` from the repository root. The [seven-framework observations](../data/observations/web/2026-12-29-seven.json) contain the measured inputs for 49 turns across seven balanced blocks. Each framework ran once in each position. The builder validates the roster and block coverage, then uses the standard scoring functions to compute the Index and paired intervals. It writes `snapshot.js`, `results/web/`, `study.json` and `measurements.csv` under `private-runs/mac-study/`. Copy these data files into the matching Pages dashboard to refresh it. The command does not deploy anything.

The original collection and scoring used protocol 0.7.0. The builder now applies scoring protocol 0.9.0 to the same measured inputs and preserves the original plan and version in the study file. Every favourable doubling adds 25 points to a reference worth 100, with no floor or ceiling. Avoid comparing scores across versions. The Index is the mean of the block scores, with energy excluded. Each of the 21 pairs has an Index interval and seven descriptive category intervals. The [earlier two-framework observations](../data/observations/web/2026-12-29.json) remain separate. Krate and Next.js were both measured again. The new results cover one static catalogue on one Mac with Chromium and local HTTP. Automated checks covered all seven builds. There was no independent review. The data stays separate from reviewed imports and multi-platform campaigns.
