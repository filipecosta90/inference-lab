# BLK-015 | Check block two under the first read lock

**Throughput doubled on 64-token matches, but sparse reads missed the
acceptance floor.** Keep this change experimental. The [previous
chain](../m6-27/results.md) released the guard after one matching block.
This trial kept the same paired-slice hash loop and checked one more
complete block under the guard, after the existing miss check.

| Sustained workload | Lazy (L) | Previous chain (Z) | Second block (S) |
|---|---:|---:|---:|
| 64-token match, million reads/s | 11.26 | 5.83 | 11.75 |
| 64-token match, writer p95 µs | 3.854 | 1.521 | 3.500 |
| Mixed depth, reads/s | 317,910 | 340,498 | 337,317 |
| Mixed depth, writer p95 µs | 92.270 | 40.437 | 40.355 |
| Sparse, million reads/s | 3.716 | 3.700 | 3.490 |

## Decision against the [protocol](protocol.md)

- **Early divergence passed.** With four readers, 92 resident entries and
  32,769-token prompts sharing only 64 tokens, S beat Z in all 12 pairs.
  Median paired throughput was 2.011× Z and 1.040× L. Counting unlocks
  in test builds confirmed that S avoided the guide handoff and rescan.
  It also gave up much of Z's writer advantage here. Writer p95 rose
  from 1.521 to 3.500 µs, with the paired range against L spanning parity.
- **Mixed depths passed.** With equal weights at 64, 512, 4,096, 16,384
  and 32,704 matching tokens, S gained 6.0% in reader rate over L.
  Writer p95 improved in all 12 pairs by a median factor of 2.295.
  Both paired ranges against Z crossed parity. With long registrations
  too, S lost 2.3% in reads against Z while gaining 40.7% against L.
- **Sparse reads failed.** S lost to L in all 12 processes, across
  all six execution orders. The sustained paired median was 92.8% of L
  and 94.4% of Z. The first 512 updates also showed a loss at 93.0% of L.
  This was the sole reader floor failure for S. No sustained paired
  median writer p95 exceeded 110% of L.

Sparse uses one reader, one 1,024-token entry per rank and 513-token
prompts. The same reader and prompt configuration at 64 entries per
rank (short-1) gained 5.3% over L. Four of the five depth labels collapse
to a 512-token match in both cases. Those lookups still release the lock
to extend the suffix. This comparison cannot separate code generation,
scheduling and scan costs. Next, vary entries per rank at fixed prompt
length and measure 64 and 512 matches separately before adding a branch
for small tables. The current trace does not cover tables containing
only one-block entries, where S may hash an unnecessary second block.

## Sustained measurements

Each case used 12 fresh processes and each arm order twice. The first
512 updates are separate in the [summary](summary.json). The following
2,048 updates per arm use a fixed burst schedule. Writer p95 includes
queueing from scheduled arrival to completion. The ratios are medians
of paired ratios with the second and eleventh ordered values in brackets.
They can differ from ratios of arm medians. A ratio above one favors the
newer version in each comparison. Sub-microsecond differences are
sensitive to clock resolution.

