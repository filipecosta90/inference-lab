# BLK-015 | A burst slowdown can recur on a different query order

The [original executable](../m6-17/source.json) reproduced a severe
slowdown once in 60 fresh pairs. Both plain builds have the same binary
SHA-256. Seeds 3 and 4, the original exceptions, won all 12 plain
replays. In pair 33, seed 0, lazy write p95 rose from 42.79 to 69.79 µs.
Reader throughput fell to 83,904/s from a typical 103,246/s. Pair 40,
seed 2, had a smaller loss of 33.83 to 34.88 µs. Both losses were lazy
first, two of 30 versus zero of 30 eager first. This small count cannot
establish an order effect. All pair numbers are zero based.

| Build and scheduling | Pairs | Eager / lazy write p95, µs | Lazy losses | ≥1.5× slower |
|---|---:|---:|---:|---:|
| Plain | 60 | 35.00 / 27.67 | 2 | 1 |
| Guard probes | 60 | 35.94 / 36.67 | 42 | 1 |
| Guard probes, background reader | 20 | 588.02 / 494.94 | 1 | 0 |
| Guard probes, background writer | 20 | 151.92 / 119.88 | 0 | 0 |

Times are medians of process p95s from scheduled arrival to completion.
In plain runs the median paired eager/lazy ratio was 1.26. **Guard
probes changed the comparison.** Traced lazy readers ran at 78,110/s
instead of 103,246/s. Eager rates were 30,684/s and 30,772/s.
Use guard timings only for diagnosis inside that build.

## Where the writer spent its time

In traced pair 28 (seed 4, eager first), p95 rose from 34.75 to 79.08 µs.
For the 60 lazy updates taking over 40 µs of service, 97.7% of aggregate
service went into lock acquisition and 74.8% overlapped a measured
reader hold. Writer holds accounted for 0.45% and release for 1.35%.
Overlapping reader time is part of acquisition time. The writer takes
the lock twice, once to insert and once to remove. The reader keeps
its shared guard while hashing and comparing the cached prefixes.

Across all 351 long lazy updates with normal priority, 81.1% of their
service overlapped reader holds. For 513 long eager updates it was 86.0%.
The [protocol](protocol.md) threshold of half was exceeded for both.

## Scheduling clues

In pair 28 the lazy reader began 1,963 of 3,453 lock requests on CPUs
labeled M in the device tree, 72 on E and 1,418 on P. The eager reader
was always sampled on P. The opposite loss appeared in pair 32, with
683 of 1,498 eager samples on M and all lazy samples on P. Eager p95
reached 86.21 µs versus lazy at 36.67 µs. In pair 29 both readers
spent most samples on M and both tails worsened to 99.21 / 83.00 µs.
These four slow arms clustered in time. Neither placement nor background
load was recorded for the two original outliers.

The priority controls produced predominantly E samples for the affected
thread and raised latency for both algorithms. Background QoS changes
multiple scheduling properties. It cannot isolate CPU class. Next,
repeat with lightweight sampling outside the locks, varying CPU load.

## Reproduce

Apple M6, 163,840 writes and 864,184 concurrent lookups. Four Rust tests
and 79,737 exact serial oracle queries passed per build. Every concurrent
vector matched an allowed state. Integer routing metadata only. Zero GPU
hours and €0 cloud spend. No production or end-to-end speed claim.

[Manifest](manifest.json) · [Per-pair breakdown](summary.json) ·
[Timestamp and CPU samples](samples.json.gz) · [Source hashes](source.json)

```sh
python3 -m scripts.burst_owners --verify experiments/BLK-015/runs/m6-18
```
