# Benchmark tools

Run from the root of a checkout with Python 3.10 or newer. The collector lives in [tools/lab](../tools/lab/), with [application sources](../suites/web/app/), [lockfiles](../suites/web/pins/) and [protocol](../suites/web/protocol.json) under `suites/web`. The evidence pins 91 source paths and their contents. Keep those paths intact when reproducing this release.

## Inspect and replay offline

```sh
python3 -B -m benchmarks describe
python3 -B -m benchmarks replay pilot
python3 -B -m benchmarks replay all
```

The first command prints the web contract. The second checks the six recorded sessions, recomputes workload scores and weights, and compares the complete JSON summary and all 588 CSV turns. The third verifies all nine [published bundles](../results/README.md), including the historical catalogue and the large implementation archive. Allow about 2 GiB of temporary storage for full replay. A failed check exits with an error.

The [replay code](replay.py) checks local evidence, rebuilds the multipart ZIP in temporary storage, and reads recorded studies using the checked-out verifier. The [dashboard calculation](pilot.py) works from verified turns. Neither step installs dependencies or executes code from an archive.

## Collect a new study

```sh
./index --help
./index generate private-runs/inspect --framework astro --workload data --scale large
```

Generation writes a new project for inspection. For live measurements, follow the [collection guide](../tools/lab/README.md#collect-a-study) on an isolated machine. It covers dependency installation, calibration, balanced schedules, browser checks and output pins. The original `./index` and `python3 -m tools.lab` commands remain supported. Use `python3 -m benchmarks` to access those commands plus `replay`.

Keep runs and machine-specific logs in `private-runs/`. The [older multi-workload CLI](../tools/README.md) has separate inputs and review rules. Its legacy repository URL checks refer to the original project.

## Regression checks

```sh
python3 -B -m unittest discover -s tests
python3 -B tools/build.py --check
python3 -B -m automation.check_diagnostics
python3 -B automation/preview_readings.py --check
python3 -B -m benchmarks replay all
```

The tests exercise the isolated Linux collector prepared by [prepare_linux.py](../automation/prepare_linux.py) and compare the original collector files byte for byte with the pilot archive. Run the [collection and export checks](../automation/) from this checkout. The [historical reports](../results/) retain their original evidence.
