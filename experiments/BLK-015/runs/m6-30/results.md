# BLK-015 | Explicit first-two-block comparisons help dense scans

**The primary sparse gain was inconclusive.** With one entry per rank
and 512 matching tokens, the specialized version (F) beat the previous
second-block chain (S) in 9 of 12 pairs. Its median gain was 2.1% with
an ordered range of −0.5% to +5.2%. The [protocol](protocol.md) required
the lower endpoint above zero. The measured median saving was 6.6 ns
per lookup, leaving F 14.3 ns slower than lazy (L).

Both targeted sparse cases passed the 95% reader floor against L.
Full matches reached 95.4% and the original shuffled mix reached 95.6%.
The baseline S reached 93.0% and 93.5% respectively, consistent with the
[previous sweep](../m6-29/results.md). Two other reader controls and
two writer controls failed. Keep the patch experimental.

## What changed

The [patch](../../../../benchmarks/cpu-owners/fixed.patch) retains S's
salt and first-block checks. If either side runs out after block one
or the second hashes differ, F credits 64 tokens and moves to the next
entry. Otherwise it starts the generic comparison at block three.
An extraction check enforces identical source elsewhere. Hashing, guide
handoff, rescans and final rank validation stay the same.

## Sustained reader throughput

One reader, four ranks, 1,024-token entries and 513-token prompts.
The mixed stream has 20% early divergence (64) and 80% full matches
(512). Percentages are median changes in paired reader rates.

| Entries/rank | 64 vs S | 64 vs L | 512 vs S | 512 vs L | Mix vs S | Mix vs L |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | -1.7% | -4.9% | +2.1% | -4.6% | +2.2% | -4.4% |
| 2 | +3.1% | -5.2% | +3.7% | +1.1% | +4.1% | +1.8% |
| 4 | +3.8% | +0.9% | +3.6% | +0.9% | +3.4% | +1.8% |
| 8 | +6.7% | +4.1% | +3.3% | +2.6% | +3.6% | +3.9% |
| 16 | +12.8% | +7.0% | +5.5% | +6.0% | +6.6% | +7.7% |
| 32 | +23.9% | +21.0% | +10.1% | +9.6% | +11.8% | +12.7% |
| 64 | +42.0% | +38.4% | +12.4% | +11.5% | +12.5% | +16.3% |

At 64 entries per rank the mixed rate improved in all 12 pairs versus
S, with a median gain of 12.5% [9.0%, 16.6%]. Early divergence gained
42.0% [24.3%, 54.3%] and full matches gained 12.4% [5.2%, 21.7%].
The increasing benefit with table size is consistent with saving work
per entry. These timings cannot isolate compiler or instruction effects.

## Controls and decision

- **Four readers, long prompts.** With 92 resident entries and only
  64 tokens matched, F retained 98.7% of S throughput and gained 5.3%
  over L. At mixed depths F gained 5.4% over L. Median writer p95 fell
  from 90.270 to 39.771 µs, a paired factor of 2.248 [2.048, 2.386].
  Neither mixed reader nor writer ranges against S excluded parity.
- **Failed reader floors.** Grouping the sparse 20/80 workload into
  runs left F at 93.6% of L. With two entries per rank, pure 64-token
  matches reached 94.8% of L. No F/S reader median fell below 95%.
- **Failed writer limits.** For pure 64-token matches at one and two
  entries per rank the median p95 rose from 0.375 to 0.459 µs and
  from 0.395 to 0.479 µs versus L. Both paired medians exceeded the
  110% ceiling. These sub-microsecond times are sensitive to clock
  resolution. Compared with S, writer p95 also rose by more than 10%
  at 01-512, 04-mix and 32-64. The last comparison had a wide range.
- **Next test.** Isolate prompt hash allocation by using an inline
  buffer for up to eight hashes on prompts through 513 tokens. Keep
  the long path and writer controls. The present data do not establish
  allocation as the cause of the remaining sparse gap.

## Full sustained comparison

Each case used 12 fresh processes with each order twice. The first
512 updates are separate in the [summary](summary.json). The tables
cover the next 2,048 updates per arm. The ratios are medians of paired
ratios with second and eleventh ordered values in brackets. They can
differ from ratios of arm medians. Larger ratios favor the newer version.

Numeric prefixes give entries per rank. The two-prompt case uses the same shuffled
depths with just two prompt buffers. The grouped case clusters the two depths.
See the [occupancy design](../m6-29/protocol.md) and [additional
controls](../m6-28/protocol.md) for all inputs.

