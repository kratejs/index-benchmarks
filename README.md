# Web Analysis benchmarks

[Results](results/) · [Benchmark commands](benchmarks/) · [Evidence](evidence/) · [Methodology](tools/lab/README.md) · [Scheduled checks](automation/)

This repository contains the public measurements, collection software and evidence behind Web Analysis. The directory covers 48 developer tools. Benchmark coverage varies by product and workload. The operator contributes to Krate.

## Coverage on 31 December 2026

The [matched studies](results/comparisons/) compare complete groups on one host at a time. The same 17-product catalogue run supplies the 14 web app scores and the 17 build tool scores. It includes a verified production rebuild after a small edit. Rebuild time carries 20% of the web score and 75% of the build tool score. The server study covers 19 APIs, the engine study covers nine JavaScript shells and the runtime study covers four CLIs. See the [protocol and interpretation guide](automation/comparisons/) for weights, hosts and limitations.

The [desktop study](results/comparisons/desktop.json) completes all 74 ranking entries across the six categories. Eleven Windows apps ran in rotating order on one Windows Server 2025 runner, with 11 warmups and 121 timed trials. Each score combines warm rebuild time (20%), launch to verified colour (50%) and process tree working set (30%). The edit was the same for each app. Some tools rebuilt an executable while React Native Windows rebuilt a Metro bundle and Krate reused prebuilt shells. The host used the Microsoft Basic Render Driver for GPUI, so these results describe software rendering. They cannot predict dedicated GPU performance.

The [Krate 0.7.0-beta.1 checks](results/prereleases/krate-0.7.0-beta.1.json) include six applications, 690 timed actions and [full evidence](evidence/Krate-0.7.0-beta.1.zip). This was an independent run with no other framework present. It has no ranking. The collector replays the original release lockfiles in isolation.

Separate studies cover three generators building articles on an Intel iMac and two apps launching on Windows. The [earlier measurements](results/coverage/2026-12-31/) and diagnostics record narrower tasks such as Metro packaging for React Native Windows. The [test guide](automation/coverage/) describes what each record verifies. Comparisons across different tasks or machines can be misleading.

The nine-engine rotation used one Linux runner for all nine tools, including Opon. Its results supersede the [original eight-shell batch](https://github.com/kratejs/index-benchmarks/tree/00daee226d03be75696d58a4184f9d45c765d980/results/coverage/2026-12-31) in the current catalogue. The original observations remain available at that revision.

## Reproduce a result

Use Python 3.10 or newer from the repository root. Replay reads the recorded evidence locally and requires no browser, network or installed packages.

```sh
python3 -B automation/comparisons/verify.py
python3 -B -m automation.verify_prereleases
python3 -B -m benchmarks replay pilot
python3 -B -m benchmarks replay all
```

The [pilot](results/pilot.json) covers seven frameworks, six applications and [588 measured turns](results/turns.csv) on one Apple silicon Mac with Chromium. Each app ran in a single session. Treat the scores as preliminary. The [static catalogue](results/study.json) used a different protocol. Compare measurements within the same study, machine and browser.

## Use the results

| Path | What it contains |
| --- | --- |
| [results/](results/) | Study scores, raw replay outputs, reports, quality and capability checks |
| [results/comparisons/](results/comparisons/) | Raw trials and reproducible scores for the matched studies |
| [results/behavior/](results/behavior/) | [Feature checks](automation/behavior/) with expected and observed outcomes |
| [results/diagnostics/](results/diagnostics/) | Separate, unranked Linux and Intel iMac observations, including repeated sessions |
| [results/coverage/](results/coverage/) | [Unranked product checks](automation/coverage/) with per-run samples from CI and Intel iMac |
| [results/web/](results/web/) | Browser data generated from the measurements |
| [results/catalogue-metadata.json](results/catalogue-metadata.json) | Historical study metadata, metric definitions and dated dataset references |
| [evidence/](evidence/) | Original evidence bundles, controls, archive parts and SHA-256 checksums |
| [suites/web/](suites/web/) | Test applications, lockfiles and scoring protocol |
| [tools/lab/](tools/lab/) | Collector, instrumentation and replay software |
| [docs/](docs/) | Offline explorer and historical reference material used in verification |
| [automation/](automation/) | Collection schedules, export helpers and validators |

Use a full commit ID when consuming results so an update cannot change an existing comparison. The first commit preserves the published benchmark records from the split on 30 December 2026. Earlier GitHub run numbers and revisions identify records from the original repository. Old job logs are access-restricted. The retained files and [historical test fixtures](results/fixtures/) are public.

## Validate a new batch

```sh
python3 -B -m unittest discover -s tests
python3 -B automation/comparisons/verify.py
python3 -B -m automation.check_diagnostics
python3 -B automation/preview_readings.py --check
python3 -B tools/build.py --check
python3 -B -m benchmarks replay all
```

Regenerate the browser readings with `python3 -B automation/preview_readings.py` after changing the relevant data. Preserve earlier evidence and the distinction between scored studies and diagnostics. Keep private collector profiles, credentials and raw machine logs out of this repository.
