# BLK-015 | Consecutive pruning with a 192-token ring

Does [the unmodified iterator patch](../m6-08/winner.patch) reduce warm L1
restore selection time on branched prompts when saved window blocks count
against the cache budget? A winner near the front may let the iterator skip
many token comparisons. Increasing lengths and misses can defeat that benefit.
The [prior trials](../m6-08/results.md) timed a 256-token ring without saved
blocks and could not rule out short-miss regressions.

## Workload

Use upstream 5bbc02b665ede77d5773009c64afaeedd4565dff. Verify its loop,
prefix policy and image comparison against the lab source pin. Compile the
selector with the upstream 192-token tail ring and 128-token window.
Match the original slot, length, exact and encoder replay flags on every
fixture and check an independent oracle for these text prompts. No rounding,
dequantization or floating-point math occurs in selection. Any mismatch
invalidates timing.

Use [the Rust fixtures](../../../../benchmarks/cpu/src/lookup/prune/occupancy.rs).
Build 32,768-token requests with distinct snapshots. Full coverage saves
every complete 128-token block. Sparse coverage saves up to 32 blocks.
Charge text-only, 40 layers, full compression pools, no MTP, at most
64 slots and 16 GiB. Model block counts without allocating KV payloads.
Before insertion, use the upstream ancestor and victim functions and
swap-remove until the new snapshot fits. Protect every fourth insert as a
user branch. Use insertion clocks and zero prior hits. Record victim IDs
and resident rows as insertion ID, tokens, blocks and bytes.

The primary is middle-23 with one exact branch in four, best at slot 12.
The same lengths put the best in slots 0 and 20 in two controls. Also test
8 slots, a maximum strict hit, increasing and decreasing lengths, late misses,
sparse replay, 40 long inserts, 64 mixed-length inserts and 64 sparse ones.
Case suffixes count inserts before eviction. Test first-token, second-token
and same-tenant first-token misses with both 23 full and 64 sparse entries.
The resident states were inspected before timing. No assumed traffic mix.

## Decision

Run the six short misses first as A/A calibration with both arms calling
the original selector. Then run all 18 cases A/B without changing the binary.
A/A is diagnostic. Keep all measurements even if noisy. No extensions.
For each case use ten fresh processes with five orders each way, shuffled
with seed 17. Within each process share the same inputs and interleave
the two arms in the assigned order for 20 warmup and 30 measured pairs of
batches. This reduces placement differences across processes compared with
the previous study. Time the indirect call and selector only. Verify each
batch's last result outside the clock. Divide each arm's median batch time
by its fixed batch count, then report the median baseline/candidate ratio
across processes with second and ninth order statistics.

Require the lower endpoint above 1.05 for the primary and at least 1/1.02
for each control. Require AB/BA and last-five/first-five median ratios
between 0.90 and 1.10 inclusive. Apply the control criteria to A/A.
A failed calibration makes the corresponding comparison inconclusive.
Any failed gate prevents promotion. Record load and thermal status.
Synthetic warm selection on one Apple CPU cannot establish server latency,
a ring-size speedup, or inference throughput. No GPU or cloud resources.