| Case | Writer p95 µs, L / Z / S | L/Z | L/S | Z/S |
|---|---:|---:|---:|---:|
| deep | 286.853 / 46.771 / 45.417 | 6.215 [5.873, 6.531] | 6.363 [5.982, 6.607] | 1.015 [0.980, 1.056] |
| early | 3.854 / 1.521 / 3.500 | 2.564 [1.844, 3.513] | 1.060 [0.950, 1.494] | 0.436 [0.365, 0.536] |
| idle-long | 149.750 / 150.270 / 150.292 | 0.997 [0.996, 1.000] | 0.997 [0.996, 1.000] | 1.000 [0.999, 1.000] |
| idle-short | 0.208 / 0.208 / 0.208 | 1.000 [1.000, 1.005] | 1.000 [0.995, 1.005] | 0.998 [0.995, 1.005] |
| loaded | 36.396 / 13.459 / 12.916 | 2.641 [2.413, 2.924] | 2.792 [2.331, 2.966] | 1.040 [0.891, 1.186] |
| long-both | 433.646 / 308.083 / 309.437 | 1.411 [1.381, 1.428] | 1.408 [1.389, 1.431] | 0.999 [0.986, 1.008] |
| long-miss | 1.250 / 0.958 / 1.000 | 1.320 [1.041, 1.619] | 1.289 [1.000, 1.475] | 1.000 [0.778, 1.091] |
| long-read | 92.270 / 40.437 / 40.355 | 2.308 [2.140, 2.395] | 2.295 [2.075, 2.339] | 0.990 [0.939, 1.024] |
| miss-1 | 0.667 / 0.667 / 0.625 | 1.030 [0.945, 1.067] | 1.100 [0.999, 1.142] | 1.066 [0.938, 1.133] |
| miss-4 | 1.396 / 1.396 / 1.417 | 1.028 [0.885, 1.172] | 0.984 [0.677, 1.103] | 0.986 [0.744, 1.117] |
| short-1 | 8.312 / 1.083 / 1.062 | 7.726 [5.733, 8.494] | 7.865 [6.833, 8.079] | 1.039 [0.961, 1.370] |
| short-4 | 19.209 / 3.979 / 4.625 | 4.798 [4.008, 5.477] | 4.207 [3.179, 5.524] | 0.937 [0.600, 1.326] |
| sparse | 0.917 / 0.375 / 0.417 | 2.345 [2.000, 8.667] | 2.100 [1.729, 7.794] | 0.899 [0.817, 1.000] |

| Case | Thousand reads/s, L / Z / S | Z/L | S/L | S/Z |
|---|---:|---:|---:|---:|
| deep | 99.658 / 115.261 / 115.542 | 1.155 [1.139, 1.166] | 1.159 [1.127, 1.173] | 1.007 [0.970, 1.030] |
| early | 11257.401 / 5834.670 / 11753.454 | 0.521 [0.506, 0.544] | 1.040 [1.021, 1.088] | 2.011 [1.959, 2.043] |
| loaded | 81.837 / 85.976 / 85.931 | 1.050 [1.048, 1.052] | 1.049 [1.044, 1.053] | 1.000 [0.995, 1.004] |
| long-both | 210.246 / 302.786 / 297.924 | 1.443 [1.417, 1.475] | 1.407 [1.386, 1.436] | 0.977 [0.967, 0.992] |
| long-miss | 11468.180 / 13321.798 / 13287.785 | 1.159 [1.150, 1.183] | 1.157 [1.145, 1.167] | 1.000 [0.983, 1.007] |
| long-read | 317.910 / 340.498 / 337.317 | 1.073 [1.061, 1.083] | 1.060 [1.053, 1.073] | 0.992 [0.978, 1.007] |
| miss-1 | 7170.809 / 7210.150 / 7200.145 | 1.002 [0.973, 1.013] | 1.004 [0.862, 1.012] | 1.002 [0.871, 1.032] |
| miss-4 | 12213.705 / 12182.355 / 12190.763 | 0.995 [0.989, 0.999] | 0.996 [0.990, 1.002] | 1.002 [0.996, 1.007] |
| short-1 | 1088.176 / 1167.279 / 1146.587 | 1.071 [1.026, 1.089] | 1.053 [1.028, 1.071] | 0.984 [0.977, 1.018] |
| short-4 | 3493.768 / 3359.491 / 3495.254 | 0.961 [0.958, 0.969] | 0.999 [0.979, 1.009] | 1.038 [1.015, 1.046] |
| sparse | 3715.615 / 3699.953 / 3490.169 | 0.993 [0.978, 1.003] | 0.928 [0.922, 0.954] | 0.944 [0.916, 0.962] |

## Verification

The 156 processes recorded 1,198,080 scheduled insert/remove pairs and
466,145,363 concurrent lookups. Each checked the allowed 16-rank owner
vector. L, Z, S and the slot-corrected eager reference matched 79,737
serial token queries each. All 18 Rust tests passed, including forced
eviction and a later deeper match after a second-block mismatch. For
lengths 64 through 193 the first length requiring an unlock for a full
match moved from 129 to 193. No first-block miss required an unlock.

Apple M6 CPU, synthetic integer routing metadata only. No inference,
precision changes, GPU hours or cloud spend. These measurements do
not establish end-to-end serving performance.

[Manifest and reproduction](manifest.json) · [Raw samples](samples.json.gz) · [Source hashes](source.json)

```sh
python3 -m scripts.owner_second_block --verify experiments/BLK-015/runs/m6-28
```
