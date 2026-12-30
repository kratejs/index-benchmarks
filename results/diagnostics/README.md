# Unranked results

These records are separate from the [six-app pilot](../pilot.json). They never change an Index, ranking, hardware average or historical record. A missing combination has no verified result in this directory.

| Directory | What was measured |
| --- | --- |
| [linux-x64](linux-x64/) | Hosted baseline (run `52816112859`) and expanded sweep (run `52818862428`) |
| [linux-arm64](linux-arm64/) | Hosted ARM64 baseline (run `52820871490`) and expanded sweep (run `52821915367`) |
| [mac-x64](mac-x64/) | Dedicated Intel Mac with a separate measurement contract |
| [pilots](pilots/) | [Intel Commerce](pilots/commerce-pilot-chromium.json) on Chromium, 14 balanced blocks of seven frameworks |
| [ecosystem](ecosystem/) | Static packaging (run `52816777969`), CLI and desktop diagnostics (run `52815147891`), runtime matrix (run `52820352687`) and HTTP (run `52820590638`) |

The hosted x64 run covers 36 local grids (six apps, three sizes and two build tracks) and 18 shaped grids (six apps on three networks). That gives 882 checks. ARM64 covers the same matrix after two complete retries. The 1,764 hosted checks lack a power reading.

Browser filenames describe the app, size, build track and network. Local means loopback. Shaped network tests use Chromium only. Each local grid contains 21 short functional and measurement traces, seven frameworks in each of three engines. Each shaped grid contains seven. These single-visit traces do not establish performance rankings. The warnings field records measurement limitations. Hosted runners often lack power or thermal readings. Counts of affected rows appear under instrument_warnings.

The Intel Commerce pilot used small Standard builds on loopback. All 98 measured turns passed. The session is experimental and separate from the short checks. Its receipt, plan, archive digest and individual measurements are retained. One session cannot establish a cross-device comparison.

The collector checked implementations and screenshots, replayed each grid, exported the evidence package and rechecked the package against its hash. JSON retains the build, measurement diagnostics, warning lists, source hashes, version, verification receipt and evidence digest. The GitHub record identifies the source commit, job and downloaded artifact. GitHub retains the full diagnostic archives for seven days. The Mac keeps its raw archives locally. Compact records cannot replace the underlying archives for full replay.

The portable CLI run (run `52820352687`) verifies 128 processes across Node, Opon, Bun and Deno. Each CLI ran a minimal launch, JSON round trip, string search and numeric sort in eight balanced blocks. The earlier engine.json file uses a different fixture set and includes separate interpreter-only measurements.

The loopback HTTP run (run `52820590638`) used identical JSON endpoints on Node with one worker per server. The client process shared the host. Each of six blocks per server includes three negative checks, 128 warmups and 512 timed valid requests across eight connections. The load generator can limit measured throughput. The recorded p95 and requests per second can be recomputed from the retained samples.

The Go and Rust HTTP run (run `52822495526`) checked 16,384 timed responses and 96 invalid requests over eight blocks per server. It used the same client and endpoint as the Node run on a different machine. The [records](ecosystem/compiled-http.json) include compiler versions, dependency hashes, request timings and order. Compare servers within a run only.

The static build check verifies delivery of 1,000 existing HTML guides, including one edit. CLI timings include process startup. CPU and WebView captures used a virtual display with a development build. See the [automation guide](../../automation/) for limitations and the [collector](../../tools/lab/) for definitions.

Run `python3 -B -m automation.check_diagnostics` to validate retained records. This checks the cohort, recorded pins, scope, non-ranking flags, warning counts, build corpus and runtime checks. It does not recreate measurements.

### Incomplete attempts

The first Intel Mac small standard Notebook grid stopped at visual verification. Nine pixels differed between the two Chromium screenshot variants. One exceeded the maximum RGB difference of one. A complete repeat failed at the same coordinate (16, 151) with an RGB difference of two. Both attempts are excluded. The unchanged tolerance applies across all seven frameworks.


The initial ARM64 Notebook medium Optimized (run `52821915367`, job `163509553838`) and small constrained (run `52821915367`, job `163509554741`) groups each stopped at a pixel with RGB difference two. The full medium Optimized (run `52824042699`) and small constrained (run `52824046922`) reruns passed the original checks. The retained files identify the rerun jobs. The intermittent rendering discrepancy remains unresolved.

Small Standard and medium Standard Intel Notebook groups also stopped on screenshot differences. The first small Optimized Intel Notebook attempt also failed the visual check at (16, 151). The Intel Chromium dashboard, documentation, dynamic and inventory pilots stopped at calibration because CPU activity exceeded 25%. None collected a measured turn. Incomplete sessions remain on the collection machine.

Both first attempts at the large Intel server grid reached the limit of 256 open files while connecting the loopback clients. For a full retry the launcher requests up to 2,048 descriptors for the large server process and its children only. The workload, verification criteria and collector remain unchanged. Failed attempts are excluded.

## Repeated measurements

[Repeats](repeats/) retain each subsequent batch under its own identifier. The first two imported hosted batches are [the commerce check](repeats/52853265433/linux-x64/) and [the engine, build and desktop checks](repeats/52853268300/ecosystem/). Those run numbers refer to the original repository. New hosted runs can be found in [Actions](https://github.com/kratejs/index-benchmarks/actions). Daily Intel exports use a timestamp beginning with `intel-`. The two large dynamic server retries passed, adding 42 Intel checks. Both large Notebook retries failed the visual comparison and remain excluded.
