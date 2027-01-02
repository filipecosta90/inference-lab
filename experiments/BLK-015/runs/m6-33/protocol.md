# BLK-015 | Allocate the prompt vector only for a third block

[The local push buffer](../m6-32/results.md) helped early divergence
but lost 26.1% on sparse 512-token matches. Compare deferred D against
fixed F and lazy L in one build. Keep the first two hashes in scalars.
Only if a same-salt entry matches both and a complete third block exists
on both sides, release the read guard and reserve the vector once.
Seed it with the first two hashes and use F's existing push loop, rescan
bound and final rank validation. The contrast includes branch and
allocation placement changes. Integer metadata only.

Repeat all [36 fixed cases](../m6-30/protocol.md), mapping L/S/F to
L/F/D. Add four sparse boundary cases with one reader, 1,024-token
entries and 128-token registrations. The pair of numbers in the name
gives prompt and matched length. Test 192/128 and 193/64 without
allocation, then 193/128 and 193/192 with one allocation. The last
token is excluded. In 193/128 the third block must be compared even
though it fails. Use seed 23, independent burst deadlines, six arm
orders twice per case, 480 fresh processes. No additional trials.
Separate the first 512 from the subsequent 2,048 scheduled updates.

Primary endpoint is sustained paired D/F reader rate in 01-64
(one entry per rank, 513-token prompt). Require the second of 12
ordered ratios above one. To preserve full-match performance require
01-512 D/F median at least 95%. Check sparse mixed and grouped reads,
02-64, all boundaries and long prompts. Require median D reader rate
at least 95% and writer p95 at most 110% of both F and L for every
applicable case. Also require both ordered long-read L/D p95 endpoints
above one. Report second and eleventh ordered values, failed controls,
and timings near clock resolution. No pooling with earlier builds.

Require 24 release Rust tests, including test-only thread-local allocation
counts for full matches of lengths 1 through 1,025, 32,769-token prompts
with early divergence or short entries, misses and repeated handoffs.
Require zero vector allocations until a third block comparison and
exactly one thereafter. Verify all 16 ranks for serial oracle and
concurrent traces, reader sequences and FIFO writer timings. Exclude
boundary smoke checks. Apple M6 CPU only. No model or GPU execution.
