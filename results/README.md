# Results

[New unranked browser, build, runtime and desktop results](diagnostics/) · [Collection and verification](../automation/)

Start with [pilot.json](pilot.json) for scores or [turns.csv](turns.csv) for individual measurements. The seven-framework pilot uses 14 balanced blocks per workload across content, commerce, dashboard, inventory, server and notebook. The [web payloads](web/) provide versioned data for dashboard builds. The [catalogue replay](catalogue-log.json), [original study](study.json) and [historical measurements](measurements.csv) belong to a separate experiment.

| Replay key | Recorded output | Scope |
| --- | --- | --- |
| pilot | [Six-app pilot](raw/Pilot.json) | 588 measured turns, experimental |
| initial | [Initial pilots](raw/Initial-pilots.json) | Four frameworks, two workloads |
| catalogue | [Catalogue](raw/Index-reproduction.json) | 49 historical observations |
| implementation | [Implementation checks](raw/Implementation.json) | 252 builds, 756 browser checks, five timing warnings |
| install | [Clean installation](raw/Install.json) | Seven checks |
| network | [Network diagnostics](raw/Network.json) | Eight checks |
| notebook | [Notebook duration](raw/Notebook.json) | Six sessions |
| server | [Server diagnostics](raw/Server.json) | Idle CPU limit exceeded, excluded from scores |
| commerce | [Commerce diagnostics](raw/Commerce.json) | Idle CPU limit exceeded, excluded from scores |

Run `python3 -B -m benchmarks replay KEY` from the repository root using a key in the first column. [Evidence downloads](../evidence/) include the recorded measurements and controls. The [earlier catalogue records](../data/observations/web/) remain available separately.

The HTML reports describe individual studies. Campaign coverage includes planned work. Missing measurements remain unknown.

## Reading the results

- [web/pilot.js](web/pilot.js) wraps [pilot.json](pilot.json). Both represent the same six sessions.
- [web/checks.js](web/checks.js) contains the generated diagnostics, costs, coverage and quality summaries. Run `python3 -B automation/preview_readings.py --check` to verify that it matches the retained records.
- [diagnostics/repeats/](diagnostics/repeats/) keeps additional collections separate by run. Use the source record to identify the collector, device and measurement conditions.
- [SHA256SUMS.txt](../evidence/SHA256SUMS.txt) identifies the original reports and archives. Pin a repository revision when consuming these files together.
