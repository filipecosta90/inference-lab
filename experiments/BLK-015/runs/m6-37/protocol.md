# BLK-015 | Skip later slots after a complete match on a rank

The precomputation study lost reader throughput on misses. Preserve the
guarded third scalar T and add one condition in its three-block loop
(R). After a rank reaches 192 tokens, no later slot can increase its
maximum. Check that bound before checking salt or following the hash
pointer. Registration rejects ranks outside the 16-element vector.
Compare with the eager reference E and use A as a repeat of R.

Follow [the calibrated design](../m6-36/protocol.md) with E/T/R/A,
26 Rust tests, seed 37 and [these shapes](../../../../scripts/owner_rank.py).
Four ranks, each with a matching entry at the first, middle or last
slot among entries which diverge at token zero, or first or last among
entries diverging after 128 tokens. Also include all matching, all
missing, sparse, dense and partial-match controls. Each 193-token query
excludes the last token. The equal-label mixtures request 64/128/192
tokens in a 20/20/60 split. Every query checks all 16 ranks including
the transient 128-token registration. Keep all 24 permutations and
all 672 processes, steady and burst arrivals at 1,000 pairs/s.

Primary outcome on burst-shared (four readers, 23 entries per rank)
requires the second ordered sustained R/T reader ratio above one and
median writer p95 at most 110% of T and E. For adoption require median
reader rate at least 95% and writer p95 at most 110% of both T and E
for every shape and arrival pattern. Report median A/R read ratios
outside 0.95–1.05 and R/A p95 outside 0.90–1.10. This CPU microbenchmark
does not estimate the frequency of these insertion orders in service.
