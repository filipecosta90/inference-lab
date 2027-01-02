# BLK-015 | Keep the original miss probe before reusing a single hash

[Direct reuse](../m6-39/results.md) improved one-block reads but narrowly
missed the writer p95 limit on misses. Check whether moving the unchanged
direct scan below the eager first-block probe restores writer response.
This keeps the allocation-free hit but may scan almost twice if the only
match comes late. Expect no advantage on an unrelated 193-token path.

E is the pinned eager PR 10 query. S repeats the direct scan from m6-39.
G uses [bound.patch](../../../../benchmarks/cpu-owners/bound.patch)
and [after-probe.patch](../../../../benchmarks/cpu-owners/after-probe.patch).
The builder checks that S and G differ only in branch order. A repeats
G through the same compiled arm with fresh state. This is a CPU test
of integer routing metadata. No tensor, device or precision changes.

## Schedule and gates

Use the [previous timings](../m6-39/protocol.md) and four readers.
Keep the same 5,000 scheduled insert/remove pairs/s for all cases.
Each trial includes 32 untimed updates and 100 untimed queries per
reader, then 512 initial and 2,048 sustained arrivals per arm.
Use 24 independent processes per condition, all permutations of
E/S/G/A in seeded order (40), steady and burst, 384 processes total.
Keep every sample. The [shapes](../../../../scripts/owner_probe.py)
cover length 65 misses at 1, 23 and 64 slots per rank, shared hits at
65, 128 and 193, plus a single 65-token hit per rank in the first
or last slot among unrelated entries at 23 slots. Four resident
ranks and a fifth transient rank. No claim about deployment frequency.

Primary comparison on steady-miss at 23 slots requires sustained
paired median G/E writer p95 at most 1.10, G/E reads at least 0.95
and second ordered S/G writer p95 above one. Check burst-miss separately.
To advance require every median G/E read ratio at least 0.95, G/E writer
p95 at most 1.10 and second ordered G/E read ratio above one on shared
65-token hits in both schedules. Use the same thresholds even on small
absolute times. Report the second and 23rd ordered ratios, S/E replication
and any A/G read medians outside 0.95–1.05 or G/A writer medians outside
0.90–1.10. Inspect lag and service p95 separately for misses. Neither
isolates lock wait. Do not combine separate percentiles by addition.

Require all six release tests, the serial token oracle and concurrent
16-rank checks on every query. No GPU or paid compute. Use the Wafer
and host measurement guides in sources.lock.json. Native scheduler,
wall-clock samples only, no frequency pinning or sanitizer coverage.
