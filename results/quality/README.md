# Component structure results

[Structure 0.5](structure-0.5/) covers 48 pinned components from one collection run (run `52831341742`). Thirty-three qualified for a score. Each of the remaining fifteen retains the reasons for withholding it. The six dimensions are branching, nesting, routine length, parameter count, file size and repeated code. Eleven repository checks carry no weight.

## Historical structure 0.4

The collection run (run `52826771421`) inspected 15 pinned components, with 38,712 routines across 3,750 parsed files. Thirteen qualified for an indicator. The Go net/http scan parsed 89 of 95 eligible files and the Hono scan parsed 147 of 157. Both are below 95%, so their scores are null.

The [rubric](../../automation/quality/) describes the supported syntax, thresholds, reasons for exclusions and raw data format. The example for each scored component links a source location to the weakest dimension. A review of that code can show why it is complex. This indicator never changes the [performance study](../pilot.json).

The [first version](structure-0.1/) is retained for review only. Do not mix scanners or interpret changes between them as changes in product quality.
