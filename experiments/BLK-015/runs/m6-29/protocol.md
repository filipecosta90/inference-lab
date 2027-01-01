# BLK-015 | Isolate table occupancy and prefix depth

[The previous run](../m6-28/results.md) found a 7.2% sparse lookup
loss for S versus lazy L and 5.6% versus paired-slice Z. Test whether
the 80% of lookups that match 512 tokens explain the loss and whether
increasing occupancy dilutes a fixed absolute penalty. Reuse all three
implementations and require identical extracted Rust modules.

Cross 1, 2, 4, 8, 16, 32 and 64 permanent entries per rank with pure
64-token divergence, pure 512-token match and the previous shuffled mix.
Four permanent ranks, 1,024-token entries sharing the queried prefix,
one reader, 513-token prompts and a fifth rank inserting then removing
128 tokens on the same independent burst deadlines. First 512 updates
separate from 2,048 sustained updates. The previous five equal labels
clamp to 20% 64 and 80% 512 tokens. At 1 and 64 slots also collapse
the four full-match labels to one prompt without changing depth order
(two), then group the same 20/80 two-prompt mix into runs (group).
This separates label/address effects from request order.

Freeze 12 randomized blocks, seed 23. Each uses one arm order and trace
seed across 25 randomly ordered conditions, all six orders twice.
300 fresh processes. No additional trials. Require the exact 16-rank
serial oracle, 18 Rust tests, all concurrent output checks, trace and
FIFO timing validation. Apple M6 CPU, integer metadata only.

## Analysis

Use sustained median paired reader ratios S/L, S/Z and writer p95
ratios L/S, Z/S with second and eleventh ordered values of 12.
Keep the prior 95% reader and 110% writer median limits versus L.
Require the sparse mixed median S/L below 0.95 and upper ordered value
below one to call the loss reproduced.

Primary attribution uses paired elapsed ns per completed lookup,
S minus L. Within each seed, predict the mixed gap from 0.2 times the
pure 64 gap plus 0.8 times the pure 512 gap. A positive full-depth gap
with both ordered endpoints above zero and a mixed residual spanning
zero supports the depth explanation. A positive residual calls for the
two-prompt and grouped controls. Report S minus Z as well. Compare
64 slots minus one at each depth. An absolute gap change with ordered
range excluding zero argues against simple dilution. Report intermediate
occupancies descriptively. Times include scheduling, checks and writes.
These contrasts cannot assign causality to machine instructions.
