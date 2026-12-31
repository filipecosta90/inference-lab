# Public research archive

This branch is a filtered export of the CPU research series based on the
existing public experiment map. Each source and evidence revision was
reconstructed in a separate repository. The public commits retain the
original author dates. Git references in manifests, commands, protocols,
search receipts and history records point to the corresponding public
revisions. Container and artifact checksums were recomputed for the export.

Timing samples, correctness decisions, summaries and recorded binary
fingerprints are unchanged. The original fingerprints identify the
executables used for measurement. Rebuilding the public sources need not
produce byte-identical executables. Local build paths and unrelated test
fixtures are omitted. Historical test logs are extracts with their original
totals. The public checkout runs a smaller suite.

Use a full clone for offline evidence searches. The commands in the
[CPU guide](benchmarks/cpu/README.md) run the public tests.