| Case | Thousand reads/s, L / S / F | S/L | F/L | F/S |
|---|---:|---:|---:|---:|
| 01-512 | 3376.694 / 3125.753 / 3162.968 | 0.930 [0.919, 0.970] | 0.954 [0.938, 0.983] | 1.021 [0.995, 1.052] |
| 01-64 | 10353.330 / 10065.131 / 9805.994 | 0.968 [0.959, 0.990] | 0.951 [0.941, 0.969] | 0.983 [0.960, 1.007] |
| 01-group | 3882.284 / 3594.384 / 3649.374 | 0.923 [0.916, 0.950] | 0.936 [0.928, 0.953] | 1.012 [0.999, 1.020] |
| 01-mix | 3786.006 / 3531.632 / 3603.644 | 0.935 [0.927, 0.951] | 0.956 [0.941, 1.000] | 1.022 [1.000, 1.070] |
| 01-two | 3783.083 / 3530.086 / 3599.927 | 0.933 [0.926, 0.989] | 0.953 [0.931, 1.011] | 1.021 [1.002, 1.029] |
| 02-512 | 3034.032 / 2956.489 / 3023.807 | 0.977 [0.954, 1.000] | 1.011 [0.991, 1.054] | 1.037 [1.002, 1.085] |
| 02-64 | 10012.426 / 8947.928 / 9474.282 | 0.904 [0.871, 0.982] | 0.948 [0.888, 0.978] | 1.031 [0.967, 1.109] |
| 02-mix | 3410.603 / 3345.024 / 3409.257 | 0.982 [0.972, 0.996] | 1.018 [0.984, 1.052] | 1.041 [0.998, 1.067] |
| 04-512 | 2854.716 / 2798.837 / 2873.484 | 0.979 [0.965, 0.981] | 1.009 [0.990, 1.021] | 1.036 [1.016, 1.051] |
| 04-64 | 7743.441 / 7515.212 / 7811.803 | 0.974 [0.952, 0.994] | 1.009 [0.984, 1.014] | 1.038 [1.021, 1.041] |
| 04-mix | 3206.547 / 3150.585 / 3247.266 | 0.984 [0.975, 1.028] | 1.018 [1.001, 1.035] | 1.034 [0.974, 1.053] |
| 08-512 | 2522.740 / 2503.964 / 2573.054 | 0.990 [0.981, 1.004] | 1.026 [1.012, 1.038] | 1.033 [1.007, 1.058] |
| 08-64 | 6765.805 / 6506.002 / 6976.652 | 0.973 [0.951, 0.987] | 1.041 [1.012, 1.052] | 1.067 [1.055, 1.085] |
| 08-mix | 2821.138 / 2798.727 / 2897.263 | 1.001 [0.992, 1.021] | 1.039 [1.009, 1.056] | 1.036 [1.018, 1.053] |
| 16-512 | 2062.154 / 2063.144 / 2205.436 | 1.006 [0.986, 1.022] | 1.060 [1.034, 1.085] | 1.055 [1.032, 1.071] |
| 16-64 | 5258.987 / 5008.869 / 5646.970 | 0.950 [0.937, 0.964] | 1.070 [1.037, 1.102] | 1.128 [1.091, 1.152] |
| 16-mix | 2286.325 / 2310.552 / 2457.173 | 1.006 [0.999, 1.015] | 1.077 [1.056, 1.095] | 1.066 [1.053, 1.089] |
| 32-512 | 1526.734 / 1550.524 / 1676.507 | 0.996 [0.978, 1.052] | 1.096 [1.079, 1.112] | 1.101 [1.046, 1.129] |
| 32-64 | 3459.043 / 3349.030 / 4147.062 | 0.971 [0.952, 0.988] | 1.210 [1.143, 1.298] | 1.239 [1.200, 1.351] |
| 32-mix | 1676.894 / 1708.149 / 1904.946 | 1.015 [0.981, 1.035] | 1.127 [1.099, 1.160] | 1.118 [1.075, 1.150] |
| 64-512 | 1022.787 / 994.445 / 1133.684 | 0.986 [0.965, 1.057] | 1.115 [1.054, 1.181] | 1.124 [1.052, 1.217] |
| 64-64 | 2057.466 / 2014.836 / 2848.336 | 0.980 [0.975, 0.985] | 1.384 [1.224, 1.471] | 1.420 [1.243, 1.543] |
| 64-group | 1096.711 / 1151.241 / 1309.662 | 1.047 [1.008, 1.056] | 1.189 [1.132, 1.227] | 1.138 [1.118, 1.163] |
| 64-mix | 1094.672 / 1149.350 / 1276.460 | 1.040 [1.008, 1.057] | 1.163 [1.144, 1.200] | 1.125 [1.090, 1.166] |
| 64-two | 1093.882 / 1127.792 / 1292.787 | 1.031 [1.000, 1.044] | 1.169 [1.159, 1.207] | 1.141 [1.118, 1.176] |
| deep | 98.993 / 110.994 / 114.710 | 1.141 [1.060, 1.179] | 1.145 [1.097, 1.194] | 1.025 [0.930, 1.067] |
| early | 10979.317 / 11750.045 / 11612.980 | 1.069 [1.028, 1.097] | 1.053 [1.017, 1.095] | 0.987 [0.980, 1.010] |
| loaded | 83.592 / 86.011 / 86.158 | 1.027 [1.019, 1.033] | 1.028 [1.021, 1.038] | 1.002 [0.998, 1.003] |
| long-both | 216.288 / 297.700 / 303.490 | 1.370 [1.347, 1.421] | 1.394 [1.360, 1.432] | 1.008 [0.988, 1.053] |
| long-miss | 11474.157 / 13339.876 / 13331.604 | 1.164 [1.151, 1.174] | 1.164 [1.149, 1.173] | 1.000 [0.988, 1.008] |
| long-read | 326.167 / 338.017 / 343.553 | 1.037 [1.022, 1.051] | 1.054 [1.029, 1.060] | 1.014 [0.982, 1.029] |
| miss-1 | 7163.582 / 7192.732 / 7158.670 | 1.007 [0.996, 1.021] | 1.002 [0.984, 1.016] | 0.995 [0.982, 1.005] |
| miss-4 | 12284.309 / 12209.577 / 12190.466 | 0.994 [0.982, 1.004] | 0.994 [0.989, 1.000] | 0.997 [0.988, 1.011] |
| short-4 | 3481.318 / 3450.311 / 3673.343 | 0.992 [0.982, 0.999] | 1.055 [1.046, 1.057] | 1.063 [1.059, 1.073] |

