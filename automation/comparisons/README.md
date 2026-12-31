# Matched comparisons

Each file represents one complete set of peers on one host. Run the **Matched product comparisons** workflow with `["shells"]` for JavaScript engines and runtimes. The runner prepares every binary before beginning, checks a warmup and rotates the starting position between blocks. Each product occupies each position equally often in the shell tests. Individual cases use new processes and independent expected outputs. The operating system reports peak resident memory in wait4. Host shells and setup choices are part of the cost.

[Protocol](protocol.json) fixes the workload, metrics, weights and reference values before collection. For each positive cost, start at 100 for the specified reference and add 25 × log₂(reference / observed). The workload score is the weighted mean in that trial. Average and median summaries aggregate scores and raw metrics independently. Only compare within one group on the same host. These scores cannot be combined with the separate six-app web pilot. A single-host point estimate is sensitive to timing variation. Use the trial evidence when two results are close.

A failed check blocks publication of that group. The public results retain observations in collection order, the excluded warmup, validation details, host, command versions and CI provenance. Feature checks and repository structure have zero weight.

## Article builds

On the Intel Mac, add the Node 24.24.0 and Python binaries to PATH. Set GITHUB_SHA to the checked-out revision and OUT to an absolute results directory, then run `bash /path/to/checkout/automation/comparisons/articles.sh` from a new work directory. The script isolates the npm prefix, cache and user profile. Only clean the generated work directory after the report has been checked. The build score covers elapsed time and peak RSS. HTML output size is informational.

On Linux a minimal C parent forks and waits for each target. The timed interval begins just before fork and ends after exit. Linux can count memory inherited by a new child before exec. We discarded the initial engine and runtime collection, in which all processes returned the same RSS after large downloads in the Python controller. A flat RSS series now invalidates a collection.
