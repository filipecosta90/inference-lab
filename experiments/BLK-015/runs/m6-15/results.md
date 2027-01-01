# BLK-015 | Hash prompt blocks only when a rank needs them

**Keep the [lazy lookup](../../../../benchmarks/cpu-owners/lazy.patch) in the lab.**
It passed all 14 serial comparisons. Writer latency improved under shared
headers but sometimes worsened with one deep reader. This is separate from
the [slot correction in PR #10](https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell/pull/10).
Both timed implementations include that correction.

## Serial lookup

With four ranks and 23 entries each, a 32,769-token query sharing just its
first 64 tokens took **27.64 µs eager and 0.232 µs lazy**. The baseline
checks the first block then recomputes 512 hashes for the strict prefix.
The candidate uses its initial hash and computes one more before all
entries diverge. It retains the mismatching prompt hash for later branches,
which may match it and require deeper work. The candidate still reserves
capacity for a full prompt. This experiment makes no allocation savings claim.

| Warm synthetic input | Eager µs | Lazy µs | Median paired ratio |
| --- | ---: | ---: | ---: |
| Shared first block, primary | 27.642 | 0.232 | 119.29× |
| Four different match depths | 29.357 | 10.219 | 2.87× |
| Divergence in last full block | 38.649 | 27.510 | 1.41× |
| Exact match in last entry | 27.779 | 16.606 | 1.67× |
| 513 tokens, shared first block | 0.748 | 0.462 | 1.62× |
| 513 tokens, first block misses | 0.131 | 0.130 | 1.01× |

Ten fresh process pairs per case used balanced ordering. The primary's
second and ninth ratios were 118.95 and 121.26. The large gains on early
divergence depend on prefix depth. Deep and full hits still compute all
required hashes. No counters were collected to attribute their gains.
The one-million-token single-query batches in the raw data approach timer
resolution on early exits. Treat those ratios as exploratory.

The direct token oracle checked 79,737 synthetic queries across 2, 3, 4
and 16 ranks. The corrected baseline and lazy code both agreed on every
rank. [Trace counts](observations.json) retain the pre-fix index as the
negative control from [the slot trial](../m6-14/results.md). Its 4,367
disagreements do not belong to either timed arm. A separate Rust test
checks mixed depths, salts, reversed insertions and strict token boundaries.

## Contended access

With four continuous shared-header readers, the writer's median p95
operation time dropped from 106.29 to 10.83 µs. With **one deep reader**,
median writer time rose from 4.54 to 13.42 µs while p95 fell from 41.06 to
19.44 µs. That adverse median motivated an [independent interval study](../m6-16/results.md).

The writer registers and removes a transient 128-token entry. Times
include hashing, allocation and both lock acquisitions. The readers
check each answer against the two legal states. Measurements use an
Apple M6 and isolated Rust code. No CUDA, worker IPC, server traffic,
model output or end-to-end inference measurements. Zero GPU-hours and €0 cloud spend.

[Protocol](protocol.md) · [Manifest](manifest.json) · [All ratios](summary.json)
· [Raw data](samples.json.gz) · [Reproduction](../../../../benchmarks/cpu-owners/README.md)
