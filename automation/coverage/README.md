# Product coverage checks

These are short, unranked experiments. The six-app browser pilot has its own eligibility criteria and scoring protocol. A product with a packaging measurement has no inferred launch, memory or interaction score. Results live in [dated batches](../../results/coverage/), with one JSON file per product and role. Each includes every measured sample, version, host type, workload description and date. Hosted records identify the exact GitHub Actions run and revision. The site displays the median of each recorded field.

## Collection

Run [Product coverage](https://github.com/kratejs/index-benchmarks/actions/workflows/index-coverage.yml) on main. Supply a JSON array of suite names from the list below. Jobs have read-only repository permissions. Each hosted job builds in a new workspace and uploads its own JSON artifact. A failed job does not invalidate a successful sibling. Check the individual job and its evidence before importing it. Only reviewed records belong on main.

| Suites | Workload |
| --- | --- |
| `engines` | Eight shells run launch, JSON and sorting tasks in rotating order on one Linux VM. Includes process cost. V8 uses Node, JavaScriptCore uses a small C wrapper. |
| `angular`, `fresh`, `gatsby`, `qwik-city`, `remix`, `solidstart`, `tanstack-start` | Build a minimal page and verify its heading in fresh Chromium contexts. Rendering modes vary. Fresh and the server routes also check 600 HTTP responses each. |
| `react-router`, `vite-react` | Vite client builds with a verified final page. |
| `ssr-astro`, `ssr-krate`, `ssr-next-js`, `ssr-nuxt`, `ssr-react-router`, `ssr-sveltekit` | Pilot production adapters serving six bursts of 40 personalized requests. One warmup. |
| `avalonia`, `electron`, `flutter`, `qt`, `slint`, `tauri`, `wails` | Linux software rendering under Xvfb. Confirm a visible green window, sample session RSS two seconds later, and require the marker to disappear between trials. Slint uses its Node binding. Qt uses the runner distribution package. |
| `windows-metro` | Windows production Metro bundle. Check Windows module provenance and output text. Exclude source maps from reported sizes. |
| `windows-gpui` | Windows-only native shell test with GPUI selected explicitly. |

On an Intel Mac, copy this directory into a new working directory and use Python 3.12+ and Node 24. Run `bash static.sh && python3 static.py` for Hugo, Zola and Eleventy, then `bash elysia.sh` for the Bun JSON route. The scripts install local dependencies. The article test checks every generated page and the Elysia test verifies 600 responses. Do not run another collection on that host at the same time.

## Interpreting measurements

- These are small functional workloads. Linux jobs can run on different virtual machines. Compare within a matching workload, host and software configuration. Commands use the versions in each fixture, and some transitive packages and runner system dependencies can change.
- Gatsby needs its HTML output and incremental cache cleared together. Deno compile includes the runtime. Remix and Qwik City build HTML endpoints with external packages. Independent page build results stay in separate views.
- Memory is a session RSS sum on Linux, which can count shared pages multiple times. The Xvfb marker time includes screenshot polling. Physical display latency and hardware GPU performance are outside this check.
- Keep the raw files from accepted jobs in a UTC date directory. Run `python3 -B automation/coverage/verify.py` from the repository root. It rejects duplicate product roles within a batch, unknown metrics, missing samples, invalid controls and score flags. Repeating a measurement on a later day preserves the original.
