# BLK-015 | Does DP routing still report the resident prefix after eviction?

Audit the shared L1 owner index at cdcab95dee10a9967e44dd9f575060e669bbf741.
The scheduler uses this index to choose a rank. The answer is a hint in
complete 64-token blocks, capped to leave one prompt token. Do not infer
a KV restore or generated-token error from a routing mismatch.

Reproduce two observed failures. First, register equal-length 512-token A
and B on rank 1 with a shared first block and a difference at offset 64.
Evict B. Query each branch plus one token. Expect 512 and 64. Next, differ
only in the last token of 513. Expect 512 for both after removing B.
Compare upstream against one entry per live rank-local slot under the
same shared lock. Mirror append and swap removal. Keep the existing hash,
block size, salt partitioning and rank count. No tensor math.

Repeat the deterministic development traces, seed 17. These fixtures were
visible during design. Compare every rank against the longest common
token prefix with a live same-salt entry, rounded down to complete blocks
after the strict cap. Require zero candidate mismatches. Use the actual
index code with synthetic eviction choices at 2×8, 3×23, 4×64 and 16×8
ranks by slots. Check 4,096 inserts per trace, eviction and moved-slot
probes, mismatched salts, strict boundaries and final drain. These are
stress traces with no claim about error rates in service.

## Separate cost check

Use ten new processes per [fixture](../../../../benchmarks/cpu-owners/src/timing.rs)
with five ABBA and five BAAB orders shuffled with seed 17. Warm ten
blocks and measure fifteen. Take the median of per-operation times within
each arm across blocks. Report the median of ten paired baseline/candidate
ratios with second and ninth order statistics. Time warm lookups or a last-slot
eviction and reinsertion with distinct first blocks. Require agreement with
the expected owner vector before and after timing. Flag any lower endpoint
below 1/1.02. Report slowdowns even if the fix is correct. No extensions.
No contended locks, worker IPC, server, GPU or model execution.
