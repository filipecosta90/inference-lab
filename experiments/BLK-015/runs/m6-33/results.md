# BLK-015 | Defer allocation until a third block needs comparison

**Sparse 64-token matches gained 15.9% over fixed in all 12 pairs**
[12.8%, 20.6%], saving a median 14.6 ns per lookup. The primary
[protocol](protocol.md) test passed. The first 512 updates also showed
a 17.4% gain. Sparse full matches retained 98.7% of fixed throughput
[95.0%, 104.5%]. The sparse mixed rate was within 0.1% of fixed.

The [previous inline buffer](../m6-32/results.md) lost 26.1% against
fixed on sparse full matches. The new [patch](../../../../benchmarks/cpu-owners/deferred.patch)
keeps the first two hashes in scalars. When a matching entry requires
a third comparison, the reader takes a reference to its chain, releases
the lock, reserves the vector, seeds it with the first two hashes and
uses the original extension loop. Further scans reuse the vector.
Any earlier rank decisions are discarded when the table is read again.
The experiment includes branch and allocation placement changes.

## Allocation boundary

The [test counter](../../../../benchmarks/cpu-owners/deferred_tests.rs)
measured lookup-thread allocation calls separately from timings.
With a matching long entry, deferred (D) made zero allocations for
lengths 1 through 192 and one for 193 through 1,025. Fixed (F) made
one from length 65. The final prompt token is excluded. On a
32,769-token query, an early mismatch or entries ending after two
blocks still required zero allocations. A third-block mismatch and
multiple handoffs each required one. Salt and first-block misses
remained allocation-free. See [test output](system.txt).

| Prompt tokens | Matched tokens | Third block checked | D vs F reads/s | D vs lazy reads/s |
|---:|---:|---|---:|---:|
| 192 | 128 | No | +19.3% | +7.7% |
| 193 | 64 | No | +14.9% | +10.8% |
| 193 | 128 | Yes, mismatch | −1.3% | −30.6% |
| 193 | 192 | Yes, match | +4.9% | −22.0% |

F also lost to lazy (L) when checking the third block at length 193.
Both chains release and reacquire the guard for just one further block
in those cases. The timings cannot isolate the cost of the lock from
allocation, hashing or rescanning. Next test completing exactly three
strict blocks under the original guard with a third scalar. Keep longer
prompts unchanged and recheck writer latency.

## Sustained reader changes

One reader, four ranks, 1,024-token entries and 513-token prompts.
The mix is 20% 64-token and 80% 512-token matches. Percentages use
within-process paired medians.

| Entries/rank | 64 vs F | 64 vs L | 512 vs F | 512 vs L | Mix vs F | Mix vs L |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | +15.9% | +14.3% | -1.3% | -7.5% | -0.04% | -0.4% |
| 2 | +17.2% | -4.1% | -1.3% | -1.8% | +0.3% | -0.3% |
| 4 | +11.6% | +13.5% | -1.4% | -0.1% | +1.0% | +2.7% |
| 8 | +5.3% | +8.9% | +0.2% | +2.0% | -0.2% | +4.5% |
| 16 | +2.2% | +13.3% | +1.7% | +5.2% | +0.5% | +6.7% |
| 32 | +0.3% | +24.7% | +2.1% | +8.9% | +0.7% | +11.5% |
| 64 | -4.6% | +40.2% | +3.0% | +9.3% | +1.4% | +15.6% |

## Decision

**Keep experimental.** All 38 reader medians cleared the 95% floor
versus F. Three failed versus L, including the two 193-token cases
requiring block three and the sparse full match (92.5% of L).
The previously troublesome grouped sparse case and two-entry early
case reached 98.1% and 95.9% of L respectively.

Two early-divergence writer p95 checks exceeded the 110% ceiling.
At 32 entries per rank the paired L/D ratio was 0.798 [0.244, 3.175].
At 64 the F/D ratio was 0.903 [0.373, 1.047]. Both ranges crossed
parity and the latter timings approach timer resolution. The failed
median checks stand.

