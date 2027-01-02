# BLK-015 | Direct one-block scan with the first hash

[The isolated bound](../m6-38/results.md) lost throughput on one
block. Compare E with the bound plus [first.patch](../../../../benchmarks/cpu-owners/first.patch)
as S. On lengths 65–128, use the already computed hash and one read
guard, without a separate probe, allocation, second hash or per-rank
limit check. C repeats E and A repeats S. Test the combined candidate
against E, without inferring the isolated cost of any one removed step.

Reuse the previous permutation, correctness and analysis rules with
seed 39, 192 processes and 5,000 scheduled pairs/s. Steady gaps are
200 µs. Bursts use 1,530 µs then seven 10 µs gaps. The rate differs
from the older campaign. Four readers and 23 slots per rank. Check
full matches at lengths 65, 128 and 193 plus first-block misses at 65.
The three-block case checks retention of the earlier improvement.

Primary endpoint is burst-one-block, with second ordered S/E reader
ratio above one and median writer p95 at most 110% of E. Require all
sustained reader medians at least 95% of E and p95 at most 110% of
E. Flag both duplicate pairs outside 0.95–1.05 for reads or 0.90–1.10
for writer p95. This is a focused screen. Require broader replication
before recommending adoption.
