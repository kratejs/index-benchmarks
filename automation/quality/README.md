# Code quality pilot

This indicator measures one part of maintainability, the structure of functions in selected source directories. It has **zero weight** in the performance Index. It does not assess security, correctness, documentation, test coverage or the usefulness of a feature. The [source list](components.json) pins one Git revision and a scope for each component. A component may differ from the version used in a timed study. For example, Vite covers its own source, without React, and the Krate scope covers the runtime package, without the compiler and native renderers. Opon covers its virtual machine.

## How to read it

Use this measure to look for changes within the same component. A parser, VM loop or generated router can concentrate work in a few functions for sound reasons. Compare the code and its tests before drawing a conclusion. Syntax, use of macros, declarative code, formatting and the division of work between libraries all affect the outcome. A near-perfect score does not demonstrate that the software has few defects. This is an experimental rubric chosen before the scans, without calibration to developer outcomes.

Each routine starts with one execution path. The [scanner](scan.py) counts recognized branches, loops, case arms, catch clauses and logical short circuits. It records maximum control-flow nesting and the number of distinct lines containing syntax tokens, including signatures and delimiters. Blank lines and comments receive no weight. Nested functions own their own tokens. Two functions can occupy part of the same physical line. File-level statements outside routines contribute to file size.

| Dimension | Full points through | 50 points | Zero from |
| --- | ---: | ---: | ---: |
| Branching proxy | 10 | 20 | 40 |
| Control nesting | 3 | 6 | 12 |
| Routine lines | 50 | 100 | 200 |
| Parameter count | 4 | 8 | 16 |
| File lines | 400 | 800 | 1,600 |

The sixth dimension is the percentage of routine lines outside exact token duplicates. This check only fingerprints routines of at least 15 lines. Repository checks identify file paths for documentation, licence, governance, testing, CI, formatting, linting and dependency management. They do not assess content or affect the score.

Above the target, each doubling costs 50 points on a logarithmic curve. [The model](extended.py) takes each dimension’s average weighted by routine lines, then the equal mean of the six unrounded averages. This puts more weight on the code in long functions. Display rounds once to one decimal. A score is withheld if fewer than 20 routines were found or less than 95% of eligible files parsed. Parameter counts must also be known for at least 95% of routine lines. Coverage describes files in the selected languages and directories only. A single large rejected file may matter even when this gate passes.

## Earlier versions

Version 0.4 checks leading source notices only. The 0.3 test (run `52826529820`) also matched ordinary documentation about generating output, so it was excluded. The scanner recognizes additional generated-file header comments such as the validation code in Fastify. The intermediate 0.2 scan (run `52826284169`) was excluded after reviewing that example. Since 0.2 the scanner excludes directories named `compiled` in every project. Review of the initial Next.js scan found prebuilt third-party bundles under `packages/next/src/compiled`. That result was withheld. The [original 14 records](../../results/quality/structure-0.1/) remain available. Revision pins, thresholds, scoring and syntax parsers are unchanged. The scanner now requests Git objects in batches and still checks each Git blob.

## Evidence

The [workflow](../../.github/workflows/index-quality.yml) checks syntax fixtures and the scoring model before reading upstream source as data. It verifies the selected revision and matches each ordinary file to its Git blob. No upstream dependencies are installed and no target code is run. The parser versions are pinned for JavaScript, TypeScript, TSX, Rust, Go, C, C++, C# and Dart. Filename filters remove test, fixture, vendor, generated and similar paths and TypeScript declarations. Recognized generated headers and some Rust test declarations are also skipped. These heuristics can miss or exclude code. Files above 1 MiB and parse failures count against coverage.

The [retained records](../../results/quality/structure-0.5/) store the commit, file counts, rejected paths, repository signals, scanner job and artifact digest. Each histogram pairs a measurement with its weight in routine lines. The importer replays the six dimensions, checks the detailed file digest and derives a source example for the weakest dimension. This is a starting point for inspection. It may represent legitimate complexity. The CI artifact also includes per-file function measurements and start lines for 14 days. To reproduce a scan in a clean Linux environment using Python 3.12, run the following from the repository root. Use a new working directory for each run to preserve previous outputs.

```sh
python -m pip install --only-binary=:all: -r automation/quality/requirements.txt
python -B -m unittest automation.quality.fixtures tests.test_extended tests.test_structure
python -B -m automation.quality.scan express
```

A changed rubric requires a new version. Keep historical records and their source pins together. Neither GitHub popularity nor download volume enters this indicator.

## Grammar recheck 0.6

The [recheck workflow](../../.github/workflows/index-structure.yml) scans the same 48 pinned revisions. Remix's original package is predominantly re-exports. The new scope retains the original directory and includes the implementation of its first-party Fetch Router. The per-file input limit is now 8 MiB so the two large single-file QuickJS implementations can be analyzed. The minimum of 20 routines, both 95% coverage gates, six dimensions and weights are unchanged.

The first parser remains tree-sitter. Rejected C and C++ files get a second pass through [srcML 1.2.0](https://www.srcml.org/), with source text required to round-trip and explicit parser errors rejected. Macros are read as written. That parser may recognize different routine boundaries and token duplicates. Rejected TypeScript uses the 6.0.3 compiler's syntax tree without project resolution or execution. Go and Rust syntax adapters mark inferred literal types, allocations and safe foreign declarations for the older parser, preserving line numbers. Remaining failures still count against coverage. Each receipt lists the parser counts. The scanner is a structural heuristic, and a successfully parsed file can still have unrecognized idioms.

For JavaScript with Flow annotations the fallback uses Babel's Flow grammar at 7.28.5 without loading user configuration. The Dart adapter accepts a trailing comma in an extension type constructor. Extra Rust cases cover visible safe declarations, typed struct patterns, conditional attributes on pattern fields and a cast before a comparison. The Go adapter inserts inferred type markers at argument, assignment and return boundaries. The adapters preserve line numbers and must still produce an error-free parse. They do not prove that the original source compiles. The workflow records which parser handled each file.

[Current structure results](../../results/quality/structure-0.6/) retain evidence for each component and link each report to its CI job. All 8,062 eligible files in the selected paths parsed, yielding 120,498 routines. Scope exclusions still apply. A scan is not a correctness or security assessment.
