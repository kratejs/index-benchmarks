# Reviewed results

Use one JSON array per workload and UTC snapshot date, for example `web/2027-01-01.json`. The workload names are `web`, `tooling`, `server`, `engine`, `runtime` and `native`. A file may contain multiple independent studies or campaigns.

For a campaign, use the [approved import](../../tools/README.md#import-an-approved-campaign). Each object contains a campaign digest and its matched block summaries, grouped by job and entrant. The corresponding [campaign metadata](../campaigns/) identifies the protocol, scope and review. Standalone studies use their reviewed export object directly.

Run `python3 -B tools/build.py` from the repository root to validate the files and calculate scores. The builder also reads the original `data/results.json` for backwards compatibility. Keep raw traces, private reports and generated examples out of both locations.
