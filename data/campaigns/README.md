# Campaign registry

The [approved import](../../tools/README.md#import-an-approved-campaign) appends reviewed campaigns to `YYYY-MM-DD.json` by UTC snapshot date. The file is a JSON array shared by all workloads for that date. Each campaign digest must match exactly one [workload result](../results/) for the same date.

The registry contains the protocol, controls digest, weighting policy, machine labels, browser versions, entrant configurations, block counts, seed, reviewer, evidence link and digest of the corresponding block summaries. Inspect labels for sensitive information before approval. Keep the full manifest, receipts, exclusions and machine evidence in private storage.
