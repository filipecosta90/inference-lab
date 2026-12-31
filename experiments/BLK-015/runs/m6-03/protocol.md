# BLK-015 stateless eviction comparison

## Hypothesis and implementation

The high-turnover gain in m6-01 came with first-fill work in m6-02.
Test whether keeping the original insert, remove and victim-selection paths
but changing only `compute_shorter_ancestors` improves the CPU eviction trace.
Capture the full Rust function in [common.rs](../../../../benchmarks/cpu/src/eviction/common.rs).
The lab driver can also [generate and test](../../../../scripts/prefix_patch.py)
the exact patch against the pinned policy. The build remains CPU-only.

At 8 to 64 snapshots sort a 64-slot scratch array by length, leaving stored
positions unchanged. Use the shortest snapshot as a reference. When salts
match across the set, prove the common token prefix by reducing the verified
length after each comparison. Locate a mismatch in 256-token chunks, then
find its exact offset within the chunk. A shorter candidate is an ancestor
only if salts, all remaining tokens and the whole covered image history agree.
The first such match in descending length order is maximal. Equal lengths
are ineligible. A zero-length ancestor has the same output value as no match.
A partial ordering of equal-length candidates cannot change the length.
Mixed salts disable common-token elision. For fewer than eight or more than
64 snapshots retain the upstream scan. There is no persistent index.

## Tuning history and workloads

The three initial two-pair tuning runs at
`e5c690275fb88762634b6d9bea768bf861ebb04d` rounded the shared length down to
a block boundary on mismatch. The six baseline/candidate ratios for divergence
at token index 1 were 0.986, 0.970, 0.947, 0.983, 0.966 and 0.978.
Treat this as a negative tuning result. Preserve the tuning archives. The
revision finds the exact common length, and also retains the original scan
for small sets. Discard none of the observations. Keep both tuning and
pilot timings out of confirmation.

Use the five m6-01 fixtures and the same timing boundary. Every fresh process
runs the complete 1,000-mutation Rust trace, including initial fill and
evictions. Timing excludes fixture generation, oracle, final serialization
and teardown. Logical footprint must be within 16 GiB. Keep every victim,
slot order and ancestor length identical to pinned upstream. Check each
mutation outside timing. Only the eager validation oracle maintains masks.
Both measured arms allocate the same vector payloads. The candidate uses
a 64-element scratch array, 512 bytes on arm64, plus sorting internals.

The initial four extra cases use 32,768 + 2 × ((397 × id + 83) mod 541)
tokens. Early and late vary one token by id at index 1 or 32,179.
Mixed splits off one family at index zero and divides the set into six
branches at 19,803. Tenants rotate three cache salts. Two new workloads
use 2 × ((331 × id + 7) mod 541) tokens added to 128 for short nested
prompts or 4,096 for siblings. Siblings branch at index 39 and have a
unique later change at 300 + id mod 120. Every extra case has capacity
64. These are deterministic stress tests. Public request distributions
and inference throughput are outside the claim.

## Confirmation decision

Use the revised implementation at `393b2cd9058d28b3d8132bb3a04db87ea80aa4c6`.
Require the same binary across three separate two-pair pilots and the
confirmation, SHA-256 `0b076e49d26b0f2cb9123dcfb97db26108209a2ae4cbd6e12dc7275e73c41876`.
Apply the [m6-01 decision rule](../m6-01/protocol.md) to all eleven cases.
Use 10 fresh process pairs per case, five AB and five BA in seed-17 order.
The second smallest paired baseline/candidate ratio must exceed 1.05 on
nested64 and be at least 1/1.02 on every other case. Require the AB/BA
and late-half/early-half median ratios within [0.90, 1.10] on all traces.
Inspect the sequences for persistent drift and dependence. Instability or
implausible independence makes the comparison inconclusive. The interval
is per trace and conditional, with no simultaneous coverage claim.
No optional sampling or removal of outliers. No GPU or paid resources.

Across the six revised pilot pairs the largest absolute relative median
difference between orders was under 1.4%, and between halves under 1.2%.
The first two nested64 ratios (7.987 and 8.995) varied more than the next
four (8.528 to 8.547). There was no persistent drift on the primary trace.
Siblings showed a small consistent ordering difference. Inspect it again
during confirmation. Retain all data, including the first pair. Every arm
starts a fresh process. Residual host effects cannot be excluded.
