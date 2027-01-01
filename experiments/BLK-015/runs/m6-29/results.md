# BLK-015 | Full matches explain the sparse reader regression

**At one entry per rank, the second-block version lost 7.0% to lazy
hashing in the original mix.** It lost all 12 pairs, repeating the
[previous 7.2% loss](../m6-28/results.md) with the same binary. The
first 512 writes showed a similar 6.9% loss. At 64 entries per rank,
it gained 4.8% in the sustained mix.

For a 513-token prompt the final token is excluded. Four of the five
original depth labels therefore match all eight complete blocks. The
other label matches just one block. The following comparisons use one
reader, four permanent ranks, 1,024-token entries and independently
scheduled 128-token insert/remove pairs on a fifth rank.

| Entries per rank | 64-token reader change | 512-token reader change | Mixed reader change |
|---:|---:|---:|---:|
| 1 | −2.5% | −7.3% | −7.0% |
| 2 | −7.3% | −2.6% | −1.6% |
| 4 | −2.8% | −2.1% | −1.4% |
| 8 | −1.6% | −0.7% | +0.1% |
| 16 | −3.3% | +1.3% | +1.6% |
| 32 | −3.0% | +1.6% | +3.1% |
| 64 | −1.8% | +2.8% | +4.8% |

All changes are median paired sustained reader rates for the second
block (S) relative to lazy (L). The prior paired-slice chain (Z) serves
as the control for the block-two change alone.

## What accounts for the loss

At one entry per rank, S took **23.2 ns longer than L on full matches**
and 2.4 ns longer on early divergence. Weighting each seed's pure-depth
gaps by the original 20/80 split predicts a 19.1 ns penalty, close to
the observed 19.8 ns. The paired residual was −0.1 ns [−4.0, 2.7].
Collapsing the four full-match prompts to one still lost 6.4% in
throughput. Grouping requests into runs of 20 early and 80 full matches
still lost 8.3%. Switching depths is unnecessary to reproduce the loss.

The absolute mixed gap versus L changed by −60.9 ns [−69.6, −50.5]
between one and 64 entries per rank. This rejects the explanation that
a fixed cost merely shrinks as a percentage of lookup time. The dense
mix also beat the pure-depth prediction by 21.8 ns. Neither prompt
identity nor grouping gave a clear explanation for that dense residual.
Eight entries gave a near-tie in this workload. A dispatch threshold needs further testing.

**Comparing S with Z isolates the second-block change.** At one entry
per rank it saved 7.6 ns on 64-token matches and cost 20.2 ns on full
matches. The full-match penalty persisted at every tested occupancy.
Changing from one to 64 entries shifted that penalty by only +2.2 ns
[−26.9, 18.6]. Z itself went from roughly matching L on the sparse mix
to beating it by 6.9% on the dense mix. A win over L at high occupancy
therefore does not show that the extra locked block helped full matches.

On early divergence S avoids releasing and reacquiring the lock.
On full matches both chains hand off the same first matching entry
and rescan once. S computes block two under the guard, checks it in
the initial scan and starts the outside loop one block later. See
[the patch](../../../../benchmarks/cpu-owners/second.patch) and
[unlock tests](../../../../benchmarks/cpu-owners/second_tests.rs).
This experiment locates the penalty in that full-match path. It cannot
separate instruction layout, lock duration and scheduling. Next test
a fixed comparison of the first two blocks before entering the generic
extension loop. Retain the sparse full-match and early writer controls.

## Writer tradeoffs and decision

For the sparse mix, median writer p95 fell from 3.208 to 0.416 µs
versus L. On pure 64-token matches at one and two entries per rank it
rose from 0.375 to 0.459 µs in both cases. Both failed the 110% paired
median limit despite their proximity to timer resolution. Five reader
cases fell below 95% of L. They were the full match and all three mixes
at one entry per rank, plus early divergence at two. **Keep S experimental.**

## Paired elapsed-time gaps

