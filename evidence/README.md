# Evidence

[Checksums](SHA256SUMS.txt) · [Registration](Pilot-registration.json) · [Pilot controls](Pilot-controls.json) · [Browser controls](Browser-controls.json) · [Network controls](Network-controls.json)

The [seven-framework pilot](Pilot-evidence.zip) and [initial pilots](Initial-pilots.zip) include session data and recorded outputs. The [historical package](Index-reproduction.zip) preserves the older catalogue. Install, network, notebook, server and commerce archives each cover a separate check.

The implementation archive spans six files. [parts.json](parts.json) records each size, each checksum and the checksum of the combined archive. From the repository root, `python3 -B -m benchmarks replay implementation` joins and checks them in temporary storage and verifies the report.

The checksum manifest uses deployed filenames. The [Cloudflare build](../cloudflare/build.mjs) resolves them across this directory and [results](../results/). Run `node cloudflare/build.mjs` to check all listed files and `python3 -B -m benchmarks replay all` to reproduce the numerical results.
