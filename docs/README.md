# Methodology and offline reports

- [How the six workloads are tested](../tools/lab/README.md#what-the-suite-compares)
- [Scoring and uncertainty](../tools/lab/README.md#scores-and-uncertainty)
- [Method definitions, sizes and weights](../suites/web/protocol.json)
- [Verification and replay](../benchmarks/)
- [Historical multi-workload method](../tools/references/methodology.md)

Open `docs/lab.html` locally to explore the historical comparison. The archived collector uses the exact bytes of `lab.html`, `lab.css`, `lab.js` and `theme.js` when it packages a report. Keep these files at their original paths.

Run `python3 -B tools/build.py --check` from the repository root to verify the historical data. The [published measurements](../results/) and [evidence bundles](../evidence/) are available independently of the offline viewer.
