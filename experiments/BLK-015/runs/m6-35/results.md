# BLK-015 | Slower write arrivals with the eager reference

**The third-scalar chain (T) delivered 3.200× eager (E) throughput
[3.127, 3.221] for four long mixed readers and 1,000 steady updates/s.**
Writer p95 fell from 99.438 to 46.291 µs, a paired factor of 2.149
[2.121, 2.189]. Both primary criteria passed. Under bursts at the
same average rate T delivered 3.150× E reads and p95 fell from
249.188 to 41.416 µs.

These contrasts include the entire chain design. Lazy hashing (L)
already delivered 343,778 reads/s versus 112,956 for E with steady
arrivals. T delivered 361,529 reads/s, a 5.2% paired gain over L.
Long prompts do not enter the three-block branch. E uses the eager
slot-corrected lookup from PR 10. A executes the same code as T
again with a fresh index.

## Failed controls

- T passed every reader floor against E. Against L, sparse 193-token
  prompts matched through two or three blocks missed the 95% floor
  under both arrival patterns. The two-block match reached 91.9%
  of L at steady arrivals and 92.1% with bursts.
- On four readers and 23 entries per rank, 193-token full matches
  gained 26.1% over E with bursts. Writer p95 rose from 13.229 to
  16.709 µs. The paired E/T range [0.730, 0.920] favored E. This
  also failed against L. Burst third-full and third-early failed the
  writer limit versus L too.
- T missed the E writer limit on both four-reader first-block miss
  workloads. These cells also failed identical-code calibration.
  T/A writer ratios were 0.821 steady and 1.322 in bursts. All reader
  calibrations passed. Retain the writer failures and avoid attributing
  those two noisy differences to a particular implementation.

Keep experimental. Next measure moving all three hashes before the
read guard for the short branch, with explicit short miss controls.

## Sustained measurements

Each condition has 24 fresh processes covering all permutations of
four labels. Tables show median paired ratios, with the second and
23rd ordered values in brackets. Arm medians can give a different
ratio. Writer p95 includes queueing from scheduled arrival. The first
512 updates are separate from the following 2,048 in the [summary](summary.json).
See the [protocol](protocol.md) for workload and decision rules.

