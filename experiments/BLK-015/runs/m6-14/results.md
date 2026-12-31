# BLK-015 | Keep prefix routing hints aligned with live cache slots

**Use the [flat slot patch](../../../../benchmarks/cpu-owners/flat.patch)
for integration testing.** The current index can report the wrong resident
branch after eviction. On the same 79,737 synthetic queries, upstream
disagreed with a live token oracle 4,367 times and the candidate agreed
every time. The stress traces intentionally reuse lengths and prefixes.
Their disagreement rate does not estimate the rate in service.

## Two small counterexamples

1. On rank 1, save 512-token A and B with the same salt. They first differ
   at offset 64. Evict B. Query A and B separately with one extra token.
   With only A resident the expected match lengths are 512 and 64.
   Upstream reports **64 and 512**.
2. Repeat with 513-token branches differing only at the last token. Both
   queries share 512 complete tokens with A. Upstream reports **0 and 0**.

[Upstream registration](https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell/blob/cdcab95dee10a9967e44dd9f575060e669bbf741/crates/ds-engine/src/model/prefix_cache.rs#L65-L104)
deduplicates entries using the last cumulative hash of complete 64-token
blocks. Removal uses just the first block, rank, length and salt. The first
case removes A's entry in place of B's. The second keeps just one entry for
two live snapshots, then removes that shared hint. Both failures occur
without a hash collision.

The [scheduler](https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell/blob/cdcab95dee10a9967e44dd9f575060e669bbf741/crates/ds-engine/src/scheduler.rs#L5537-L5579)
uses these estimates to prefer a rank with cached work and assess page
headroom. The experiment establishes incorrect routing hints. It did not
test which rank a live scheduler chooses or observe any wrong model output.

## What changed

Both snapshot insertion sites pass the rank-local slot number. The index
retains one entry per live snapshot. When the engine removes a slot and
moves the last snapshot into it, the index updates the moved entry under
the same write lock. Query code stays unchanged. Slot identity replaces the
length field. Snapshots sharing complete blocks can now use more metadata.

| Synthetic ranks × slots | Queries | Upstream disagreements | Candidate |
| --- | ---: | ---: | ---: |
| 2 × 8 | 19,964 | 326 | 0 |
| 3 × 23 | 20,163 | 1,115 | 0 |
| 4 × 64 | 19,900 | 1,125 | 0 |
| 16 × 8 | 19,710 | 1,801 | 0 |

## Cost on an Apple M6

| Operation | Baseline ns | Candidate ns | Paired speedup |
| --- | ---: | ---: | ---: |
| Empty query | 8.95 | 8.97 | 0.998× |
| Miss, 16 ranks × 64 entries | 663.49 | 667.72 | 0.993× |
| 512-token last-slot replacement | 632.41 | 495.91 | 1.275× |
| 512-token middle-slot replacement | 614.14 | 539.27 | 1.139× |
| 32,768-token last-slot replacement | 27,536.44 | 27,449.22 | 1.003× |

All 13 lower endpoints cleared the 2% slowdown threshold. An update here
includes index removal and reinsertion with distinct first blocks. The clock
excludes victim selection, moving real KV data and scheduler decisions.
The [fixed rank array](../m6-12/summary.json) and [on-demand rank vectors](../m6-13/summary.json)
also fixed the two examples but missed controls. Empty lookups took 24.83
and 10.61 ns respectively, versus approximately 9 ns upstream. The three
trials replay the same inputs and should not be pooled.

## Next experiment

In the shared-header fixture, all entries match one 64-token block and
diverge on the next. The current [owner query](https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell/blob/cdcab95dee10a9967e44dd9f575060e669bbf741/crates/ds-engine/src/model/prefix_cache.rs#L129-L159)
computes all 512 cumulative block hashes for a 32,769-token query under a
read lock. It took 27.59 µs for 4 ranks × 23 entries. Test extending the
prompt hash list only when a live entry needs another block. Recheck deep
matches, unrelated tenants, concurrent writers and empty caches. Keep this
separate from the slot fix.

[Protocol](protocol.md) · [Manifest](manifest.json) · [Observations](observations.json)
· [Raw timings](samples.json) · [All comparisons](summary.json) ·
[CPU harness](../../../../benchmarks/cpu-owners/README.md)

Single-threaded, warm, synthetic CPU trials with logical ranks and no
worker IPC. Only the index and its regression tests were compiled in
isolation. Full engine, contention and multi-GPU behavior remain unverified.
Zero GPU-hours and €0 cloud spend.
