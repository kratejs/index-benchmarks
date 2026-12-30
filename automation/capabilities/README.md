# Feature and compatibility checks

[View the 0.2 catalogue](../../results/checklist.json). Each product uses the same checklist as its peers in a category. A product can appear in several categories. [The 0.1 records](../../results/breadth.json) remain reproducible. Do not compare numeric coverage between versions or categories.

## Three different questions

1. **Who supplies the feature?** Built-in means available in the scoped product or host without a separately installed integration. Some compiled products require optional build flags. An official extension is a separate package maintained by the project. Third party means an independent provider. Unsupported requires a positive upstream statement about a particular configuration. An unclassified provider stays unknown. One recorded route does not exclude alternative providers.
2. **What actually worked?** Published feature claims and package listings have zero weight. The original app, server, build and desktop checks are described in the [baseline](../../results/INDEXES.md). The 0.2 release adds executable probes. Each new behaviour earns credit once if it passes twice on at least one tested host. Errors, mismatches and timeouts remain visible. None proves absence across releases. A baseline app result does not classify its provider.
3. **Where did it work?** The web baseline requires all six small Standard apps. A host with a new functional suite must pass every applicable probe twice to earn that environment point. Partial runs are reported separately. Host OS and architecture come from the collector. A WebKit run is not Safari certification. Playwright checks the engine bundled in the named browser build. The Opon engine page excludes runtime-only APIs. Its CLI is the host for the engine checks.

Each half earns up to 50 points. Scores are verified lower bounds. Untested items remain unknown. Confirmed exclusions are shown separately. The list is a selected set of use cases, not a claim that every feature is desirable or possible for each product.

## Evidence and reproducibility

[Source receipts](../../results/capabilities/source-receipts.json) verify pinned upstream files, a reviewed marker and line number. The Next.js exclusions also require the marker inside the documentation’s unsupported section. This is a citation check, not a runtime test. Manual provider records link to project documentation or versioned npm pages reviewed on 30 December 2026. Treat these as evidence of an integration path, not installation or compatibility guarantees.

Run the **Functional compatibility** and **Product capability and provider checks** workflows on GitHub Actions. Node, Bun, Deno, Opon, QuickJS and QuickJS-NG use independent script processes. Browser contexts test only engine expressions. The HTTP fixtures send requests on loopback. The official Express and Fastify plugins and the third-party Express Helmet package are installed from a separate lockfile. Hono supplies the equivalent middleware inside its package.

After verifying artifact digests, job success and source revision, retain the JSON with its GitHub receipt under `results/capabilities`. Regenerate using `python -B -m automation.capabilities.catalogue`. CI checks the retained inventory, duplicate keys, provider types, measurement counts, evidence links, exclusions and regeneration.

### Additional runtime environments

Select **expansion** in Functional compatibility to run Bun and Deno on ARM Linux, ARM macOS and x64 Windows, plus Opon on ARM Linux. The default runs the full matrix including Node.js and both QuickJS variants on macOS. The workflow builds Opon and both QuickJS variants from pinned revisions. [Runtime pins](runtime-pins.json) identify the Bun and Deno binaries by platform, version and archive digest. Verify the host reported inside each artifact before retaining results. A passing job can still contain a partial feature result.

The initial Opon builds on macOS (run `52843206562`, job `163581832652`) and Windows (run `52843206562`, job `163581833325`) failed to compile platform-specific code in opon-node and opon-std respectively. The ARM Linux check (run `52843206562`, job `163581833305`) rejected the architecture suffix in Deno’s version banner. These jobs provided no scores. The additional runtime jobs now separate Opon builds from Bun and Deno so one build cannot block unrelated checks.
