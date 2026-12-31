# BLK-015 | Save and restore lookup costs

**Keep both candidates experimental.** On an Apple M6, scanning 64 warm L1
snapshots with mixed points of divergence took 159.40 µs for restore selection
and 52.74 µs for save-time duplicate detection. The candidates took 49.15 µs
and 32.42 µs respectively. These are isolated CPU decisions. No transfers,
eviction, checkpoint loading, generation or GPU work were timed. This study
is independent of the eviction patch in PR #8.

| Decision on mixed prompts | Median paired ratio | 2nd to 9th of 10 | Controls that missed the threshold |
| --- | ---: | ---: | --- |
| Select restore slot and replay range | 3.244× | 3.239–3.247 | First or second token differs, short, other salt |
| Find duplicate on save | 1.601× | 1.405–1.785 | First token differs, short, common trailer |

All 440 measured processes matched the upstream decisions. Per-slot common
lengths and equality also agreed. The harness tests salts, image divergence,
partial blocks, unequal slice lengths and mismatches at every offset through
1,025 tokens. An identical prompt in slot 63 still yields a strict partial
restore of 32,766 tokens, while the duplicate search returns the exact slot.

## Where the time goes

The [restore loop](https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell/blob/5bbc02b665ede77d5773009c64afaeedd4565dff/crates/ds-engine/src/model/prefix_cache.rs#L2150)
checks shared length against each snapshot. Comparing 256-token blocks
and resolving the first unequal block exactly helped on long shared inputs.
But a mismatch on token zero took 106.32 ns per 64-slot search versus
92.65 ns originally. The other-salt control slowed from 19.86 to 20.59 ns.
For 128-token inputs the median ratio was 1.014× but the two execution orders
differed by 84%. Short-input evidence is inconclusive.

The [save path](https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell/blob/5bbc02b665ede77d5773009c64afaeedd4565dff/crates/ds-engine/src/model/prefix_cache.rs#L1650)
checks for an identical snapshot. On long inputs, the candidate rejects
different salts, heads or tails before paying for full equality. Only full
identity can establish a hit. A miss eight tokens before the end is a best
case for a 16-token tail check. With a shared trailer, arbitrary internal
changes or a first-slot hit, there is little benefit. The first-token case
also missed the order and drift limits, despite its positive median.

Next, measure the distribution of shared lengths, equal-length misses and
slot positions on representative requests. Test skipping restore candidates
whose maximum possible length cannot beat the current selection. Preserve
exact-over-partial ties and the original winner for equal scores. Recheck
short inputs under controlled host load before proposing an upstream change.

## Evidence

[Protocol](protocol.md) · [Manifest](manifest.json) · [All ratios and decisions](paired.json)
· [Raw samples](paired.json.gz) · [Rust fixtures](../../../../benchmarks/cpu/src/lookup.rs)

Each fresh process took 20 warmup and 30 measured batches. The same prompt
and snapshots are reused within a process. OS scheduling and host load were
uncontrolled. Read the separate [initial](initial.json), [revised](revised.json)
and [final](pilot.json) pilots before interpreting the ten paired samples.
The synthetic cases informed tuning. The intervals are descriptive order
statistics, with no claim about production traffic.

Recompute the evidence from the repository root with Python 3.11 or newer.

```sh
python3 -m scripts.lookup --verify experiments/BLK-015/runs/m6-06
```
