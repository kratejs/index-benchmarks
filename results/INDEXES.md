# Three independent indexes

| View | What the value means | Scope |
| --- | --- | --- |
| [Performance](pilot.json) | Logarithmic performance score from the measured study | Specific workload, environment and release |
| [Features & Compatibility](checklist.json) | Verified lower bound on a 100-point checklist | Specific category and test implementations |
| [Code Quality](quality/structure-0.5/) | Experimental maintainability indicator | Pinned component source |

No overall average combines the three. GitHub activity and downloads are separate context.

## Current evidence

[Feature and compatibility 0.2](../automation/capabilities/) separates the provider of each feature from the result of executing a fixture. Only observed behaviour and complete environment checks earn points. Each category uses its own checklist. After importing validated artifacts run `python -B -m automation.capabilities.catalogue`.

[Code quality 0.5](../automation/quality/) scores six dimensions on a pinned component and links eleven repository signals separately. [Developer experience](../data/developer-experience.json) includes dated reports, individual issues and survey percentages where available. State of JS sentiment and Stack Overflow intent to continue have different denominators. Neither contributes to any index.

## Historical Features & Compatibility v0.1

The [checklist](../automation/breadth.py) gives 50 points to demonstrated behaviours and 50 to tested environments. Each item in its half has equal weight. The pilot reports verified points and an open upper bound of 100 wherever the remaining requirements are unknown. Missing evidence never means a product failed or lacks a feature. With no evidence, the entry stays unassessed. Current coverage primarily describes how much of the checklist the lab has exercised. It cannot establish product superiority. Comparisons across categories or versions are inappropriate.

Web capability checks use the Linux x64 Chromium small Standard examples, with [independent browser checks](../tools/lab/conformance.py). A web platform earns credit only when all six apps have a verified record for that browser on that machine class. The target is the web protocol's device and engine list plus the dedicated Intel Mac. Simulated network profiles cannot stand in for physical phones. Partial grids and a failed visual comparison are inconclusive. Neither limits what a product might support in another implementation.

For the other categories the reference is Linux x64. Each environment must complete the same checked behaviours for the relevant CLI, engine, build, HTTP or desktop fixture. A virtual display verifies the named backend in that setting only. The non-web pilot targets five host classes. Results do not establish OS support beyond the actual fixture. Package building, server routing and browser behaviours are different questions.

A passing behaviour describes the tested stack. The implementation may supply its own code or use an adapter. No inference about built-in functionality, official extensions or third-party providers follows from a successful app. A future provider classification needs evidence that identifies the dependency and version, and a negative result needs a targeted test with appropriate controls. Do not count a missing test as a confirmed gap.

Run `python -B -m automation.breadth` after changing the underlying retained records. CI reconstructs the catalogue, verifies the evidence paths and separately checks the diagnostics. See the [code quality method](../automation/quality/) for scope and thresholds.

## Additional platform checks

The first batch (run `52843206562`) produced usable macOS records for Node.js and both QuickJS builds. The separate runtime batch (run `52843827032`) tests Bun and Deno independently of Opon compilation. Each feature needs two passes. QuickJS and QuickJS-NG both returned errors for locale number formatting and grapheme segmentation on macOS. Opon passed the 33 engine checks on ARM Linux. Its runtime returned errors for abort signals, stream readers and WebAssembly validation on both Linux architectures. An error remains inconclusive. Record build failures separately from feature test outcomes.