| Case | Thousand reads/s, E / L / T / A | T/E | T/L | A/T |
|---|---:|---:|---:|---:|
| burst-dense-mix | 941.271 / 1098.589 / 1279.203 / 1276.245 | 1.359 [1.328, 1.368] | 1.163 [1.136, 1.175] | 0.999 [0.977, 1.023] |
| burst-long-both | 114.334 / 351.835 / 362.595 / 362.315 | 3.172 [3.109, 3.196] | 1.029 [1.011, 1.129] | 1.000 [0.989, 1.010] |
| burst-long-deep | 92.086 / 120.252 / 122.776 / 122.751 | 1.330 [1.282, 1.352] | 1.025 [1.008, 1.059] | 1.003 [0.986, 1.024] |
| burst-long-early | 132.650 / 10962.281 / 12018.500 / 12033.155 | 90.574 [83.635, 91.336] | 1.098 [1.048, 1.132] | 1.001 [0.986, 1.011] |
| burst-long-four | 116.110 / 357.382 / 365.695 / 366.121 | 3.150 [3.100, 3.170] | 1.023 [1.005, 1.029] | 1.001 [0.992, 1.012] |
| burst-long-one | 30.194 / 102.067 / 110.129 / 110.074 | 3.639 [3.356, 3.691] | 1.078 [1.053, 1.097] | 1.001 [0.989, 1.022] |
| burst-miss | 12154.620 / 12325.966 / 12313.973 / 12329.381 | 1.014 [1.010, 1.023] | 1.000 [0.991, 1.012] | 1.000 [0.995, 1.004] |
| burst-sparse-full | 2071.806 / 3300.880 / 3137.701 / 3133.995 | 1.512 [1.479, 1.562] | 0.950 [0.944, 0.988] | 0.998 [0.967, 1.013] |
| burst-sparse-mix | 2079.698 / 3666.405 / 3548.360 / 3546.482 | 1.703 [1.670, 1.763] | 0.970 [0.953, 0.995] | 1.004 [0.974, 1.043] |
| burst-third-diverge | 5144.178 / 7855.453 / 7212.486 / 7255.313 | 1.408 [1.383, 1.446] | 0.921 [0.909, 0.950] | 1.000 [0.984, 1.025] |
| burst-third-early | 5160.431 / 10136.603 / 12812.214 / 12809.190 | 2.476 [2.419, 2.495] | 1.263 [1.247, 1.275] | 1.000 [0.978, 1.007] |
| burst-third-four | 9372.277 / 10253.739 / 11824.358 / 11864.284 | 1.261 [1.250, 1.278] | 1.155 [1.135, 1.183] | 1.001 [0.983, 1.017] |
| burst-third-full | 5159.996 / 7620.471 / 7215.328 / 7200.530 | 1.403 [1.376, 1.437] | 0.947 [0.933, 0.970] | 0.999 [0.975, 1.025] |
| steady-dense-mix | 941.601 / 1097.874 / 1276.566 / 1280.418 | 1.356 [1.282, 1.362] | 1.160 [1.124, 1.173] | 1.001 [0.988, 1.030] |
| steady-long-both | 112.985 / 345.129 / 360.268 / 361.025 | 3.197 [3.138, 3.217] | 1.044 [1.025, 1.055] | 1.000 [0.993, 1.009] |
| steady-long-deep | 90.986 / 117.924 / 122.390 / 122.142 | 1.346 [1.274, 1.354] | 1.039 [1.011, 1.048] | 0.997 [0.935, 1.011] |
| steady-long-early | 130.413 / 10979.325 / 11878.092 / 11882.003 | 91.185 [90.178, 91.691] | 1.082 [1.040, 1.139] | 1.000 [0.988, 1.015] |
| steady-long-four | 112.956 / 343.778 / 361.529 / 361.105 | 3.200 [3.127, 3.221] | 1.052 [1.023, 1.060] | 0.999 [0.988, 1.018] |
| steady-long-one | 30.066 / 101.758 / 111.439 / 111.373 | 3.706 [3.627, 3.729] | 1.095 [1.088, 1.135] | 1.000 [0.989, 1.006] |
| steady-miss | 12019.222 / 12245.035 / 11999.432 / 12019.819 | 1.000 [0.986, 1.008] | 0.981 [0.971, 0.989] | 1.002 [0.970, 1.005] |
| steady-sparse-full | 2068.385 / 3306.314 / 3134.019 / 3132.544 | 1.516 [1.485, 1.618] | 0.951 [0.937, 1.007] | 0.998 [0.931, 1.061] |
| steady-sparse-mix | 2077.395 / 3688.635 / 3551.407 / 3552.008 | 1.709 [1.683, 1.731] | 0.967 [0.950, 1.000] | 1.001 [0.944, 1.035] |
| steady-third-diverge | 5164.280 / 7859.684 / 7209.494 / 7200.754 | 1.395 [1.381, 1.431] | 0.919 [0.911, 0.946] | 1.000 [0.985, 1.020] |
| steady-third-early | 5174.635 / 10144.435 / 12814.259 / 12806.917 | 2.473 [2.416, 2.495] | 1.262 [1.228, 1.269] | 0.999 [0.986, 1.006] |
| steady-third-four | 9279.489 / 10153.468 / 11690.835 / 11667.756 | 1.258 [1.229, 1.276] | 1.148 [1.133, 1.165] | 0.997 [0.989, 1.012] |
| steady-third-full | 5140.273 / 7620.430 / 7206.697 / 7211.605 | 1.406 [1.360, 1.441] | 0.947 [0.926, 0.969] | 1.000 [0.987, 1.024] |