Times are ns per completed lookup including checks and scheduling.
Positive values mean S took longer. Brackets give the second and
eleventh ordered values across 12 randomized blocks. Differences and
weighted predictions are calculated per seed before taking medians,
so the displayed medians need not add up.

| Entries/rank | S−L early | S−L full | S−L mix | Predicted mix | Mix minus prediction |
|---:|---:|---:|---:|---:|---:|
| 1 | 2.4 [0.8, 3.9] | 23.2 [19.9, 27.7] | 19.8 [15.4, 21.6] | 19.1 [16.7, 22.6] | -0.1 [-4.0, 2.7] |
| 2 | 8.0 [3.9, 18.3] | 8.9 [6.8, 10.2] | 4.7 [1.8, 8.8] | 8.3 [6.8, 10.8] | -4.9 [-6.3, 0.6] |
| 4 | 3.8 [2.4, 6.9] | 7.5 [3.9, 9.6] | 4.3 [-6.4, 6.6] | 7.0 [3.6, 8.8] | -3.2 [-14.4, 1.2] |
| 8 | 2.3 [0.4, 4.5] | 2.9 [-6.6, 7.7] | -0.3 [-5.1, 2.1] | 2.8 [-5.1, 7.0] | -1.8 [-12.4, 3.0] |
| 16 | 6.6 [3.4, 9.2] | -6.4 [-11.2, 10.0] | -6.6 [-10.4, -3.6] | -3.4 [-7.9, 8.7] | -3.5 [-14.9, 1.8] |
| 32 | 9.0 [7.5, 12.5] | -10.4 [-24.3, 3.3] | -17.9 [-22.7, -14.6] | -6.6 [-18.0, 5.1] | -8.5 [-24.9, -4.1] |
| 64 | 9.0 [6.5, 19.6] | -27.2 [-37.6, -11.7] | -41.1 [-51.6, -31.6] | -20.3 [-26.8, -7.8] | -21.8 [-39.3, -13.6] |

| Entries/rank | S−Z early | S−Z full | S−Z mix | Predicted mix | Mix minus prediction |
|---:|---:|---:|---:|---:|---:|
| 1 | -7.6 [-12.5, -4.9] | 20.2 [13.6, 47.5] | 17.8 [8.7, 21.8] | 14.3 [9.4, 37.0] | 2.3 [-15.8, 10.0] |
| 2 | -10.2 [-17.3, -3.1] | 23.0 [16.5, 32.1] | 17.4 [12.6, 38.2] | 16.5 [9.8, 24.3] | 3.0 [-1.6, 13.3] |
| 4 | -3.5 [-4.7, -2.8] | 20.6 [13.4, 23.2] | 20.4 [11.9, 36.9] | 15.9 [10.0, 18.1] | 5.8 [-5.4, 18.8] |
| 8 | -5.7 [-7.1, -3.8] | 16.4 [8.5, 44.5] | 16.6 [13.9, 32.5] | 12.3 [5.4, 34.2] | 5.0 [-6.7, 11.1] |
| 16 | -5.5 [-7.4, -3.4] | 22.7 [19.6, 29.0] | 17.4 [9.4, 27.1] | 17.1 [14.7, 21.7] | -1.5 [-11.5, 12.1] |
| 32 | -4.5 [-5.7, -2.0] | 19.0 [2.7, 31.6] | 19.6 [11.9, 24.9] | 14.2 [1.3, 24.9] | 7.6 [-8.9, 18.2] |
| 64 | -5.4 [-13.1, 6.2] | 25.3 [7.7, 39.4] | 17.1 [-11.0, 31.3] | 18.5 [7.5, 32.2] | 4.3 [-38.8, 13.0] |

