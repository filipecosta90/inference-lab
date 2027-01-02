# BLK-015 | Mixed hits and misses per reader

[The fixed-shape comparison](../m6-40/results.md) cleared the eager
thresholds with guarded first-hash reuse and a per-rank bound. A reader
that changes between hits and misses might invalidate this result.
Retain the same eager E and guarded G algorithms, with C repeating E
and A repeating G in their respective compiled arms. Each starts with
fresh state. The earlier direct implementation is a serial oracle
control only. The new comparison changes the harness and trace.

Use the [same deadlines, phase boundaries and correctness checks](../m6-40/protocol.md).
Four rank-local tables in one shared index with a fifth transient
writer rank. Each reader repeats an independent shuffled 100-query
sequence. Label zero mismatches at token zero, label four matches the
entire strict prefix. Each label uses a fixed synthetic prompt. Layout,
seed and order match across arms and across the two arrival schedules.
Check the observed label counts including partial cycles and second
phase offsets. Hashes are integer metadata, with no numerical conversion.

The [workloads](../../../../scripts/owner_blend.py) cross 50% misses at
65 tokens and 23 slots per rank with one, four or eight readers. Keep
four readers for 10%, 90% and 100% misses and for the remaining 50%
controls at one or 64 slots, only one matching entry last per rank, or
193 tokens. Keep all 24 permutations per case at both 5,000/s schedules,
480 processes in total, shuffle seed 41. No trials excluded.

Primary test on steady-balanced requires second ordered G/E read ratio
above one and median paired G/E writer p95 at most 1.10. Check burst
and A/C separately. Require all median G/E read ratios at least 0.95
and G/E p95 at most 1.10 for general use. Report any corresponding
A/C failures. Flag same-code C/E and A/G read medians outside 0.95–1.05
or E/C and G/A p95 outside 0.90–1.10. Use ordered ratios two and 23.
This CPU-only screen leaves deployment frequencies, hardware portability
and server impact unresolved. No GPU or cloud resources.
