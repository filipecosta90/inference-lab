# BLK-015 | Mixed prefix depths with independently scheduled writes

**Lazy hashing reduced p95 write response by 37.3%** in the primary
case with four readers, equal prefix weights and variable arrivals
averaging 100 µs apart. It won all ten pairs. The median paired ratio
was 1.56×, with second and ninth ratios of 1.52 and 1.63.
The [protocol](protocol.md) fixed the decision rule before measurement.

| Primary measurement | Eager | Lazy |
|---|---:|---:|
| Arrival to completion, median | 37.73 µs | 29.90 µs |
| Arrival to completion, p95 | 114.40 µs | 71.73 µs |
| Arrival to completion, p99 | 127.73 µs | 83.85 µs |
| Start to completion, p95 | 111.94 µs | 71.13 µs |
| Arrivals behind an unfinished write | 17.38% | 7.62% |
| Reader lookups per second | 66,883 | 205,648 |

Both service time and queueing improved. The median paired reader rate
rose 3.07×. Readers ran continuously, so faster readers completed more
queries. Both arms received the same write deadlines and per-reader
query cycles. No-reader p95 stayed around 0.17 µs.

## Exceptions and earlier findings

- In 29 of 30 mixed-depth cases, both p95 ratio endpoints exceeded one.
  **One reader with equal weights and bursts was inconclusive.** In
  zero-based pairs 3 and 4, lazy p95 rose to 65.33 and 71.46 µs from
  35.42 and 35.17 µs. Both ran lazy first. Service p95 also rose, to
  53.33 and 50.38 µs. The other eight pairs favored lazy. Keep all ten.
- With one deep reader, median write response fell from 21.54 to 15.08 µs
  at 100 µs spacing and from 22.83 to 15.35 µs at 150 µs. The earlier
  [fixed-sleep regression](../m6-16/results.md) did not recur here.
  The previous writer slept after each update and often overslept.
  Absolute deadlines and busy waiting change both load and scheduling.
  This experiment cannot identify the cause of the earlier slowdown.
- With four deep readers, the arm medians were slightly worse for lazy
  at 150 µs and under bursts. Paired median-response ratio intervals
  spanned one in both cases. Their p95 results favored lazy.

## Evidence and limits

All 450 paired processes completed all 460,800 scheduled register/remove
cycles. Every one of 5,275,848 concurrent queries returned an allowed
16-rank vector. The transient rank may be present or absent during a
query. The test does not prove linearizability. Both implementations
passed 79,737 serial token-oracle checks, and four Rust tests passed.
No changes to model arithmetic, precision or the upstream checkout.

The experiment used synthetic arrivals and prompts on one Apple M6
with OS-controlled CPU placement. It measured CPU routing metadata.
The numbers do not estimate model throughput, serving latency or GPU
performance. Cloud spend was €0 and GPU time was zero.

Keep lazy hashing experimental. Investigate the two burst slowdowns
by recording lock wait, lock hold time and CPU placement in a separate
diagnostic run. Validate with representative arrival and depth traces
before recommending a serving change.

## Full comparison

Each time and queue percentage shows eager / lazy, taking medians of
ten process values per arm. Times are µs from scheduled arrival to
completion. P95 ratios show the median [second, ninth] paired ratios.
Reader ratios compare lazy to eager. Ratios above one favor lazy.
The control labeled idle has no readers. Other than the primary case,
these are descriptive comparisons.

