# BLK-015 | Eight inline prompt hashes

[The fixed comparison](../m6-30/results.md) helped dense reads but
missed the grouped sparse and two-entry early reader floors. Test
whether removing per-hit prompt allocation recovers short queries.

Compare lazy L, fixed F and inline I. I uses a local eight-u64 array,
a filled count and a zeroed heap slice for longer prompts. F reserves
a Vec and pushes. The measured contrast includes any differences in
initialization, indexing, cleanup and generated code. Keep allocation
after the first-block miss check. Require identical implementation
outside buffer setup, writes and used length. No changes to ownership,
strict exclusion, hashing, locking or registration. CPU integers only.

Repeat all [36 cases](../m6-30/protocol.md) with L/S/F mapped to L/F/I.
Round expected prompt depth down to whole strict blocks in the harness.
This leaves all existing workloads unchanged. Add three sparse cases
with one reader and 128-token registrations. The last inline length
(576) and first heap length (577) both use 512 matching tokens, then
577 also uses a full 576-token match. At 577 the 512 match requires
hashing the ninth block to establish divergence. Compare implementations
within length. A direct timing jump cannot be attributed to storage alone.
Same seed 23, six orders twice per case, 468 fresh processes. No additional
trials. Separate the first 512 from the subsequent 2,048 scheduled updates.

Primary endpoint is sustained reader rate I/F on 01-512. Require the
second ordered ratio of 12 above one. Check recovery of 01-group and
02-64 at the 95% I/L median floor. Report all paired median ratios,
second and eleventh ordered values, and failures. Require I/L median
reader rate at least 95% and writer p95 at most 110% of L in every
applicable case. Check the same limits against F to identify costs of
the new implementation. Retain the long-read L/I writer p95 requirement
of both ordered endpoints above one. Flag near-resolution writer times.

Require all 24 Rust tests and exact 16-rank serial and concurrent checks,
FIFO timings and reader sequences. Count allocations in a separate
release test build only, using a thread-local System allocator wrapper.
Check matching prompts of every length from 1 through 1,025, misses
and bounded rescans. Require zero allocations for I through 576 tokens,
one above it on hits, and zero on misses. Expect one for F on matching
prompts over 64. Smoke checks for the three new inputs are excluded from
timings. Apple M6 CPU, no GPU or precision changes.