| Case | Writer p95 µs, E / L / T / A | E/T | L/T | T/A |
|---|---:|---:|---:|---:|
| burst-dense-mix | 11.104 / 10.125 / 3.479 / 3.458 | 3.191 [2.976, 3.373] | 2.928 [2.595, 3.085] | 1.000 [0.988, 1.012] |
| burst-idle | 150.646 / 150.000 / 150.355 / 150.333 | 1.000 [0.945, 1.007] | 0.997 [0.941, 1.006] | 1.000 [0.991, 1.065] |
| burst-long-both | 524.396 / 477.979 / 323.146 / 325.458 | 1.617 [1.548, 1.675] | 1.479 [1.409, 1.545] | 0.995 [0.976, 1.030] |
| burst-long-deep | 358.729 / 284.583 / 48.396 / 48.041 | 7.257 [6.196, 8.087] | 5.952 [5.176, 6.329] | 1.006 [0.946, 1.107] |
| burst-long-early | 263.292 / 12.458 / 10.771 / 10.875 | 23.786 [21.558, 28.952] | 1.139 [1.000, 1.776] | 0.994 [0.729, 1.299] |
| burst-long-four | 249.188 / 92.334 / 41.416 / 41.396 | 6.092 [5.398, 6.827] | 2.191 [2.042, 2.437] | 1.006 [0.967, 1.053] |
| burst-long-one | 38.687 / 29.959 / 12.917 / 12.875 | 2.979 [2.812, 3.330] | 2.330 [2.209, 2.685] | 1.005 [0.948, 1.055] |
| burst-miss | 1.625 / 2.604 / 2.688 / 1.896 | 0.633 [0.396, 1.026] | 0.984 [0.461, 2.486] | 1.322 [0.550, 2.055] |
| burst-sparse-full | 3.375 / 3.375 / 0.417 / 0.416 | 8.094 [7.353, 8.214] | 8.094 [7.353, 8.194] | 1.000 [0.908, 1.112] |
| burst-sparse-mix | 3.375 / 3.375 / 0.417 / 0.417 | 8.094 [7.369, 8.194] | 8.094 [7.369, 8.192] | 1.000 [0.998, 1.098] |
| burst-third-diverge | 3.375 / 3.354 / 3.416 / 3.375 | 0.994 [0.976, 4.500] | 0.988 [0.222, 4.500] | 1.012 [0.947, 4.556] |
| burst-third-early | 3.375 / 0.458 / 0.542 / 0.542 | 6.238 [5.789, 6.316] | 0.845 [0.786, 0.848] | 1.000 [0.800, 1.002] |
| burst-third-four | 13.229 / 12.938 / 16.709 / 16.833 | 0.788 [0.730, 0.920] | 0.780 [0.721, 0.885] | 0.989 [0.931, 1.179] |
| burst-third-full | 3.375 / 0.792 / 3.375 / 3.375 | 1.000 [0.976, 4.500] | 0.400 [0.198, 4.444] | 1.000 [0.220, 4.320] |
| steady-dense-mix | 9.187 / 3.500 / 3.500 / 3.500 | 2.616 [1.566, 2.738] | 1.006 [1.000, 1.339] | 1.000 [0.988, 1.012] |
| steady-idle | 28.166 / 27.626 / 27.709 / 27.750 | 1.014 [0.978, 1.041] | 0.997 [0.947, 1.051] | 1.000 [0.961, 1.040] |
| steady-long-both | 128.855 / 112.145 / 75.646 / 75.750 | 1.697 [1.686, 1.730] | 1.480 [1.452, 1.501] | 0.999 [0.993, 1.013] |
| steady-long-deep | 105.938 / 91.125 / 47.624 / 47.646 | 2.228 [2.197, 2.253] | 1.917 [1.882, 1.968] | 1.000 [0.972, 1.017] |
| steady-long-early | 81.688 / 17.729 / 16.584 / 16.437 | 4.910 [4.709, 5.270] | 1.055 [0.961, 1.146] | 1.011 [0.914, 1.075] |
| steady-long-four | 99.438 / 83.063 / 46.291 / 46.166 | 2.149 [2.121, 2.189] | 1.794 [1.747, 1.851] | 1.001 [0.985, 1.011] |
| steady-long-one | 41.062 / 31.812 / 13.333 / 13.438 | 3.088 [2.975, 5.000] | 2.404 [2.291, 2.527] | 0.991 [0.966, 1.019] |
| steady-miss | 1.604 / 3.458 / 1.812 / 2.479 | 0.801 [0.358, 2.516] | 1.788 [0.758, 2.636] | 0.821 [0.494, 1.611] |
| steady-sparse-full | 3.417 / 3.416 / 0.438 / 0.417 | 8.103 [6.304, 8.214] | 8.143 [6.304, 8.214] | 1.000 [0.771, 1.300] |
| steady-sparse-mix | 3.417 / 3.417 / 0.417 / 0.458 | 8.113 [5.785, 8.194] | 8.143 [4.958, 8.214] | 1.000 [0.894, 1.150] |
| steady-third-diverge | 3.416 / 3.416 / 3.458 / 3.417 | 0.988 [0.988, 1.397] | 0.988 [0.134, 1.012] | 1.000 [0.988, 1.012] |
| steady-third-early | 3.417 / 0.500 / 0.542 / 0.542 | 6.309 [6.303, 6.916] | 0.923 [0.845, 1.000] | 1.000 [0.923, 1.084] |
| steady-third-four | 18.188 / 18.062 / 19.333 / 19.083 | 0.933 [0.911, 1.041] | 0.939 [0.878, 1.012] | 1.013 [0.966, 1.078] |
| steady-third-full | 3.417 / 3.438 / 3.417 / 3.417 | 1.000 [0.988, 1.390] | 1.000 [0.145, 1.037] | 1.000 [0.976, 1.193] |

## Verification

672 processes, 6,881,280 scheduled insert/remove pairs and 31,071,517,378
concurrent lookups with full 16-rank checks. All four corrected
implementations matched the exact serial oracle on 79,737 queries
each. See the [release tests and environment](system.txt). Synthetic
Apple M6 CPU metadata only. No inference, GPU hours or cloud spend.

[Manifest](manifest.json) · [Raw samples](samples.json.gz) · [Build hashes](source.json)

```sh
python3 -m scripts.owner_pulse --verify experiments/BLK-015/runs/m6-35
```