| Mix | Readers | Gap | p50 | p95 | p95 ratio | p99 | Queued % | Reader ratio |
|---|---:|---|---:|---:|---:|---:|---:|---:|
| equal | 1 | 50 | 17.33 / 11.40 | 34.46 / 27.15 | 1.27 [1.22, 1.30] | 39.88 / 29.23 | 0.00 / 0.00 | 3.41 |
| equal | 1 | 100 | 18.04 / 11.58 | 34.85 / 27.71 | 1.25 [1.19, 1.29] | 39.65 / 29.94 | 0.00 / 0.00 | 3.39 |
| equal | 1 | 150 | 17.71 / 11.52 | 34.90 / 27.94 | 1.26 [1.19, 1.30] | 40.00 / 30.62 | 0.00 / 0.00 | 3.39 |
| equal | 1 | jitter | 17.54 / 11.54 | 35.06 / 27.62 | 1.28 [1.22, 1.28] | 39.77 / 30.58 | 0.98 / 0.39 | 3.40 |
| equal | 1 | burst | 15.96 / 9.79 | 35.25 / 28.02 | 1.27 [0.54, 1.30] | 40.60 / 30.48 | 58.01 / 42.38 | 3.37 |
| equal | 4 | 50 | 42.19 / 29.17 | 120.21 / 66.69 | 1.84 [1.63, 2.06] | 159.81 / 80.08 | 38.09 / 11.04 | 2.81 |
| equal | 4 | 100 | 38.00 / 32.42 | 113.54 / 73.62 | 1.55 [1.49, 1.59] | 125.88 / 82.94 | 8.59 / 0.10 | 2.81 |
| equal | 4 | 150 | 40.19 / 33.23 | 118.50 / 74.19 | 1.60 [1.52, 1.63] | 129.08 / 85.77 | 0.20 / 0.00 | 3.01 |
| equal | 4 | jitter | 37.73 / 29.90 | 114.40 / 71.73 | 1.56 [1.52, 1.63] | 127.73 / 83.85 | 17.38 / 7.62 | 3.07 |
| equal | 4 | burst | 72.60 / 39.52 | 239.46 / 93.85 | 2.67 [1.95, 3.10] | 330.35 / 135.58 | 85.16 / 80.18 | 3.18 |
| short | 1 | 50 | 15.69 / 11.17 | 29.29 / 27.81 | 1.05 [1.01, 1.10] | 36.77 / 30.46 | 0.00 / 0.00 | 10.74 |
| short | 1 | 100 | 16.02 / 10.31 | 29.83 / 27.46 | 1.09 [1.07, 1.11] | 37.19 / 29.60 | 0.00 / 0.00 | 10.78 |
| short | 1 | 150 | 15.88 / 10.17 | 30.52 / 27.88 | 1.08 [1.06, 1.17] | 38.90 / 30.54 | 0.00 / 0.00 | 10.75 |
| short | 1 | jitter | 16.12 / 9.88 | 30.06 / 27.52 | 1.09 [1.07, 1.10] | 37.60 / 29.96 | 0.59 / 0.20 | 10.76 |
| short | 1 | burst | 14.75 / 7.58 | 29.69 / 26.98 | 1.11 [1.07, 1.13] | 37.54 / 29.31 | 55.47 / 36.23 | 10.66 |
| short | 4 | 50 | 37.69 / 26.12 | 105.67 / 48.46 | 2.17 [1.95, 2.50] | 128.15 / 71.17 | 38.67 / 4.49 | 9.25 |
| short | 4 | 100 | 38.15 / 29.83 | 104.31 / 58.48 | 1.78 [1.70, 2.04] | 114.21 / 74.50 | 7.32 / 0.00 | 8.85 |
| short | 4 | 150 | 35.92 / 31.00 | 104.35 / 58.06 | 1.80 [1.62, 1.97] | 112.73 / 71.38 | 0.00 / 0.00 | 9.19 |
| short | 4 | jitter | 34.15 / 27.31 | 102.58 / 54.73 | 1.88 [1.80, 1.94] | 117.27 / 70.38 | 14.06 / 4.49 | 9.22 |
| short | 4 | burst | 73.77 / 26.88 | 249.50 / 67.65 | 3.70 [3.21, 4.48] | 336.98 / 86.52 | 84.67 / 73.05 | 10.06 |
| long | 1 | 50 | 19.04 / 13.40 | 37.81 / 27.98 | 1.34 [1.32, 1.39] | 40.10 / 29.58 | 0.10 / 0.00 | 1.72 |
| long | 1 | 100 | 20.48 / 14.79 | 38.48 / 28.48 | 1.34 [1.34, 1.38] | 41.83 / 31.42 | 0.00 / 0.00 | 1.71 |
| long | 1 | 150 | 20.62 / 15.02 | 39.10 / 28.56 | 1.37 [1.34, 1.44] | 42.06 / 31.54 | 0.00 / 0.00 | 1.70 |
| long | 1 | jitter | 20.67 / 14.77 | 38.79 / 28.44 | 1.36 [1.34, 1.38] | 41.08 / 31.33 | 1.56 / 0.39 | 1.71 |
| long | 1 | burst | 18.44 / 13.08 | 39.06 / 28.44 | 1.37 [1.34, 1.39] | 42.44 / 31.23 | 62.50 / 52.15 | 1.70 |
| long | 4 | 50 | 54.27 / 35.21 | 177.92 / 92.10 | 1.97 [1.87, 2.20] | 231.19 / 108.83 | 52.83 / 27.83 | 1.63 |
| long | 4 | 100 | 43.88 / 35.58 | 129.23 / 94.81 | 1.36 [1.31, 1.40] | 139.40 / 108.44 | 12.89 / 3.52 | 1.61 |
| long | 4 | 150 | 42.75 / 36.04 | 132.12 / 98.62 | 1.34 [1.32, 1.36] | 140.40 / 105.48 | 0.10 / 0.00 | 1.58 |
| long | 4 | jitter | 43.25 / 33.56 | 131.02 / 94.10 | 1.39 [1.35, 1.47] | 146.00 / 104.58 | 21.29 / 12.89 | 1.63 |
| long | 4 | burst | 92.17 / 57.92 | 317.04 / 178.77 | 1.86 [1.74, 2.18] | 426.58 / 248.56 | 84.96 / 84.77 | 1.68 |
| deep | 1 | 50 | 19.60 / 15.15 | 38.06 / 28.60 | 1.33 [1.31, 1.37] | 41.77 / 30.92 | 0.20 / 0.10 | 1.41 |
| deep | 1 | 100 | 21.54 / 15.08 | 39.35 / 28.02 | 1.40 [1.37, 1.43] | 41.88 / 30.19 | 0.00 / 0.00 | 1.40 |
| deep | 1 | 150 | 22.83 / 15.35 | 39.19 / 28.44 | 1.38 [1.36, 1.40] | 41.81 / 31.90 | 0.00 / 0.00 | 1.40 |
| deep | 1 | jitter | 22.27 / 16.02 | 39.23 / 28.69 | 1.37 [1.35, 1.39] | 41.54 / 31.98 | 2.05 / 0.59 | 1.40 |
| deep | 1 | burst | 19.60 / 13.75 | 39.62 / 28.71 | 1.40 [1.35, 3.34] | 59.27 / 32.31 | 66.80 / 54.49 | 1.40 |
| deep | 4 | 50 | 70.15 / 44.50 | 209.04 / 113.65 | 1.79 [1.40, 2.16] | 279.33 / 161.19 | 58.01 / 46.19 | 1.30 |
| deep | 4 | 100 | 47.75 / 39.19 | 133.90 / 102.96 | 1.30 [1.27, 1.35] | 143.29 / 113.29 | 15.62 / 5.96 | 1.46 |
| deep | 4 | 150 | 47.65 / 48.73 | 135.15 / 99.27 | 1.36 [1.34, 1.37] | 141.10 / 104.10 | 0.10 / 0.00 | 1.33 |
| deep | 4 | jitter | 46.73 / 38.21 | 135.54 / 101.83 | 1.35 [1.31, 1.37] | 151.52 / 113.00 | 24.32 / 16.89 | 1.36 |
| deep | 4 | burst | 94.06 / 94.48 | 340.12 / 284.58 | 1.25 [1.08, 1.36] | 437.42 / 354.50 | 85.74 / 84.86 | 1.31 |
| idle | 0 | 50 | 0.17 / 0.17 | 0.17 / 0.17 | 1.00 [1.00, 1.01] | 0.19 / 0.21 | 0.00 / 0.00 | — |
| idle | 0 | 100 | 0.17 / 0.17 | 0.17 / 0.17 | 1.00 [0.99, 1.01] | 0.21 / 0.23 | 0.00 / 0.00 | — |
| idle | 0 | 150 | 0.17 / 0.17 | 0.17 / 0.17 | 1.00 [0.99, 1.00] | 0.25 / 0.29 | 0.00 / 0.00 | — |
| idle | 0 | jitter | 0.17 / 0.17 | 0.17 / 0.17 | 1.00 [0.99, 1.00] | 0.21 / 0.21 | 0.00 / 0.00 | — |
| idle | 0 | burst | 0.17 / 0.17 | 0.17 / 0.17 | 1.00 [0.99, 1.01] | 0.25 / 0.23 | 0.00 / 0.00 | — |

See [raw events](samples.json.gz), [all metrics](summary.json) and
[manifest with reproduction commands](manifest.json). Recompute from
the repository root without a GPU, network or Rust toolchain.

```sh
python3 -m scripts.scheduled_owners --verify experiments/BLK-015/runs/m6-17
```