| Reference | Entries/rank | Mix minus two | Two minus grouped | Grouped gap | Full minus early |
|---|---:|---:|---:|---:|---:|
| L | 1 | 1.1 [-3.3, 8.7] | -3.9 [-10.6, 0.3] | 23.1 [18.3, 24.2] | 21.5 [14.7, 25.3] |
| L | 64 | -4.4 [-24.3, 12.2] | 8.9 [-1.8, 50.8] | -45.7 [-59.5, -38.4] | -34.8 [-71.8, -19.2] |
| Z | 1 | -2.1 [-18.9, 9.3] | 0.1 [-14.9, 16.6] | 18.9 [13.7, 33.2] | 28.1 [21.3, 55.3] |
| Z | 64 | -9.4 [-36.5, 2.5] | 6.9 [-3.5, 23.0] | 21.5 [-1.4, 27.3] | 31.6 [15.0, 41.3] |

| Reference | Dense minus sparse, early | Full | Mix | Two | Grouped |
|---|---:|---:|---:|---:|---:|
| L | 7.1 [1.7, 16.5] | -50.4 [-60.6, -35.4] | -60.9 [-69.6, -50.5] | -55.3 [-66.2, -27.2] | -67.8 [-83.6, -61.2] |
| Z | 4.5 [-5.5, 17.6] | 2.2 [-26.9, 18.6] | -2.7 [-29.2, 15.4] | 9.5 [-23.9, 23.0] | 2.7 [-22.3, 13.5] |

## Full sustained comparison

The case prefix is entries per rank. The suffix identifies pure depth,
the original mix, the two-prompt shuffled mix or the grouped mix.
Ratios above one favor the newer implementation. The first 512 updates
are separate from the following 2,048 in the [summary](summary.json).
See the [protocol](protocol.md) for the frozen decision rules.

| Case | Thousand reads/s, L / Z / S | Z/L | S/L | S/Z |
|---|---:|---:|---:|---:|
| 01-512 | 3401.622 / 3360.126 / 3131.966 | 0.992 [0.961, 1.104] | 0.927 [0.913, 0.937] | 0.936 [0.851, 0.957] |
| 01-64 | 10417.514 / 9357.135 / 10095.129 | 0.899 [0.881, 0.917] | 0.975 [0.961, 0.991] | 1.078 [1.049, 1.126] |
| 01-group | 3923.326 / 3854.856 / 3596.216 | 0.989 [0.971, 1.051] | 0.917 [0.913, 0.934] | 0.932 [0.881, 0.950] |
| 01-mix | 3812.905 / 3777.966 / 3542.618 | 0.993 [0.982, 1.005] | 0.930 [0.924, 0.945] | 0.937 [0.923, 0.968] |
| 01-two | 3797.093 / 3791.232 / 3541.142 | 0.999 [0.992, 1.072] | 0.936 [0.925, 0.953] | 0.933 [0.876, 0.956] |
| 02-512 | 3038.318 / 3169.351 / 2956.670 | 1.044 [1.023, 1.072] | 0.974 [0.970, 0.980] | 0.932 [0.905, 0.951] |
| 02-64 | 10158.914 / 8457.267 / 9251.025 | 0.841 [0.814, 0.851] | 0.927 [0.842, 0.961] | 1.094 [1.026, 1.169] |
| 02-mix | 3414.511 / 3562.954 / 3355.726 | 1.042 [1.031, 1.127] | 0.984 [0.971, 0.994] | 0.942 [0.874, 0.958] |
| 04-512 | 2872.926 / 2977.708 / 2805.624 | 1.040 [1.028, 1.047] | 0.979 [0.973, 0.989] | 0.942 [0.935, 0.962] |
| 04-64 | 7755.413 / 7355.909 / 7534.527 | 0.947 [0.924, 0.952] | 0.972 [0.948, 0.982] | 1.026 [1.021, 1.036] |
| 04-mix | 3224.742 / 3364.432 / 3167.082 | 1.049 [1.038, 1.126] | 0.986 [0.979, 1.020] | 0.936 [0.882, 0.962] |
| 08-512 | 2519.038 / 2629.306 / 2510.756 | 1.043 [1.029, 1.070] | 0.993 [0.981, 1.017] | 0.959 [0.889, 0.979] |
| 08-64 | 6819.865 / 6409.973 / 6697.949 | 0.952 [0.927, 0.965] | 0.984 [0.970, 0.997] | 1.038 [1.026, 1.048] |
| 08-mix | 2819.741 / 2957.090 / 2827.062 | 1.053 [1.036, 1.116] | 1.001 [0.994, 1.014] | 0.953 [0.908, 0.961] |
| 16-512 | 2059.620 / 2181.824 / 2085.568 | 1.057 [1.039, 1.068] | 1.013 [0.979, 1.024] | 0.953 [0.942, 0.959] |
| 16-64 | 5259.783 / 4930.914 / 5097.302 | 0.938 [0.930, 0.949] | 0.967 [0.952, 0.982] | 1.028 [1.018, 1.038] |
| 16-mix | 2288.893 / 2419.537 / 2336.975 | 1.055 [1.040, 1.084] | 1.016 [1.008, 1.024] | 0.960 [0.936, 0.978] |
| 32-512 | 1539.267 / 1612.825 / 1560.295 | 1.047 [1.017, 1.074] | 1.016 [0.995, 1.038] | 0.970 [0.951, 0.996] |
| 32-64 | 3467.814 / 3311.700 / 3358.741 | 0.955 [0.950, 0.962] | 0.970 [0.958, 0.975] | 1.015 [1.007, 1.019] |
| 32-mix | 1677.788 / 1794.509 / 1730.984 | 1.068 [1.058, 1.078] | 1.031 [1.025, 1.040] | 0.966 [0.957, 0.980] |
| 64-512 | 1021.323 / 1077.502 / 1045.845 | 1.049 [1.044, 1.065] | 1.028 [1.012, 1.039] | 0.974 [0.959, 0.992] |
| 64-64 | 2057.847 / 1997.566 / 2020.266 | 0.970 [0.966, 0.973] | 0.982 [0.961, 0.987] | 1.011 [0.988, 1.027] |
| 64-group | 1098.508 / 1181.574 / 1151.251 | 1.078 [1.051, 1.093] | 1.053 [1.044, 1.072] | 0.975 [0.969, 1.002] |
| 64-mix | 1096.436 / 1180.794 / 1147.074 | 1.069 [1.037, 1.088] | 1.048 [1.037, 1.059] | 0.980 [0.964, 1.013] |
| 64-two | 1099.821 / 1181.136 / 1143.717 | 1.073 [1.058, 1.102] | 1.043 [1.014, 1.055] | 0.971 [0.952, 0.988] |

