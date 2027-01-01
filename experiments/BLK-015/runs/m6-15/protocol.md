# BLK-015 | Demand-driven owner lookup and shared-lock cost

The [earlier CPU study](../m6-14/results.md) found the owner index scans a
whole prompt after a single block match. Compare the slot-corrected query in
d681761e2a134bed303a4d61bde2afd5bfbbafc1 with a [lazy version](../../../../benchmarks/cpu-owners/lazy.patch)
which extends the same cumulative hashes on demand. Check byte identity
of the baseline index against the prior slot patch. Retain the same lock,
64-token blocks, allocation capacity, first-block filter and rank maxima.
No tensor math. Require exact agreement on all ranks, salts, moved slots,
strict prompt length, increasing and decreasing branch depths and the
79,737 direct token oracle queries. Stop if a decision disagrees.

## Serial latency

Primary case shared has 4 ranks with 23 snapshots each and a 32,769-token
query. Each snapshot differs at token 64. Predict two blocks suffice
instead of all 512. Require a lower paired speedup endpoint above 1.05.
Require at least 1/1.02 on all 13 controls. Include empty, unrelated and
other-salt misses, short, one entry, full-depth comparisons, a late full
hit, mixed depths, shallow entries, mixed salts and 1,048,576-token
prompts. The million-token fixtures are metadata stress cases only. The
shallow entries have distinct tails after a single shared block.

Ten fresh processes per case. Five ABBA and five BAAB orders shuffled
with seed 17. Ten warmup blocks then 15 timed blocks. Each arm uses
the median of its block means per operation. Report the median ratio and
second and ninth order statistics over ten paired processes. No pooling,
extension or promotion on failed controls.

## Writer and reader experiment

Separately run a writer with zero readers, then one or four continuous
readers on shared and deep matches. Each process runs both versions in
balanced order. A writer on rank 4 registers then removes one 128-token
entry after each 100 µs requested sleep. Use 32 warmup operations per
thread, a start barrier and 256 timed writes, recording all durations.
Every read must see the four stable ranks unchanged and rank 4 either
absent or present. Report total completed reads per elapsed second and
per-process median, nearest-rank p95 and p99 writer operation latency
including hash, allocation and both lock acquisitions. The sleep is
outside the writer timer. These are elapsed operation costs, not pure
lock wait. Ten processes and the same paired summaries. Descriptive only.
Report adverse tails and scheduling uncertainty. No live server or GPU.

[Fixtures](../../../../benchmarks/cpu-owners/src/lookup.rs) ·
[Driver](../../../../scripts/lazy_owners.py)
