# BLK-015 | Isolate hash-extension loop structure

The [depth control](../m6-26/results.md) showed a large depth-dependent
residual even with one matching entry. Compare the real indexed chain
C against Z, the same chain walking paired prompt and guide slices,
with the third-gap full extension in a separate loop. Require identical
extracted code outside the extension loop. Retain the same shared
allocation, clone and drop, lock operations, scan cap, final rank
validation and integer hash function. Include lazy L in the same build.

Repeat all 13 [m6-24](../m6-24/protocol.md) cases, replacing H by Z.
Same seed 23, six orders twice per case, 156 fresh processes. No
optional extensions. The primary metric is sustained paired Z/C
reader throughput for four mixed readers (long-read). A second ordered
ratio above one supports a gain. Check all ordered ranges and report
the long-read writer p95 change too. Against L retain the previous
95% reader floor, 110% writer ceiling, and both ordered p95 endpoints
above parity for long-read. Keep initial and sustained windows separate.

Require the same serial oracle, all 14 Rust tests including forced
replacement, divergent branches and strict boundaries, and all
concurrent rank vectors. Interpret results as source-level contrasts,
including possible compiler and scheduling effects. This experiment
cannot attribute time to specific instructions. Apple M6 CPU only.
