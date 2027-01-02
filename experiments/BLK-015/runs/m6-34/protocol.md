# BLK-015 | Third scalar for exactly three strict blocks

[The deferred chain](../m6-33/results.md) lost 30.6% against lazy on
a 193-token query with two matching blocks. Compare lazy L, deferred
D and T, which handles three complete strict blocks under the read
guard. Excluding the final token makes lengths 193 through 256
eligible. Hash the third block into a scalar at most once, only when
a same-salt entry matches both preceding blocks and has a third.
Require the extracted implementation to be unchanged elsewhere.

Repeat all 40 previous cases with L/F/D mapped to L/D/T. Add eight
cases identified by prompt length, matched depth, slots per rank and
reader count. Cover 256 and 257 tokens, one and four readers and
larger tables. Same seed 23, independent burst arrivals, 128-token
registrations on the added cases, all six orders twice per case.
576 fresh processes, no extensions. Boundary smoke trials excluded.
Report first 512 separately from subsequent 2,048 scheduled updates.

Primary endpoint is sustained paired T/D reader throughput for
edge-193-128. Require the second ordered ratio above one. Check
edge-193-192 too. Recovery requires both cases at or above 95% of L
on paired median throughput. For general use require every applicable
paired median reader rate at least 95% and writer p95 at most 110%
of both references. Report second and eleventh ordered ratios of 12,
including failures and near-resolution timings. Require both L/T
long-read writer p95 endpoints above one.

Require 25 release Rust tests, including no unlock and no allocation
at 193 through 256, strict tails, branch order, rank maxima, tenant
isolation, replacement during an unlock on longer inputs and bounded
rescans. Require exact serial oracle, all 16 concurrent ranks, reader
sequences and FIFO writer timings. Apple M6 CPU, integer metadata,
no model execution, GPU hours or precision conversions.
