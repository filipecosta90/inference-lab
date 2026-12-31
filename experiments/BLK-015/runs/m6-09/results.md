# BLK-015 | L1 restore with a 192-token ring

**The iterator patch passed the local CPU trial.** On the primary branched
prompt, with 23 fully covered snapshots and the winning match in slot 12,
the median selector cost fell from 105.54 to 98.27 µs. The median paired
speedup was 1.074×. The second and ninth paired ratios were 1.073 and 1.075.
All 17 controls and six baseline-against-baseline checks passed.

This tests [the existing pruning patch](../m6-08/winner.patch) against
[upstream selection](https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell/blob/5bbc02b665ede77d5773009c64afaeedd4565dff/crates/ds-engine/src/model/prefix_cache.rs#L2144-L2190)
with the **same 192-token ring** on both sides. The previous study used
different prompts, coverage and process scheduling. The difference between
studies cannot be attributed to changing the ring size.

## Where it helps

| Workload | Resident slots | Baseline µs | Pruned µs | Paired speedup |
| --- | ---: | ---: | ---: | ---: |
| Branched, winner at 0 | 23 | 102.72 | 99.38 | 1.036× |
| Branched, winner at 12 | 23 | 105.54 | 98.27 | 1.074× |
| Branched, winner at 20 | 23 | 99.90 | 93.02 | 1.074× |
| Branched, smaller cache | 8 | 34.32 | 30.89 | 1.111× |
| Repeated prompt, strict hit at 11 | 23 | 103.24 | 51.60 | 2.001× |
| After 40 long inserts | 23 | 113.73 | 109.96 | 1.034× |
| After 64 mixed-length inserts | 45 | 111.55 | 85.79 | 1.300× |
| Mixed lengths, sparse blocks | 64 | 156.77 | 119.68 | 1.310× |
| Partial hit needing replay | 23 | 157.47 | 157.49 | 1.000× |
| Increasing lengths | 23 | 156.37 | 156.38 | 1.000× |
| Decreasing lengths | 23 | 157.04 | 6.88 | 22.842× |

The candidate skips a consecutive run only when the winner changes. A
longer snapshot forces comparison to resume even if that snapshot ultimately
loses. For example, the slot-zero winner has 32,640 tokens. Slot one is
shorter, but slot two has 32,720 tokens, so the scan resumes there.
The repeated prompt leaves every remaining slot ineligible. Decreasing
lengths are a best case. Increasing lengths leave nothing to skip.

## Occupancy and correctness

Full coverage includes one saved block per complete 128 tokens. Each
32,768-token text snapshot costs 725,671,936 logical bytes under the
[engine accounting rules](https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell/blob/5bbc02b665ede77d5773009c64afaeedd4565dff/crates/ds-engine/src/model/prefix_cache.rs#L859-L887)
with 40 layers and MTP off. The 24th exceeds 16 GiB. With mixed lengths
and at most 32 saved blocks, the 64-slot limit binds first.

The Rust setup uses the original ancestor and eviction functions. An
[independent replay](../../../../scripts/occupancy.py) using rational scores
reproduced all 17 and 19 evictions, resident slot order and peak charges.
The slot, length, exact and replay flags agreed across all 240 process
pairs and the fixture oracle. On the sparse replay case, a mismatch at
32,672 required restoring 32,544 tokens and replaying 128.

## Short misses and limitations

Interleaving batches within each process kept the six A/A median ratios
between 0.999 and 1.001. The slowest relative control was a second-token
miss across 64 sparse entries. The paired median was 0.994×, a 0.6%
slowdown. Its lower endpoint of 0.989 cleared the 0.9804 threshold.
All order and drift ratios passed. No thermal warnings were reported.

These are warm synthetic requests on one Apple M6. Block counts model
logical occupancy. KV payloads, transfer time, eviction and cache creation
are outside timing. No production request frequencies or prior hits are
assumed. Test the actual server CPU and a representative request trace before
estimating inference latency. This run used zero GPU-hours and €0 cloud spend.

[Protocol](protocol.md) · [Manifest](manifest.json) · [All comparisons](summary.json)
· [Resident rows and victims](checks.json) · [Raw receipts](raw.json.gz)

```sh
python3 -m scripts.occupancy --verify experiments/BLK-015/runs/m6-09
```
