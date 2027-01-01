# BLK-015 | Keep the push loop for inline and heap storage

[The shared slice](../m6-31/results.md) eliminated short allocations but
lost throughput on full matches and long controls. Test a separate
implementation P with a local eight-hash push buffer through 576 tokens
and F's Vec::with_capacity beyond that. A macro emits F's scan for
each type. Require identical scan source after indentation and dispatch
normalization. The build may change code generation and instruction
layout. Compare paired P/F and P/L in a fresh binary. Do not pool runs
or estimate a direct causal P versus I difference.

Repeat 14 [previous cases](../m6-31/protocol.md), mapping I to P.
Keep sparse 01-512, 01-64, 01-mix, 01-group and 02-64, dense 64-mix,
short-4, loaded, early, deep, long-read and all three edge cases.
Same seed 23, six orders twice each and fixed burst schedules.
168 processes with no extensions. Separate the first 512 from the
subsequent 2,048 updates. This is a focused screen for a new variant.

Primary test is recovery of 01-512 with sustained paired median P/F
at least 95%. A gain requires the second of 12 ordered ratios above
one. Check 01-group and 02-64 against L, and 576/577 boundary behavior.
Require median reader rates at least 95% of both F and L, writer p95
no more than 110% of either in every case and both ordered long-read
L/P writer endpoints above one. Report the second and eleventh ordered
ratios. Require the same 24 Rust tests, test-only allocation counts,
serial oracle and concurrent 16-rank checks. Apple M6 CPU only.