| Case | Scheduled arrival to completion p95 µs, L / Z / S | L/Z | L/S | Z/S |
|---|---:|---:|---:|---:|
| 01-512 | 3.187 / 0.375 / 0.375 | 7.897 [2.871, 9.883] | 7.643 [2.880, 8.667] | 1.000 [0.888, 1.003] |
| 01-64 | 0.375 / 0.417 / 0.459 | 0.818 [0.750, 1.000] | 0.784 [0.668, 0.906] | 0.910 [0.834, 1.002] |
| 01-group | 1.708 / 0.375 / 0.416 | 4.449 [1.897, 8.555] | 4.297 [1.638, 7.693] | 1.000 [0.819, 1.000] |
| 01-mix | 3.208 / 0.375 / 0.416 | 8.174 [2.000, 8.667] | 7.350 [1.700, 8.555] | 0.905 [0.819, 1.000] |
| 01-two | 2.958 / 0.375 / 0.417 | 7.464 [2.002, 8.667] | 6.452 [1.819, 7.794] | 0.901 [0.799, 0.910] |
| 02-512 | 1.688 / 0.395 / 0.458 | 4.047 [1.803, 8.667] | 3.926 [1.638, 8.555] | 0.899 [0.750, 1.112] |
| 02-64 | 0.375 / 0.417 / 0.459 | 0.899 [0.750, 0.901] | 0.817 [0.750, 0.819] | 0.908 [0.834, 1.089] |
| 02-mix | 3.167 / 0.375 / 0.458 | 7.309 [2.224, 8.667] | 7.088 [1.906, 7.595] | 0.899 [0.817, 1.098] |
| 04-512 | 3.188 / 0.375 / 0.354 | 7.400 [2.112, 8.667] | 7.725 [2.112, 9.760] | 1.119 [0.819, 1.375] |
| 04-64 | 0.500 / 0.417 / 0.458 | 1.248 [1.002, 1.597] | 1.046 [0.928, 1.365] | 0.908 [0.784, 0.910] |
| 04-mix | 1.812 / 0.375 / 0.417 | 4.858 [2.112, 8.667] | 4.550 [1.897, 7.096] | 0.899 [0.819, 0.910] |
| 08-512 | 3.250 / 0.417 / 0.416 | 7.745 [1.904, 7.892] | 7.803 [2.112, 8.667] | 1.002 [0.998, 1.112] |
| 08-64 | 0.708 / 0.459 / 0.708 | 1.609 [1.416, 1.702] | 1.000 [0.944, 1.177] | 0.686 [0.555, 0.763] |
| 08-mix | 0.896 / 0.417 / 0.458 | 2.149 [1.819, 7.592] | 2.001 [1.723, 7.592] | 0.954 [0.906, 1.092] |
| 16-512 | 1.000 / 0.645 / 0.605 | 1.604 [1.312, 5.200] | 1.872 [1.438, 5.996] | 1.104 [0.941, 1.398] |
| 16-64 | 2.687 / 0.458 / 0.834 | 5.567 [1.700, 7.794] | 1.455 [0.338, 4.934] | 0.516 [0.143, 0.687] |
| 16-mix | 1.271 / 0.625 / 0.667 | 1.875 [1.466, 5.613] | 1.805 [1.250, 4.867] | 0.937 [0.813, 1.000] |
| 32-512 | 1.562 / 0.792 / 0.812 | 1.837 [0.613, 4.157] | 1.476 [1.013, 4.051] | 0.999 [0.244, 3.667] |
| 32-64 | 3.042 / 0.958 / 0.834 | 1.309 [0.486, 3.590] | 1.870 [0.667, 4.333] | 1.072 [0.357, 4.109] |
| 32-mix | 3.208 / 0.771 / 0.917 | 3.899 [1.013, 4.473] | 1.825 [0.753, 4.051] | 0.877 [0.250, 2.201] |
| 64-512 | 9.104 / 1.083 / 1.126 | 8.438 [7.926, 9.077] | 8.152 [2.738, 8.917] | 1.000 [0.325, 1.040] |
| 64-64 | 0.959 / 0.875 / 0.959 | 1.149 [1.048, 3.635] | 1.000 [0.917, 3.433] | 0.894 [0.799, 0.999] |
| 64-group | 9.000 / 1.083 / 1.083 | 8.500 [7.637, 9.648] | 8.236 [5.625, 9.734] | 1.000 [0.894, 1.040] |
| 64-mix | 8.541 / 1.105 / 1.042 | 7.886 [6.963, 8.195] | 8.136 [2.462, 8.766] | 1.021 [0.346, 1.119] |
| 64-two | 8.437 / 1.083 / 1.062 | 7.657 [2.613, 8.407] | 7.803 [5.630, 8.525] | 1.019 [0.743, 3.119] |

## Verification

300 processes, 2,304,000 timed updates and 819,104,929 concurrent
lookups with full 16-rank checks. All four corrected implementations
matched 79,737 exact serial token queries each. All 18 Rust tests
passed. The executable SHA-256 agrees with [m6-28](../m6-28/source.json).
Synthetic CPU metadata on Apple M6 only. No inference, precision changes,
GPU execution or cloud spend.

[Manifest](manifest.json) · [Raw samples](samples.json.gz) · [Build hashes](source.json)

```sh
python3 -m scripts.owner_occupancy --verify experiments/BLK-015/runs/m6-29
python3 - <<'PY'
from pathlib import Path
from pprint import pprint
from scripts.owner_occupancy import contrasts, verify_run
summary = verify_run(Path("experiments/BLK-015/runs/m6-29"))
for reference in ("L", "Z"):
    pprint(contrasts(summary, reference))
PY
```
