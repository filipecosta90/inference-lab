# BLK-015 | Shorter read locks during sustained bursts

**Writer p95 fell from 36.21 to 2.29 µs** when lazy hashing used an
immutable ownership snapshot with one mixed-depth reader and two
competing CPU tasks. All 12 paired processes favored the snapshot.
The median paired latency ratio was 16.89× [14.96, 21.10]. The reader
rate rose from 84,668 to 93,526/s (1.106× paired). Queued arrivals
fell from 49.07% to 0.76%. These are CPU index measurements only.

The [snapshot patch](../../../../benchmarks/cpu-owners/snapshot.patch)
on top of [lazy hashing](../../../../benchmarks/cpu-owners/lazy.patch)
clones one Arc under the read guard. Lookup uses that consistent view
after dropping the guard. If readers still own the old vector, a writer
copies the entry list under its write lock. Existing token-block hashes
and salts stay shared. This can increase memory use and mutation cost.
No peak-memory or allocation measurements were collected.

## First window and continued traffic

E is eager, L is lazy and S is lazy with a snapshot. All times are
medians of process p95s from scheduled arrival to completion, in µs.
Each cell covers 12 processes balanced over six orders. The first 512
writes follow warmup. The next 2,048 use the same uninterrupted reader
threads, index and schedule. The last column is the median paired S/L
reader throughput. A ratio above one favors S in both ratio columns.

| Workload | Other CPU tasks | First E / L / S | Sustained E / L / S | Sustained L/S time | S/L reads |
|---|---:|---:|---:|---:|---:|
| Equal, 1 reader | 2 | 41.71 / 36.65 / 2.27 | 40.79 / 36.21 / 2.29 | 16.89 | 1.106 |
| Equal, 1 reader | 1 | 86.06 / 55.35 / 2.31 | 82.62 / 53.40 / 2.27 | 25.02 | 1.144 |
| Equal, 1 reader | 0 | 34.87 / 27.75 / 2.38 | 34.58 / 27.96 / 2.40 | 11.71 | 1.012 |
| Short-heavy, 1 reader | 0 | 29.79 / 27.46 / 6.23 | 29.54 / 27.42 / 3.69 | 7.38 | 1.010 |
| Deep only, 1 reader | 0 | 39.36 / 28.75 / 1.83 | 39.25 / 28.73 / 1.98 | 14.65 | 1.009 |
| Equal, 4 readers | 0 | 251.02 / 97.42 / 7.71 | 250.33 / 89.31 / 9.40 | 9.80 | 1.100 |
| Equal, 4 readers, jitter | 0 | 113.73 / 73.04 / 5.00 | 117.52 / 70.15 / 2.75 | 26.05 | 1.944 |
| Writer only | 0 | 0.167 / 0.167 / 0.167 | 0.167 / 0.167 / 0.167 | 1.00 | — |

The [protocol](protocol.md) gates passed. All 84 active sustained
comparisons favored S over L for p95. Writer-only p95 was close to
clock resolution. Equal medians do not establish equal overhead.

## Does running first still matter?

Primary workload by position, four processes per cell, first window
then sustained p95. The large first-position difference for eager
persisted into the later period. Discarding an initial window alone
does not remove order sensitivity.

| Position | E | L | S |
|---|---:|---:|---:|
| First | 78.73 → 68.79 | 38.17 → 36.40 | 2.29 → 2.10 |
| Second | 39.94 → 40.85 | 36.54 → 36.15 | 1.96 → 2.06 |
| Third | 41.63 → 40.08 | 36.63 → 36.25 | 2.31 → 2.40 |

L lost to E once in six trials where L ran earlier and zero of six
when it ran later in each phase. S had zero losses to L in either
order in both phases. Each position has few observations and no CPU
samples. These measurements cannot establish the exact scheduling
of the [original two outliers](../m6-17/results.md).

## Scope and evidence

All active prompts were 32,769 tokens long, including short matches.
Each writer registered and removed a 128-token entry against 92 resident
entries. Check actual short prompts, misses, longer registrations and
different occupancy before generalizing the result.

Apple M6, 96 processes, 737,280 writes and 8,899,232 concurrent queries.
Six Rust tests passed. All three implementations passed 79,737 exact
serial token queries each. Concurrent vectors matched permitted states
across all 16 ranks. A separate test checks an old view across removal
and replacement. These tests do not prove linearizability. Integer
routing metadata only, zero GPU-hours and €0 cloud spend.

[Manifest](manifest.json) · [Raw samples](samples.json.gz) ·
[Process and paired summaries](summary.json) · [Source hashes](source.json)

```sh
python3 -m scripts.sustained_owners --verify experiments/BLK-015/runs/m6-21
```
