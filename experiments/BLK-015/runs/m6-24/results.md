# BLK-015 | Limiting out-of-lock hashing with one immutable hash chain

**Keep the lazy version as the reference.** Both candidates retained
the fast miss path and substantially reduced long-match writer p95.
Neither kept reader throughput above 95% of baseline across the suite.

| Four readers | Lazy | Chain | Hybrid |
|---|---:|---:|---:|
| Short first-token miss, million reads/s | 12.194 | 12.154 | 12.150 |
| Long mixed-depth hits, thousand reads/s | 328.9 | 263.8 | 259.7 |
| Long mixed-depth writer p95, µs | 91.21 | 38.56 | 38.63 |
| Long hits and long insertions, thousand reads/s | 218.4 | 257.2 | 253.8 |
| Long hits and long insertions, writer p95, µs | 430.54 | 260.52 | 259.85 |

In the primary miss case, the paired throughput ratios were 0.997
[0.981, 1.008] and 0.995 [0.983, 1.016]. Both intervals include parity.
With long mixed-depth hits the paired reader losses were 19.8% and
21.2%. With equally long insertions, the chain version improved both
writer p95 (1.66× paired) and reader rate (1.18×). That result depends
on the write workload. It cannot establish a serving improvement.

## Mechanism and limits

L hashes only the blocks needed under one shared guard. Apply each
candidate separately to L. [C](../../../../benchmarks/cpu-owners/chain.patch)
keeps a reference to one immutable block-hash chain to guide computation
outside the read guard. It reacquires the lock and starts a fresh owner
vector every time. The chain is never used as evidence that its owner
is still live. The third unlock hashes any remaining strict prefix,
bounding repeated work on divergent branches or frequent updates.

[H](../../../../benchmarks/cpu-owners/hybrid.patch) retains up to eight
blocks locally for short queries or just through block two for longer
prompts. H avoids a second lock acquisition when the second block
diverges. This retained 99.3% of paired throughput in the early case
versus 52.7% for C, but H lost 15.3% of throughput and increased paired
writer p95 by about 22% on short single-reader matches.

Neither clones a reference or computes the suffix on a first-block
miss. Both store hashes as Arc slices, changing the entry layout and
potentially adding an allocation and copy at registration. The results
do not isolate layout effects, hash cost, lock reacquisition, or extra
scans. Short writer-only measurements approach clock resolution.

## Full sustained comparison

Each case used 12 processes balanced across six orders. Shown are
medians over the 2,048 sustained updates following 512 initial updates.
Ratios are paired medians [second, eleventh]. Above one favors the
candidate. Use the [protocol](protocol.md) for case definitions and
the [summary](summary.json) for the initial window and individual trials.
Compare ratios within this build. The [earlier study](../m6-23/results.md)
used a separate binary with its own lazy reference.

| Case | Writer p95 µs, L / C / H | L/C | L/H |
|---|---:|---:|---:|
| deep | 280.292 / 40.166 / 39.959 | 7.007 [6.390, 7.590] | 7.010 [6.228, 7.503] |
| early | 3.750 / 1.605 / 3.625 | 2.425 [2.159, 4.245] | 1.086 [0.934, 1.583] |
| idle-long | 149.854 / 150.250 / 150.292 | 0.997 [0.994, 0.998] | 0.997 [0.996, 0.998] |
| idle-short | 0.208 / 0.208 / 0.208 | 1.000 [1.000, 1.005] | 1.000 [0.995, 1.005] |
| loaded | 36.521 / 12.521 / 12.250 | 2.975 [2.426, 3.114] | 2.990 [2.666, 3.253] |
| long-both | 430.541 / 260.520 / 259.854 | 1.655 [1.621, 1.681] | 1.648 [1.618, 1.690] |
| long-miss | 1.270 / 0.980 / 0.958 | 1.293 [1.065, 1.434] | 1.304 [1.000, 1.501] |
| long-read | 91.208 / 38.562 / 38.626 | 2.365 [2.216, 2.470] | 2.376 [2.240, 2.475] |
| miss-1 | 0.708 / 0.667 / 0.666 | 1.129 [0.947, 1.186] | 1.092 [0.942, 1.266] |
| miss-4 | 1.479 / 1.333 / 1.395 | 1.038 [0.702, 1.384] | 1.016 [0.969, 1.333] |
| short-1 | 8.104 / 1.083 / 9.584 | 7.480 [4.806, 8.317] | 0.818 [0.662, 0.921] |
| short-4 | 19.708 / 4.208 / 19.855 | 4.736 [2.819, 5.655] | 0.999 [0.939, 1.031] |
| sparse | 2.875 / 0.375 / 3.187 | 7.341 [1.600, 9.634] | 0.974 [0.219, 2.962] |

| Case | Reader rate, thousands/s, L / C / H | C/L | H/L |
|---|---:|---:|---:|
| deep | 99.728 / 89.307 / 88.267 | 0.896 [0.872, 0.906] | 0.883 [0.857, 0.895] |
| early | 11150.374 / 5863.580 / 11082.228 | 0.527 [0.518, 0.545] | 0.993 [0.963, 1.034] |
| loaded | 84.834 / 68.377 / 67.330 | 0.806 [0.799, 0.807] | 0.793 [0.785, 0.795] |
| long-both | 218.396 / 257.201 / 253.811 | 1.176 [1.144, 1.189] | 1.161 [1.150, 1.176] |
| long-miss | 11454.103 / 13252.824 / 13268.809 | 1.153 [1.149, 1.178] | 1.161 [1.144, 1.172] |
| long-read | 328.879 / 263.791 / 259.697 | 0.802 [0.797, 0.805] | 0.788 [0.785, 0.793] |
| miss-1 | 7156.165 / 7216.948 / 7189.707 | 1.010 [1.005, 1.092] | 1.004 [1.002, 1.089] |
| miss-4 | 12193.673 / 12153.805 / 12150.475 | 0.997 [0.981, 1.008] | 0.995 [0.983, 1.016] |
| short-1 | 1086.106 / 999.144 / 919.265 | 0.913 [0.904, 0.930] | 0.847 [0.837, 0.852] |
| short-4 | 3458.577 / 3106.932 / 2991.294 | 0.895 [0.858, 0.907] | 0.862 [0.856, 0.875] |
| sparse | 3681.814 / 2585.056 / 2595.813 | 0.694 [0.678, 0.702] | 0.693 [0.680, 0.728] |

C failed seven reader floors and no writer ceilings. H failed six reader
floors and one writer ceiling. No default change. A useful next diagnostic
is to count hashed blocks, repeated scans and lock acquisitions separately
on representative workloads.

## Verification

All 14 Rust tests passed, including forced replacement and eviction
between reads, strict token boundaries, salt isolation and a test of
the rescan cap on divergent entries. The eager reference and all three
timed implementations matched 79,737 exact serial oracle queries each.
All 451,681,387 concurrent lookups returned permitted rank vectors across
1,198,080 updates. Finite tests cannot prove linearizability. Integer CPU
routing metadata on one Apple M6. No GPU use, €0 cloud spend.

[Manifest](manifest.json) · [Raw samples](samples.json.gz) · [Build hashes](source.json)

```sh
python3 -m scripts.chain_owners --verify experiments/BLK-015/runs/m6-24
```
