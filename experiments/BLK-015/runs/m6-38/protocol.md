# BLK-015 | Isolate the per-rank bound in the eager algorithm

[Skipping redundant slots](../m6-37/results.md) helped the guarded
third scalar on full shared matches. Apply only the five added lines
in [bound.patch](../../../../benchmarks/cpu-owners/bound.patch) to the
pinned PR 10 slot index. S skips later slots if that rank already
matches every complete block before the final token. E is the original
eager algorithm. Both retain identical hashing, allocations, reads of
the lock and update logic. No conversion or model work is involved.

Use one binary, seed 38, all 24 permutations of E/C/S/A for each of
[14 shapes](../../../../scripts/owner_bound.py) and two schedules.
C repeats E, A repeats S. Each pair of identical labels uses the same
Rust match arm and independent state. E and S are the sole primary
labels. Use the same deadlines, checks and analysis as the
[calibrated campaign](../m6-35/protocol.md). 672 processes.
Require all five release tests, including the new exhaustive 0–1025
length test for salt, rank, removal, partial tails and slot order.
Require exact serial token oracle and concurrent 16-rank equality.

Lengths up to 513 use 64/128/192/256/full strict depths clamped to
full. At 32769 use 64/512/4096/16384/32768. In mixed shapes each
label accounts for 20% of the pattern. All four ranks share the full
prefix except first/last with one matching entry among unrelated
peers, and long-last where the other entries share 128 tokens.
Miss changes the first token of every query.

Primary endpoint is sustained burst-shared (193 tokens, 23 slots per
rank, four readers). Require the second ordered S/E reader ratio above
one and median writer p95 at most 110% of E. General adoption requires
at least 95% reader throughput and no more than 110% writer p95 in
each condition. Report calibration flags for either repeat with median
read ratios outside 0.95–1.05 or p95 ratios outside 0.90–1.10. Retain
all rows. Compare C against A separately to check replication.
