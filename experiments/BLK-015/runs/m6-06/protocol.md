# BLK-015 follow-up | CPU cost of save and restore decisions

The [equal-length lifecycle](../m6-04/protocol.md) still took about 13 ms with
eviction optimized. Test two independent hypotheses. Save-time exact duplicate
search can reject most late misses by checking the ends before full comparison.
Restore-time selection can skip matching blocks when computing the longest
common token prefix. The scope ends at first matching slot for saves or the
selected L1 slot, restore length, exact flag and encoder replay flag for restores.
Exclude eviction, page manipulation, transfers, allocation and model execution.

The baseline uses pinned PrefixView equality and the L1 selection loop at
prefix_cache.rs:2075–2121. The loop is identical on upstream 5bbc02b665ede77d5773009c64afaeedd4565dff
at lines 2144–2190. The comparison substitutes only the common-prefix function
at that call site. The duplicate arm uses a position search in place of the
mutable find at line 1589. No mutation occurs in either arm. Both checks use
the same slots and deterministic inputs from [lookup.rs](../../../../benchmarks/cpu/src/lookup.rs).
Use 64 resident snapshots. Prompt length is 32,768 except for short (128).
Same-length fixtures diverge at the start, near the end, before a common
trailer or at deterministic mixed offsets. Include unequal lengths, different
salts and identical tokens in the first or last slot. For restore an identical
prompt must still leave its final token for strict replay.

## Tuning history

The first two-pair pilot used a single leading token and 16 trailing tokens
for early rejection. It lost on second-token mismatches. Short restore also
regressed. The second used four leading tokens, retained a scalar fallback
for short restore inputs and added first-token, first-hit and offset controls.
Restore regressed on early misses and salt mismatches. The final pilot moved
long scans out of line and limited the save salt check to long prompts.
Use its binary SHA-256 `7290e2528f60ec4495c7581cf2cebf4898e4178bacfef950e3c4ffce84f326b8`.
Keep all three pilot archives separate. No more parameter selection.

## Decision rule

Collect ten independent fresh-process pairs per case, five AB and five BA
in seed-17 order. Warm up 20 batches and retain 30 timed batches per process.
Use the median divided by batch size. Each batch repeats the same lookup
against resident data. Batch size is recorded in every receipt. Require zero
differences in shared lengths, equality or selected results. Report all paired
ratios, median latency and second and ninth order statistics. The primary
cases are save-mixed and restore-mixed. Apply the lab rule separately to each
operation. Require a lower endpoint above 1.05 on mixed, at least 1/1.02 on
each other workload and both order and half-to-half median ratios within
[0.90, 1.10]. No dropping samples or optional extension. Pilot variation on
very fast paths and uncontrolled host load limit inference. Treat as
characterization if any control fails. The pilot informed the fixture choice.
A deployment decision requires independent traffic. No GPU or paid resources.
