# BLK-015 | Compute three hashes before the read lock

[Previous evidence](../m6-35/results.md) found a burst writer cost at
193 tokens. Test precomputing all three complete hashes before acquiring
a single read guard and using one scan (B) against the guarded third
scalar (T) and the PR 10 eager implementation (E). B also removes the
first-match probe in this branch and does extra hashing on early exits.
This comparison cannot isolate those changes. A repeats B through the
same compiled arm with a fresh index.

Use the [previous timing and correctness protocol](../m6-35/protocol.md)
with all 24 permutations of E/T/B/A, shuffle seed 36, 26 release tests
and [these 14 shapes](../../../../scripts/owner_before.py). Cross misses
and 64/128/192 matched tokens at length 193 with one reader at one
slot per rank, four readers at one and four at 23. Include 256 and 257
tokens with four readers and 23 slots, full strict matches. The latter
is an unchanged-path control. Four ranks plus a transient writer rank.
672 independent processes. 1,000 insert/remove pairs/s, steady or in
bursts of eight. Each arm has 512 initial and 2,048 sustained arrivals.

Primary test on burst-third-four requires the second ordered T/B
sustained paired writer response p95 ratio above one and median B/T
and B/E reader rates at least 95%. For general use require median
B reader throughput at least 95% and writer p95 at most 110% of both
T and E in every condition. Flag identical-code A/B reader ratios
outside 0.95–1.05 and B/A writer ratios outside 0.90–1.10. Keep
all rows. Synthetic Apple M6 CPU index only. No model or GPU.
