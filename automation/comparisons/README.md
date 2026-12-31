# Matched comparisons

Each file represents one complete set of peers on one host. Run the **Matched product comparisons** workflow with `["shells"]` for JavaScript engines and runtimes. The runner prepares every binary before beginning, checks a warmup and rotates the starting position between blocks. Each product occupies each position equally often in the shell tests. Individual cases use new processes and independent expected outputs. The operating system reports peak resident memory in wait4. Host shells and setup choices are part of the cost.

[Protocol](protocol.json) fixes the workload, metrics, weights and reference values before collection. For each positive cost, start at 100 for the specified reference and add 25 × log₂(reference / observed). The workload score is the weighted mean in that trial. Average and median summaries aggregate scores and raw metrics independently. Only compare within one group on the same host. These scores cannot be combined with the separate six-app web pilot. A single-host point estimate is sensitive to timing variation. Use the trial evidence when two results are close.

A failed check blocks publication of that group. The public results retain observations in collection order, the excluded warmup, validation details, host, command versions and CI provenance. Feature checks and repository structure have zero weight.