With four readers at mixed depths on long prompts, D gained 5.0% in
reader throughput over L. Median writer p95 fell from 90.98 to 40.21 µs
with a paired factor of 2.260 [2.070, 2.383]. Both the reader and writer
ranges versus F included parity.

## Full measurements

The numeric case prefix identifies entries per rank. Edge cases give
prompt and match lengths. The [occupancy design](../m6-29/protocol.md)
and [additional controls](../m6-30/protocol.md) describe the other
workloads. Each case used 12 processes with all six orders twice.
Tables cover 2,048 scheduled updates per arm after the [first
512](summary.json). Brackets show second and eleventh ordered ratios.
Larger ratios favor the newer version. Paired medians may differ from
ratios of arm medians.

| Case | Thousand reads/s, L / F / D | F/L | D/L | D/F |
|---|---:|---:|---:|---:|
| 01-512 | 3376.896 / 3185.098 / 3123.121 | 0.939 [0.927, 0.978] | 0.925 [0.907, 0.961] | 0.987 [0.950, 1.045] |
| 01-64 | 9484.426 / 9342.815 / 10836.072 | 0.981 [0.943, 0.996] | 1.143 [1.073, 1.160] | 1.159 [1.128, 1.206] |
| 01-group | 3528.098 / 3460.699 / 3486.084 | 0.971 [0.940, 1.008] | 0.981 [0.933, 1.021] | 1.001 [0.969, 1.076] |
| 01-mix | 3362.408 / 3394.628 / 3380.868 | 0.998 [0.955, 1.046] | 0.996 [0.963, 1.029] | 1.000 [0.958, 1.035] |
| 01-two | 3400.903 / 3389.387 / 3429.868 | 0.987 [0.955, 1.019] | 1.012 [0.953, 1.040] | 1.019 [0.975, 1.044] |
| 02-512 | 3037.809 / 3033.829 / 2989.684 | 0.998 [0.968, 1.007] | 0.982 [0.963, 0.993] | 0.987 [0.967, 1.016] |
| 02-64 | 9764.866 / 7616.651 / 9365.832 | 0.780 [0.760, 0.930] | 0.959 [0.890, 1.036] | 1.172 [1.090, 1.331] |
| 02-mix | 3290.608 / 3294.324 / 3278.125 | 0.996 [0.990, 1.006] | 0.997 [0.990, 1.040] | 1.003 [0.993, 1.021] |
| 04-512 | 2863.725 / 2879.200 / 2857.343 | 1.007 [0.989, 1.055] | 0.999 [0.989, 1.010] | 0.986 [0.944, 1.020] |
| 04-64 | 7670.932 / 7815.868 / 8731.251 | 1.019 [0.986, 1.038] | 1.135 [1.121, 1.168] | 1.116 [1.097, 1.144] |
| 04-mix | 3116.279 / 3183.180 / 3253.387 | 1.010 [0.999, 1.070] | 1.027 [1.014, 1.062] | 1.010 [0.990, 1.042] |
| 08-512 | 2530.317 / 2549.361 / 2568.091 | 1.011 [0.995, 1.026] | 1.020 [0.992, 1.037] | 1.002 [0.979, 1.022] |
| 08-64 | 6765.625 / 6992.477 / 7361.759 | 1.030 [0.987, 1.067] | 1.089 [1.076, 1.122] | 1.053 [1.044, 1.093] |
| 08-mix | 2747.449 / 2852.784 / 2873.001 | 1.045 [1.024, 1.075] | 1.045 [1.029, 1.061] | 0.998 [0.985, 1.027] |
| 16-512 | 2053.746 / 2146.260 / 2183.922 | 1.041 [1.027, 1.059] | 1.052 [1.040, 1.092] | 1.017 [0.999, 1.038] |
| 16-64 | 5198.447 / 5729.811 / 5936.617 | 1.102 [1.085, 1.148] | 1.133 [1.097, 1.167] | 1.022 [1.007, 1.045] |
| 16-mix | 2261.712 / 2395.815 / 2393.339 | 1.057 [1.043, 1.083] | 1.067 [1.053, 1.077] | 1.005 [0.982, 1.023] |
| 32-512 | 1511.110 / 1607.580 / 1645.134 | 1.063 [1.043, 1.089] | 1.089 [1.073, 1.099] | 1.021 [1.012, 1.030] |
| 32-64 | 3468.981 / 4291.453 / 4325.312 | 1.234 [1.197, 1.296] | 1.247 [1.143, 1.276] | 1.003 [0.970, 1.049] |
| 32-mix | 1645.726 / 1833.410 / 1842.006 | 1.107 [1.089, 1.133] | 1.115 [1.081, 1.129] | 1.007 [0.968, 1.016] |
| 64-512 | 1029.651 / 1074.965 / 1122.322 | 1.047 [1.025, 1.096] | 1.093 [1.064, 1.112] | 1.030 [0.996, 1.063] |
| 64-64 | 2057.032 / 2975.141 / 2891.205 | 1.451 [1.150, 1.530] | 1.402 [1.315, 1.411] | 0.954 [0.859, 1.218] |
| 64-group | 1093.088 / 1247.342 / 1264.129 | 1.140 [1.113, 1.182] | 1.158 [1.143, 1.175] | 1.010 [0.991, 1.044] |
| 64-mix | 1080.946 / 1241.832 / 1255.887 | 1.141 [1.089, 1.213] | 1.156 [1.136, 1.172] | 1.014 [0.974, 1.046] |
| 64-two | 1080.516 / 1242.250 / 1255.629 | 1.156 [1.092, 1.174] | 1.165 [1.116, 1.184] | 1.015 [0.991, 1.054] |
| deep | 99.990 / 116.008 / 117.241 | 1.148 [1.115, 1.173] | 1.170 [1.155, 1.184] | 1.010 [0.998, 1.056] |
| early | 11162.484 / 11865.898 / 12047.588 | 1.066 [1.017, 1.127] | 1.084 [1.051, 1.140] | 1.014 [1.006, 1.034] |
| edge-192-128 | 9704.693 / 8796.628 / 10683.494 | 0.942 [0.866, 0.981] | 1.077 [1.069, 1.142] | 1.193 [1.093, 1.262] |
| edge-193-128 | 7787.584 / 5449.913 / 5392.022 | 0.700 [0.686, 0.801] | 0.694 [0.684, 0.785] | 0.987 [0.974, 1.034] |
| edge-193-192 | 7393.214 / 5404.018 / 5699.593 | 0.736 [0.709, 0.779] | 0.780 [0.744, 0.810] | 1.049 [0.994, 1.114] |
| edge-193-64 | 9568.778 / 9117.769 / 10545.551 | 0.962 [0.937, 0.986] | 1.108 [1.065, 1.142] | 1.149 [1.085, 1.193] |
| loaded | 84.606 / 86.020 / 86.216 | 1.016 [1.007, 1.021] | 1.018 [1.008, 1.022] | 1.002 [0.998, 1.012] |
| long-both | 219.139 / 305.727 / 306.099 | 1.393 [1.371, 1.435] | 1.394 [1.375, 1.428] | 1.000 [0.990, 1.018] |
| long-miss | 11677.088 / 13431.386 / 13373.117 | 1.145 [1.130, 1.164] | 1.144 [1.132, 1.158] | 0.996 [0.988, 1.007] |
| long-read | 329.426 / 339.664 / 345.555 | 1.036 [1.015, 1.054] | 1.050 [1.028, 1.057] | 1.012 [0.990, 1.034] |
| miss-1 | 6746.942 / 6839.720 / 6849.369 | 1.015 [0.994, 1.056] | 1.015 [0.993, 1.065] | 0.999 [0.992, 1.009] |
| miss-4 | 12333.096 / 12282.541 / 12268.575 | 0.993 [0.974, 1.004] | 0.996 [0.975, 1.008] | 0.999 [0.989, 1.022] |
| short-4 | 3484.601 / 3633.542 / 3661.463 | 1.041 [1.034, 1.059] | 1.052 [1.042, 1.055] | 1.010 [0.991, 1.018] |

