# Web Analysis benchmarks

[Results](results/) · [Benchmark commands](benchmarks/) · [Evidence](evidence/) · [Methodology](tools/lab/README.md) · [Scheduled checks](automation/)

This repository contains the public measurements, collection software and evidence behind Web Analysis. The directory covers 48 developer tools. Benchmark coverage varies by product and workload. The operator contributes to Krate.

## Reproduce a result

Use Python 3.10 or newer from the repository root. Replay reads the recorded evidence locally and requires no browser, network or installed packages.

```sh
python3 -B -m benchmarks replay pilot
python3 -B -m benchmarks replay all
```

The [pilot](results/pilot.json) covers seven frameworks, six applications and [588 measured turns](results/turns.csv) on one Apple silicon Mac with Chromium. Each app ran in a single session. Treat the scores as preliminary. The [static catalogue](results/study.json) used a different protocol. Compare measurements within the same study, machine and browser.

## Use the results

| Path | What it contains |
| --- | --- |
| [results/](results/) | Study scores, raw replay outputs, reports, quality and capability checks |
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
python3 -B -m automation.check_diagnostics
python3 -B automation/preview_readings.py --check
python3 -B tools/build.py --check
python3 -B -m benchmarks replay all
```

Regenerate the browser readings with `python3 -B automation/preview_readings.py` after changing the relevant data. Preserve earlier evidence and the distinction between scored studies and diagnostics. Keep private collector profiles, credentials and raw machine logs out of this repository.
