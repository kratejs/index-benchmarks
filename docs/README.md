# Methodology and offline reports

- [How the six workloads are tested](../tools/lab/README.md#what-the-suite-compares)
- [Scoring and uncertainty](../tools/lab/README.md#scores-and-uncertainty)
- [Method definitions, sizes and weights](../suites/web/protocol.json)
- [Verification and replay](../benchmarks/)
- [Historical multi-workload method](../tools/references/methodology.md)

Historical reports and raw results are in [results](../results/). The [live directory](https://jswebindex.pages.dev/) is maintained separately.

Run `python3 -B tools/build.py --check` from the repository root to verify the historical data. The [published measurements](../results/) and [evidence bundles](../evidence/) are available.

The frozen collector checks the exact paths and bytes of `lab.html`, `lab.css`, `lab.js` and `theme.js` against the original pilot bundle. The snapshots and icons are historical validation inputs. These files are not deployed to Cloudflare.