| Case | Scheduled arrival to completion p95 µs, L / F / D | L/F | L/D | F/D |
|---|---:|---:|---:|---:|
| 01-512 | 3.167 / 0.375 / 0.375 | 8.128 [1.998, 8.667] | 8.118 [1.998, 8.667] | 1.000 [0.899, 1.221] |
| 01-64 | 0.395 / 0.479 / 0.416 | 0.959 [0.474, 1.221] | 1.000 [0.474, 1.101] | 1.000 [0.474, 2.000] |
| 01-group | 0.812 / 0.417 / 0.417 | 2.111 [1.799, 7.695] | 2.056 [1.799, 7.695] | 0.999 [0.899, 1.112] |
| 01-mix | 2.792 / 0.396 / 0.375 | 6.434 [1.799, 8.557] | 6.745 [2.000, 8.557] | 1.001 [1.000, 1.112] |
| 01-two | 3.229 / 0.458 / 0.416 | 7.050 [1.803, 8.555] | 7.811 [1.698, 8.667] | 1.050 [0.908, 1.221] |
| 02-512 | 0.917 / 0.458 / 0.375 | 2.333 [1.582, 6.991] | 2.333 [1.638, 8.557] | 1.000 [1.000, 1.224] |
| 02-64 | 0.395 / 0.438 / 0.375 | 0.899 [0.500, 1.103] | 1.000 [0.527, 1.224] | 1.111 [0.948, 2.000] |
| 02-mix | 2.458 / 0.416 / 0.375 | 4.748 [1.200, 8.667] | 5.625 [2.000, 8.555] | 1.000 [0.916, 1.667] |
| 04-512 | 0.854 / 0.375 / 0.375 | 2.411 [2.000, 8.667] | 2.277 [1.904, 8.555] | 1.000 [0.817, 1.000] |
| 04-64 | 0.480 / 0.500 / 0.416 | 1.000 [0.643, 1.303] | 1.192 [0.474, 1.776] | 1.109 [0.737, 1.667] |
| 04-mix | 0.875 / 0.395 / 0.417 | 2.333 [1.799, 8.445] | 2.210 [1.799, 7.812] | 1.000 [0.899, 1.109] |
| 08-512 | 3.187 / 0.417 / 0.417 | 7.693 [2.098, 8.555] | 7.088 [1.910, 7.712] | 0.910 [0.899, 1.000] |
| 08-64 | 0.730 / 0.729 / 0.583 | 0.975 [0.790, 1.545] | 1.097 [0.760, 1.729] | 1.345 [0.550, 2.183] |
| 08-mix | 1.000 / 0.438 / 0.417 | 2.289 [1.729, 7.894] | 2.286 [1.799, 7.894] | 1.000 [0.998, 1.098] |
| 16-512 | 1.458 / 0.625 / 0.562 | 2.352 [1.429, 4.880] | 2.579 [1.467, 5.575] | 1.149 [0.998, 1.334] |
| 16-64 | 0.750 / 0.542 / 0.562 | 1.250 [1.119, 1.708] | 1.307 [1.059, 1.612] | 0.972 [0.856, 1.076] |
| 16-mix | 0.958 / 0.667 / 0.625 | 1.443 [1.048, 5.200] | 1.552 [1.375, 5.200] | 1.069 [1.000, 1.312] |
| 32-512 | 2.083 / 0.813 / 1.104 | 1.415 [0.416, 4.155] | 1.451 [0.329, 3.999] | 0.946 [0.388, 2.748] |
| 32-64 | 2.083 / 1.208 / 3.000 | 0.942 [0.426, 3.594] | 0.798 [0.244, 3.175] | 0.913 [0.328, 1.013] |
| 32-mix | 1.458 / 1.792 / 0.959 | 1.192 [0.538, 1.648] | 1.334 [0.388, 3.589] | 0.975 [0.329, 3.544] |
| 64-512 | 7.500 / 1.104 / 1.042 | 3.556 [2.407, 8.500] | 6.583 [3.542, 8.500] | 1.061 [0.961, 3.000] |
| 64-64 | 0.958 / 0.812 / 0.875 | 1.105 [1.047, 1.277] | 1.100 [0.412, 1.150] | 0.903 [0.373, 1.047] |
| 64-group | 8.209 / 1.042 / 1.042 | 7.959 [2.810, 8.686] | 7.648 [2.747, 8.357] | 0.981 [0.325, 1.161] |
| 64-mix | 8.188 / 1.417 / 1.021 | 6.077 [1.886, 8.792] | 7.979 [2.469, 8.877] | 1.000 [0.650, 3.119] |
| 64-two | 8.584 / 1.083 / 1.333 | 6.705 [2.714, 8.625] | 5.250 [3.119, 8.625] | 0.994 [0.510, 2.625] |
| deep | 278.083 / 45.979 / 45.708 | 6.149 [5.610, 6.343] | 6.043 [5.694, 6.449] | 1.003 [0.955, 1.035] |
| early | 4.167 / 3.500 / 3.500 | 1.196 [0.836, 1.855] | 1.322 [1.000, 2.254] | 1.024 [0.809, 1.381] |
| edge-192-128 | 0.500 / 0.583 / 0.417 | 0.958 [0.501, 1.500] | 1.149 [0.501, 1.803] | 1.200 [0.900, 1.776] |
| edge-193-128 | 0.542 / 0.562 / 0.459 | 1.027 [0.667, 1.453] | 1.168 [0.526, 1.634] | 1.133 [0.779, 1.499] |
| edge-193-192 | 0.750 / 0.500 / 0.480 | 1.447 [0.587, 2.202] | 1.468 [0.624, 2.202] | 1.001 [0.845, 1.300] |
| edge-193-64 | 0.459 / 0.438 / 0.417 | 1.049 [0.693, 1.803] | 1.100 [0.474, 1.698] | 1.000 [0.526, 1.199] |
| idle-long | 149.812 / 150.312 / 150.209 | 0.997 [0.996, 1.000] | 0.998 [0.997, 1.001] | 1.001 [1.000, 1.001] |
| idle-short | 0.208 / 0.208 / 0.208 | 1.000 [0.995, 1.005] | 1.000 [0.995, 1.005] | 1.000 [0.995, 1.005] |
| loaded | 37.208 / 13.438 / 13.041 | 2.734 [2.671, 3.628] | 2.866 [2.658, 3.825] | 1.018 [0.952, 1.110] |
| long-both | 430.980 / 306.458 / 306.063 | 1.407 [1.372, 1.418] | 1.404 [1.378, 1.424] | 1.002 [0.995, 1.008] |
| long-miss | 1.083 / 0.917 / 0.938 | 1.210 [0.724, 1.429] | 1.115 [0.999, 1.522] | 0.978 [0.869, 1.260] |
| long-read | 90.978 / 39.709 / 40.208 | 2.267 [2.082, 2.467] | 2.260 [2.070, 2.383] | 0.998 [0.963, 1.028] |
| miss-1 | 0.708 / 0.542 / 0.542 | 1.268 [1.000, 1.311] | 1.185 [1.067, 1.384] | 1.000 [0.866, 1.233] |
| miss-4 | 1.417 / 1.417 / 1.355 | 0.972 [0.824, 1.322] | 1.015 [0.968, 1.098] | 1.046 [0.756, 1.200] |
| short-4 | 19.812 / 3.646 / 3.521 | 5.348 [4.103, 5.776] | 5.451 [4.201, 5.782] | 1.015 [0.826, 1.409] |

## Verification

480 processes, 3,686,400 scheduled insert/remove pairs and 1,571,354,142
concurrent lookups with full 16-rank checks. All four corrected versions
matched the exact serial token oracle on 79,737 queries each. All 24
Rust tests passed. The pinned PR 10 ownership lookup agrees with the
[merged query](https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell/blob/63fcf98ce0e67d8d2bec9b572d9cd36f3e3f3609/crates/ds-engine/src/model/prefix_cache.rs#L116).
Apple M6 CPU, synthetic integer metadata only. No end-to-end inference,
precision changes, GPU hours or cloud spend.

[Manifest](manifest.json) · [Raw samples](samples.json.gz) · [Source hashes](source.json)

```sh
python3 -m scripts.owner_deferred --verify experiments/BLK-015/runs/m6-33
```
