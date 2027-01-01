# BLK-015 | Check the second block before releasing the read lock

[The paired-slice chain](../m6-27/results.md) lost reader throughput
when only 64 tokens matched. Test whether hashing through block two
under the first guard recovers those reads while preserving the mixed
writer gain. Compare lazy L, paired-slice Z and S (Z plus this check).
After the same first-block and salt gate, S hashes a second complete
block if present in the strict prompt. It compares it during the scan
and only releases the guard to extend beyond those two blocks. S can
hash one extra block when only one-block entries match. Require equal
extracted implementation text elsewhere. Keep the three-rescan bound.

Use all 13 [previous cases](../m6-24/protocol.md) with L/Z/S, seed 23,
each of six orders twice per case in 156 fresh processes. No additional
trials. Separate the first 512 from the subsequent 2,048 scheduled writes.
Primary outcome is sustained early reader throughput with four readers.
Require the second of 12 ordered paired S/Z ratios above one. Report
medians and second and eleventh ordered ratios for all cases. For S vs L
require sustained paired median reader rate at least 95% and writer
arrival-to-completion p95 at most 110% in each applicable case, plus
both ordered L/S p95 endpoints above one in long-read. Report failures.

Require the full 16-rank token oracle, every concurrent rank check and
18 Rust tests. Count test-only unlocks in Z and S for second-block
divergence, a later deep match and every length from 64 to 193 inclusive.
Check interleaved eviction, salt, bounded rescans and fast misses. Apple
M6 CPU and integer metadata only. No model or precision conversion.
