# Application behavior checks

The **Product behavior checks** workflow runs selected examples twice on a clean hosted runner, using real packages with pinned direct versions. Each row records the product, role, feature name, package version, specific scenario, expected answer and both observed answers. One exercise can apply to more than one role. Counts of feature rows are distinct from counts of independent operations. These records do not change historic benchmark scores or imply support across platforms and releases.

- `routes` sends application requests through the framework handler without an external server.
- `qt` uses PySide with the Qt offscreen plugin. Native system dialogs and a hardware display are outside this check.
- `electron` uses an isolated Xvfb session and a loopback HTTP service. Display scaling is simulated. Clipboard and shortcut checks stay in the virtual session.

A passing check requires two exact results. Receipts without an explicit flag require exact matches in both trials. A failed or incomplete run does not prove lack of support. Retain a CI record only after checking the artifact and the exact link to the documented feature. The runner uses disposable directories. Setup can download dependencies. Some transitive versions may change over time.
- `frameworks` and `clients` check individual web fixtures using production builds, route handlers or in-memory framework instances. Every assertion identifies its actual scope.
- `wails` exercises an embedded HTML document and Go host in two Xvfb sessions.
- `flutter` runs desktop widget tests in the Flutter test engine.
- `vite` exercises a production React shop in Chromium and verifies server rendering.
- `avalonia` uses the headless Avalonia application and test input devices.
- `krate-desktop` runs selected upstream library and interaction tests at one pinned Krate commit. Shared SDK assertions can cover multiple applications. No GPU or OS browser launches are implied.
- `tauri` uses the front-end SDK with a mock bridge, outside a native WebView.
- `engines` runs standalone programs and embedding checks in the pinned hosts. The shell around a VM, feature flags and build modes can change a result. The report retains observed exceptions as well as successes.
- `slint` exercises the Rust library with a software renderer.
- `rnw` exercises Windows JavaScript modules with simulated host inputs. Look for the separate Windows measurements for application launches.
- `krate-webview` runs selected WebKitGTK application tests under Xvfb with a private session per scenario.

## Further exercises

The storefront and journey suites build framework examples and exercise the customer, routing, validation and deployment paths listed in each [report](../../results/behavior/). A check of an expected rejection confirms the particular limitation. It never upgrades an unsupported feature. An exact stdout mismatch is recorded as an exception even when a process ran successfully. An earlier environment or a different version can give a different answer.

The extra desktop exercises cover Wails package manifests, local Krate services, isolated renderer scenarios, Tauri's Rust SDK and its WebKitGTK application, Qt controls and web integration, Avalonia headless controls and Flutter's widget test engine. The scenario in each row distinguishes a real window, a simulated host and a source-level test. Where a harness assertion turned out to test the wrong package path, the corrected harness checks the executable named in the generated desktop entry.

## Cloudflare previews

The `pages-static` job builds two Markdown sites per generator with different markers. It serves the default output directories locally with Wrangler, then compares the HTML and text asset to the generated files. The `pages-apps` and `pages-workers` jobs exercise production adapter builds. The SolidStart preview loads the generated Worker through the Cloudflare plugin, since the Node preview expects a different build target. Each trial checks two request-dependent endpoint responses, the availability of the Workers WebSocketPair constructor and the bytes of a new asset. The `pages-fresh` job exports the fetch handler built by the Fresh Vite plugin and runs it as a Worker with Wrangler. The adapters use Wrangler or their own Cloudflare Vite previews. These checks use loopback with no Cloudflare account, DNS change or remote deployment. They do not establish the behavior of dashboard imports, production bindings or a live zone.

The `web-extras` job checks framework-specific features in two independently built applications per tool, including localized docs, responsive images and request handling. The Next.js static export checks use a working dynamic control and a working static page before checking the limitations of a plain static host.

The `engines-emhermes` job compiles a Hermes shell to WebAssembly and runs it in Node with Emscripten pthreads enabled. [Build details and limits](engine-extra/emhermes/NOTES.md) include the outcome of a single-threaded build.

The `web-development` job starts each framework’s development server twice on loopback. The browser must filter 100 products down to the requested item before an edit. It waits another 1.25 seconds after the first visible change to detect a subsequent document reload. We change a template marker or the value of an imported style, then check the running page’s result, query and original window. For Krate the hot update check looks for the event stream and a changed style in the original document. The three proxy checks use a second local port that echoes a distinct value on every trial. Angular uses an external template and an input bound to the query. The equivalent edit inside the bootstrap module triggered a reload in our initial local trial. These development tests do not supply any production benchmark timings.

## Provider builds

`web-targets` checks seven Netlify targets, five Vercel targets and two Bun servers. For each target, the tooling check requires the provider entry point and an edited asset in the expected output. The server check invokes that same generated entry with two query values and requires answers that reflect both the request and the saved edit. Both checks run twice with different markers. We use local Node request handlers, Deno for the Qwik Netlify edge handler and Bun for the two standalone servers. This covers build output and local routing. Actual account provisioning, regional execution, network limits and service bindings require separate verification. No site is published by these checks.