| Case | Scheduled arrival to completion p95 µs, L / S / F | L/S | L/F | S/F |
|---|---:|---:|---:|---:|
| 01-512 | 1.792 / 0.375 / 0.416 | 3.556 [1.779, 8.667] | 4.296 [1.888, 8.557] | 0.901 [0.888, 1.000] |
| 01-64 | 0.375 / 0.480 / 0.459 | 0.818 [0.750, 0.832] | 0.819 [0.750, 0.834] | 1.000 [0.918, 1.092] |
| 01-group | 3.208 / 0.395 / 0.417 | 7.944 [1.601, 8.667] | 7.225 [1.597, 8.557] | 0.954 [0.899, 1.000] |
| 01-mix | 3.167 / 0.417 / 0.417 | 7.694 [1.803, 8.557] | 7.654 [1.803, 8.221] | 1.000 [0.901, 1.002] |
| 01-two | 1.270 / 0.417 / 0.417 | 2.771 [1.600, 7.892] | 2.771 [1.600, 7.812] | 0.998 [0.901, 1.002] |
| 02-512 | 1.626 / 0.458 / 0.458 | 3.191 [1.638, 7.007] | 3.549 [1.725, 7.007] | 1.000 [0.908, 1.224] |
| 02-64 | 0.395 / 0.458 / 0.479 | 0.863 [0.750, 1.002] | 0.825 [0.819, 0.918] | 1.000 [0.916, 1.000] |
| 02-mix | 2.292 / 0.458 / 0.458 | 5.543 [1.499, 7.096] | 4.992 [1.365, 7.096] | 1.000 [0.910, 1.098] |
| 04-512 | 2.021 / 0.375 / 0.375 | 5.712 [2.000, 9.760] | 5.737 [1.779, 9.760] | 0.945 [0.817, 1.126] |
| 04-64 | 0.501 / 0.459 / 0.458 | 0.967 [0.910, 1.500] | 1.000 [0.910, 1.365] | 1.000 [1.000, 1.250] |
| 04-mix | 1.708 / 0.416 / 0.417 | 4.327 [2.398, 7.794] | 3.574 [2.359, 7.794] | 0.908 [0.834, 1.002] |
| 08-512 | 2.312 / 0.416 / 0.416 | 5.546 [1.803, 8.776] | 5.201 [1.821, 8.667] | 0.953 [0.819, 1.112] |
| 08-64 | 0.708 / 0.709 / 0.604 | 1.017 [0.889, 1.144] | 1.179 [1.000, 1.643] | 1.210 [0.888, 1.667] |
| 08-mix | 2.646 / 0.458 / 0.458 | 6.023 [1.729, 7.794] | 5.770 [1.799, 7.812] | 0.999 [0.908, 1.098] |
| 16-512 | 1.479 / 0.625 / 0.520 | 1.793 [1.373, 5.266] | 2.465 [1.436, 6.418] | 1.261 [0.875, 1.386] |
| 16-64 | 1.250 / 1.312 / 0.792 | 1.006 [0.351, 2.821] | 1.326 [0.931, 4.214] | 1.176 [0.894, 4.161] |
| 16-mix | 1.292 / 0.667 / 0.666 | 1.793 [1.148, 4.818] | 1.794 [1.251, 4.818] | 1.001 [0.941, 1.189] |
| 32-512 | 1.396 / 0.812 / 0.709 | 1.697 [0.355, 3.594] | 1.501 [1.345, 4.277] | 1.001 [0.656, 4.333] |
| 32-64 | 1.542 / 0.792 / 1.229 | 1.870 [0.715, 4.157] | 1.055 [0.900, 2.026] | 0.723 [0.250, 1.556] |
| 32-mix | 3.208 / 2.062 / 0.875 | 1.177 [0.457, 3.952] | 2.974 [0.974, 3.902] | 1.598 [0.899, 3.952] |
| 64-512 | 8.271 / 1.145 / 1.000 | 7.363 [4.927, 7.845] | 8.445 [6.558, 9.381] | 1.130 [1.076, 1.739] |
| 64-64 | 1.000 / 0.980 / 0.834 | 1.001 [0.822, 3.435] | 1.149 [1.001, 4.001] | 1.150 [1.046, 1.398] |
| 64-group | 8.542 / 1.104 / 0.980 | 7.039 [2.595, 8.838] | 8.468 [4.171, 9.750] | 1.123 [0.772, 3.167] |
| 64-mix | 8.146 / 1.083 / 1.000 | 7.378 [1.833, 8.272] | 8.443 [2.526, 9.041] | 1.130 [0.999, 2.817] |
| 64-two | 8.271 / 1.084 / 1.000 | 7.396 [1.651, 8.072] | 7.917 [3.583, 8.830] | 1.107 [0.839, 2.625] |
| deep | 286.125 / 46.396 / 46.229 | 6.303 [5.653, 6.582] | 6.178 [5.730, 6.584] | 0.998 [0.951, 1.076] |
| early | 4.104 / 3.625 / 3.438 | 1.048 [0.977, 2.724] | 1.115 [0.895, 3.160] | 1.080 [0.863, 1.578] |
| idle-long | 149.750 / 150.292 / 150.270 | 0.996 [0.992, 0.998] | 0.997 [0.996, 0.998] | 1.000 [1.000, 1.005] |
| idle-short | 0.208 / 0.208 / 0.208 | 1.000 [0.995, 1.005] | 1.000 [0.995, 1.005] | 1.000 [0.995, 1.005] |
| loaded | 35.270 / 13.458 / 13.166 | 2.542 [2.249, 3.529] | 2.668 [2.458, 3.429] | 1.056 [0.937, 1.183] |
| long-both | 430.438 / 306.188 / 307.167 | 1.402 [1.338, 1.418] | 1.404 [1.383, 1.424] | 1.000 [0.982, 1.039] |
| long-miss | 1.270 / 0.916 / 0.917 | 1.419 [0.960, 1.591] | 1.386 [1.083, 1.501] | 0.978 [0.875, 1.136] |
| long-read | 90.270 / 40.416 / 39.771 | 2.210 [2.036, 2.317] | 2.248 [2.048, 2.386] | 1.005 [0.984, 1.053] |
| miss-1 | 0.667 / 0.666 / 0.625 | 1.000 [0.937, 1.067] | 1.000 [0.942, 1.133] | 1.000 [0.942, 1.066] |
| miss-4 | 1.395 / 1.375 / 1.333 | 1.000 [0.969, 1.242] | 1.031 [0.941, 1.193] | 1.047 [0.829, 1.138] |
| short-4 | 19.645 / 4.188 / 3.771 | 4.820 [2.805, 5.667] | 5.191 [3.357, 5.735] | 1.050 [0.963, 1.200] |

## Verification

432 processes, 3,317,760 scheduled insert/remove pairs and 1,261,187,659
concurrent lookups with full 16-rank checks. All four corrected
implementations matched the exact serial token oracle on 79,737 queries
each. All 22 Rust tests passed, including a one-block replacement during
an unlock, per-rank maxima in both insertion orders and strict boundaries.
Apple M6 CPU, synthetic integer routing metadata only. No engine serving
claims, precision changes, GPU hours or cloud spend.

[Manifest](manifest.json) · [Raw samples](samples.json.gz) · [Build hashes](source.json)

```sh
python3 -m scripts.owner_fixed --verify experiments/BLK-015/runs/m6-30
```
