# BLK-015 | Specialize comparisons before the generic suffix loop

[The occupancy study](../m6-29/results.md) found the sparse penalty
primarily on full 512-token matches. Compare lazy L, the existing
second-block chain S and F, which handles the first two comparisons
explicitly. After the same first-block and salt checks, F credits one
block and continues if either side ends there or the second hashes
differ. Otherwise the generic loop starts with two matches. Require
identical code outside that change between the two extracted chains.
Keep hashing, sharing, lock lifetime rules, rescan cap, writer code,
64-token boundaries and strict exclusion of the final token unchanged.

Repeat the [25 occupancy cases](../m6-29/protocol.md) then the remaining
11 [second-block cases](../m6-28/protocol.md). The 01-mix and 64-mix
cases already cover sparse and short-1. Retain the same seed 23, prompts,
writer schedules and orders mapped L/Z/S to L/S/F. Each condition gets
12 fresh processes with each order twice, 432 total. No extensions.
Separate the first 512 from the subsequent 2,048 insert/remove pairs.

Primary endpoint is sustained F/S reader rate on 01-512, one reader
with one entry per rank and full 512-token matches. Require the second
ordered ratio above one. To count the sparse regression as recovered,
require F/L paired median reader rate at least 95% for both 01-512 and
01-mix. Check retention of early divergence with F/S at least 95% for
early (four readers, long prompts). For general use require F/L median
reader rate at least 95% and F writer p95 at most 110% of L in every
applicable case. Also require both long-read L/F writer p95 ordered
endpoints above one. Report second and eleventh ordered values, adverse
cases and near-resolution writer times. Do not pool across builds.

Require 22 Rust tests including one-block replacement during a lock
gap, per-rank maxima in both insertion orders and all prior unlock
checks. Check exact serial token oracle, all concurrent 16-rank vectors,
FIFO timings and reader sequences. Apple M6 CPU, integer routing metadata
only. No model or precision conversion.
