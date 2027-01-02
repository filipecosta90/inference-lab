# BLK-015 | Multi-rank admission plan

See [fresh allocator results](runs/m6-42/results.md) and the
[warm allocator and eviction study](runs/m6-43/results.md).
The original design follows.

[Restoring the miss probe](runs/m6-40/results.md) removed the sustained
writer penalty seen on one-block misses. [Mixed hits and misses](runs/m6-41/results.md)
gave a 15.7% throughput gain in the four-reader primary case. The steady
193-token mixed result was close to parity. Both studies measured the
owner lookup in isolation.

## Upstream compatibility

The [upstream scheduler at c405fda](https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell/blob/c405fdab9cf131c1b3ef79232086cc304656bf55/crates/ds-engine/src/scheduler.rs#L5557-L5669)
uses the result for multi-rank admission with a runner. A matching
rank may lack slots, be too busy or have too little KV space. Without
an eligible match, a text request can pay for a separate short hash
and batch-affinity lookup. The benefit depends on those decisions
and how much of admission time belongs to the owner query.

The [compatibility check](../../scripts/check_owner_probe.py) applies
the rank bound and guarded first-hash scan to this second pin in a
temporary directory. It compares both query functions byte for byte
with the m6-40 versions and builds the newly extracted indices. After
the m6-40 manifest's dependency fetches, run

```sh
git -C .cache/upstream fetch origin c405fdab9cf131c1b3ef79232086cc304656bf55
python3 -m scripts.check_owner_probe
```

All six release tests and the serial oracle passed locally. This checks
only the CPU index. No full engine, device, model or scheduler timing
was performed on that revision.

## Proposed experiment

**Hypothesis.** Under single-reader admission, guarded hash reuse cuts
the time from free-rank filtering through slot selection by at least
5% on short mixed requests. A smaller effect would weaken the case for
adding a specialized path. The earlier CPU studies cannot answer this.

1. Extract the pinned [slot and batch hash helpers](https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell/blob/c405fdab9cf131c1b3ef79232086cc304656bf55/crates/ds-engine/src/scheduler.rs#L5312-L5376)
   and the rank-selection block. Compare eager, guarded one-block
   reuse alone, the per-rank bound alone, and both together. This
   separates the two patches and tests whether either is unnecessary.
2. Start with one reader, four ranks, 23 slots per rank, 65-token
   requests and equal first-block hits and misses. Replay identical
   pre-generated inputs and reset the pool and affinity map per batch.
   Use multiple token prefixes. Include empty, distinct and equal salt
   keys, plus images that disable batch hashing. Label frequencies as
   synthetic. Record which cases take each branch.
3. Sweep 64/65, 128/129, 192/193, 513 and 32,769 tokens. Include short
   partial matches, an unavailable best rank, load and KV rebalancing,
   only a final-slot match, cold requests and warm batch affinity.
   Include a single-rank bypass control. Test fixed state first, then
   repeat the winner with independently scheduled writes at 1,000 and
   5,000 pairs/s. Keep writer timing separate from admission timing.
4. Require exact agreement on all 16 owner hints, chosen and actual
   ranks, popped slot, fallback decisions, updated pool, load counters
   and affinity map at each step. Compare against both eager behavior
   and an independent token-level oracle. No floating-point conversion.
5. Freeze seeds, batch sizes and the final design in a run protocol
   before timing. Use 24 fresh processes covering all four-arm orders,
   separate warmup and a duplicate-code calibration run. Report paired
   medians and second and 23rd ordered ratios, all failures and raw
   samples. Primary success requires a median candidate/eager time
   ratio at most 0.95 and the 23rd value below one. Reject any median
   time regression above 5% or writer p95 regression above 10%.
   Repeat on a second CPU before considering a general recommendation.

This plan requires no GPU. Reassess the PR only after reviewing the
admission results, including the negative cases and calibration.

See the [next allocator study and panel decision](next/README.md).
