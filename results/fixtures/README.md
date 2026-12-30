# Historical compatibility probes

Each directory is named for the original collector commit recorded in the corresponding [capability reports](../capabilities/). The files are byte-for-byte copies of the executed probes from `automation/capabilities/` at those commits, before extraction into this repository. Some commits used the same probe. The original run and artifact identifiers remain in the reports.

The [checklist generator](../../automation/capabilities/catalogue.py) links to these files for historical reports. For new reports it links to the source at the recorded commit in this repository.
