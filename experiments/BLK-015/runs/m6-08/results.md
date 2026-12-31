# BLK-015 | Prune consecutive snapshots after a better match

**Hold the [restore patch](winner.patch) for further testing.** Skipping
short runs of snapshots improved the branched workload by 1.78×. All 540
timed processes returned the original slot, length and flags. Three of the
26 controls left more than 2% slowdown plausible. All order and drift checks
passed.

| Warm L1 selection | Baseline µs | Candidate µs | Median speedup | Second to ninth paired ratio |
| --- | ---: | ---: | ---: | ---: |
| Branched prompts, primary | 263.75 | 147.75 | 1.783× | 1.767–1.785 |
| Repeated prompt | 267.23 | 55.05 | 4.854× | 4.851–4.859 |
| Eight slots | 16.44 | 11.08 | 1.482× | 1.481–1.489 |
| Increasing lengths | 431.91 | 430.81 | 1.000× | 0.999–1.020 |
| Mismatch at token 1 | 0.1084 | 0.1078 | 1.013× | 0.976–1.080 |
| Mismatch at token 0 | 0.0982 | 0.0976 | 1.031× | 0.948–1.089 |
| Same tenant, token 0 | 0.1204 | 0.1207 | 1.001× | 0.978–1.052 |

The [previous cutoff](../m6-07/results.md) ran on every same-tenant miss.
This version advances a slice iterator only after a better match. It must
stop skipping at an equal-length snapshot if the current winner is partial.
An exact tie can still win. The iterator keeps the original slot numbering
even after a skip. The best case puts the longest exact match first. In
ascending order every snapshot can improve on the previous one. Upstream
[appends new snapshots and moves the last entry on eviction](https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell/blob/5bbc02b665ede77d5773009c64afaeedd4565dff/crates/ds-engine/src/model/prefix_cache.rs#L939-L1009),
so neither order represents all traffic.

## What changes on current upstream

The [restore loop](https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell/blob/5bbc02b665ede77d5773009c64afaeedd4565dff/crates/ds-engine/src/model/prefix_cache.rs#L2144-L2190)
is unchanged. The tail ring dropped from 256 tokens at the timing pin to
[192 tokens](https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell/blob/5bbc02b665ede77d5773009c64afaeedd4565dff/crates/ds-engine/src/model/mod.rs#L840-L844).
A 512-token snapshot with a mismatch at position 416 needs the window
starting at 288. Without saved window blocks, the 256-ring can restore 416
directly. The 192-ring can restore 288 and replay 128. With four saved
blocks both restore 416 directly. The [CPU tests](../../../../benchmarks/cpu/src/lookup/prune.rs)
check the expected decision and compare all three candidates against the
original loop on 4,096 generated states in both orders at each ring size.
Only the 256-ring was timed.

The synthetic timing fixtures omit saved window blocks. The engine
[charges each snapshot for its blocks](https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell/blob/5bbc02b665ede77d5773009c64afaeedd4565dff/crates/ds-engine/src/model/prefix_cache.rs#L859-L887).
For a 32,768-token text snapshot, 40 layers, full compression pools, a
192-token ring and no MTP, the [base charge](https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell/blob/5bbc02b665ede77d5773009c64afaeedd4565dff/crates/ds-engine/src/model/prefix_cache.rs#L1660-L1681)
is `40 × 192 × 528 + 6 × 32 × 512 × 4 + 81,920 × (288 + 68)` bytes.
Adding 256 blocks at `40 × 128 × 528` bytes each raises that from
33,611,776 to 725,671,936 bytes. The 16 GiB budget admits **23** such
fully covered snapshots, versus the 64-slot limit without blocks. This is
logical accounting. Shared blocks may occupy less physical memory.

## Next decision

Before a PR, measure the 192-ring on the server CPU with realistic block
coverage, insertion order and eviction. Include 8 and 23 fully covered
slots as well as sparse coverage. First calibrate host noise by comparing
the baseline against itself on the three short misses. Freeze an independent
trial before comparing the candidate. Keep the failed controls in this run.

[Protocol](protocol.md) · [Manifest and commands](manifest.json) ·
[Indexed pilot](indexed.json) · [Iterator pilot](final.json) ·
[All 27 comparisons](paired.json) · [Raw receipts](paired.json.gz)

Apple M6, warm synthetic data, ten fresh process pairs per workload. The
ratios describe CPU selection only. No live requests, GPU work or model
throughput measurements. Zero GPU-hours and €0 cloud cost.
