# BLK-015 | Skip slots after a complete match on a rank

**The primary test passed, but the writer limits rule out adoption.**
At 23 slots per rank with shared prefixes, four readers and burst
writes, the extra check R improved throughput over the guarded third
scalar T by 7.1% [5.6%, 9.0%]. Writer p95 was 9.375 µs versus 16.646
for T and 13.104 for eager E. At 64 slots the R/T reader ratio reached
1.813 [1.703, 1.849]. Steady shared reads at 23 slots gained 7.6%.

## Where the benefit disappears

With one full match among 22 entries sharing only 128 tokens per rank,
putting the match first gained 9.6% over T under bursts. Putting it last
gave 0.987×. A rank reaches the bound too late to skip any work in the
second case. With unrelated peers the same first/last ratios were 1.001
and 0.981. With a single slot per rank and four readers the ratio was
0.998. The synthetic all-shared layout overstates the general gain.

All reader medians cleared both 95% floors. Four writer medians failed
the cap versus T (burst-last, burst-middle, burst-mix, steady-last).
Four failed against E (burst-near-last, burst-diverge, burst-miss,
steady-miss). The latter two ratios were both near the cutoff at 0.905.
Only burst-sparse triggered the identical-code calibration flag, with
R/A p95 of 0.897. Several other writer ranges span parity. Keep the
reader result separate from the noisy writer estimates.

Test the rank bound on its own in the eager implementation, including
longer prompts. That checks whether the idea needs any changes to hash
storage, locking, or allocation.

## Sustained measurements

Each condition has 24 fresh processes covering all permutations of
four labels. Tables show median paired ratios, with the second and
23rd ordered values in brackets. Arm medians can give a different
ratio. Writer p95 includes queueing from scheduled arrival. The first
512 updates are separate from the following 2,048 in the [summary](summary.json).
See the [protocol](protocol.md) for workload and decision rules.

| Case | Thousand reads/s, E / T / R / A | R/E | R/T | A/R |
|---|---:|---:|---:|---:|
| burst-dense | 5670.419 / 6823.729 / 12336.740 / 12347.206 | 2.177 [2.083, 2.197] | 1.813 [1.703, 1.849] | 1.002 [0.992, 1.014] |
| burst-diverge | 9344.579 / 11839.724 / 11542.493 / 11541.595 | 1.237 [1.195, 1.248] | 0.976 [0.942, 1.003] | 1.000 [0.991, 1.013] |
| burst-early | 9923.314 / 12614.297 / 12724.611 / 12699.974 | 1.283 [1.270, 1.297] | 1.009 [0.990, 1.023] | 0.999 [0.972, 1.006] |
| burst-first | 11393.745 / 12597.874 / 12622.549 / 12625.381 | 1.109 [1.098, 1.118] | 1.001 [0.992, 1.009] | 1.001 [0.993, 1.033] |
| burst-last | 11119.862 / 12627.108 / 12379.505 / 12371.532 | 1.114 [1.095, 1.128] | 0.981 [0.968, 0.991] | 1.000 [0.994, 1.014] |
| burst-middle | 11271.225 / 12623.430 / 12506.058 / 12485.853 | 1.110 [1.099, 1.122] | 0.990 [0.922, 0.995] | 1.000 [0.988, 1.005] |
| burst-miss | 13513.332 / 13699.900 / 13709.672 / 13710.952 | 1.014 [0.996, 1.022] | 1.001 [0.971, 1.011] | 1.000 [0.993, 1.016] |
| burst-mix | 11182.141 / 12670.997 / 12542.745 / 12552.492 | 1.120 [1.077, 1.131] | 0.990 [0.984, 1.019] | 1.000 [0.996, 1.005] |
| burst-mix-shared | 9344.684 / 11190.107 / 11685.956 / 11676.978 | 1.251 [1.241, 1.295] | 1.044 [1.038, 1.058] | 1.000 [0.984, 1.006] |
| burst-near-first | 9540.263 / 11515.469 / 12633.518 / 12627.625 | 1.325 [1.316, 1.338] | 1.096 [1.088, 1.161] | 0.999 [0.995, 1.006] |
| burst-near-last | 9509.634 / 11556.205 / 11398.603 / 11409.117 | 1.199 [1.147, 1.211] | 0.987 [0.974, 1.026] | 1.001 [0.984, 1.035] |
| burst-shared | 9285.606 / 11806.137 / 12626.472 / 12640.159 | 1.358 [1.352, 1.405] | 1.071 [1.056, 1.090] | 1.002 [0.997, 1.010] |
| burst-single | 5137.536 / 7213.049 / 7228.858 / 7226.425 | 1.409 [1.388, 1.451] | 1.001 [0.981, 1.026] | 1.000 [0.978, 1.019] |
| burst-sparse | 11252.669 / 12606.667 / 12587.660 / 12592.486 | 1.118 [1.106, 1.132] | 0.998 [0.983, 1.004] | 1.001 [0.994, 1.022] |
| steady-dense | 5627.793 / 6792.575 / 12371.490 / 12308.706 | 2.195 [2.143, 2.227] | 1.825 [1.780, 1.895] | 0.999 [0.972, 1.018] |
| steady-diverge | 9274.772 / 11750.781 / 11517.286 / 11508.918 | 1.243 [1.228, 1.254] | 0.979 [0.971, 1.010] | 1.001 [0.992, 1.023] |
| steady-early | 9873.725 / 12673.486 / 12793.695 / 12817.709 | 1.298 [1.288, 1.306] | 1.010 [1.001, 1.027] | 1.000 [0.986, 1.015] |
| steady-first | 11332.776 / 12624.177 / 12669.781 / 12686.534 | 1.119 [1.106, 1.149] | 1.005 [0.995, 1.013] | 1.000 [0.993, 1.005] |
| steady-last | 11061.229 / 12743.064 / 12488.669 / 12527.659 | 1.131 [1.115, 1.165] | 0.982 [0.973, 0.996] | 1.002 [0.984, 1.007] |
| steady-middle | 11241.976 / 12681.988 / 12523.788 / 12518.436 | 1.114 [1.104, 1.123] | 0.987 [0.981, 0.997] | 0.999 [0.995, 1.008] |
| steady-miss | 13676.141 / 13871.714 / 13882.016 / 13884.474 | 1.014 [1.004, 1.021] | 1.001 [0.993, 1.013] | 1.000 [0.985, 1.007] |
| steady-mix | 11175.860 / 12759.121 / 12568.363 / 12555.774 | 1.123 [1.110, 1.134] | 0.985 [0.977, 0.991] | 0.999 [0.992, 1.005] |
| steady-mix-shared | 9307.783 / 11159.270 / 11679.380 / 11698.522 | 1.254 [1.245, 1.266] | 1.047 [1.040, 1.052] | 1.002 [0.969, 1.006] |
| steady-near-first | 9485.933 / 11479.140 / 12663.024 / 12676.986 | 1.337 [1.321, 1.361] | 1.102 [1.084, 1.116] | 0.999 [0.996, 1.014] |
| steady-near-last | 9453.034 / 11533.109 / 11327.420 / 11348.595 | 1.201 [1.189, 1.221] | 0.984 [0.976, 1.001] | 1.001 [0.978, 1.009] |
| steady-shared | 9224.052 / 11770.644 / 12690.241 / 12683.229 | 1.375 [1.354, 1.384] | 1.076 [1.062, 1.096] | 0.999 [0.995, 1.033] |
| steady-single | 5149.492 / 7297.948 / 7226.192 / 7219.955 | 1.408 [1.385, 1.456] | 0.992 [0.973, 1.013] | 1.001 [0.989, 1.015] |
| steady-sparse | 11396.206 / 12749.516 / 12741.909 / 12729.298 | 1.119 [1.106, 1.127] | 0.999 [0.988, 1.005] | 0.999 [0.994, 1.008] |

| Case | Writer p95 µs, E / T / R / A | E/R | T/R | R/A |
|---|---:|---:|---:|---:|
| burst-dense | 13.771 / 17.375 / 11.750 / 11.916 | 1.180 [1.060, 1.298] | 1.477 [1.010, 1.734] | 0.989 [0.701, 1.196] |
| burst-diverge | 12.854 / 16.521 / 16.479 / 16.750 | 0.782 [0.700, 0.909] | 1.003 [0.902, 1.085] | 0.985 [0.824, 1.041] |
| burst-early | 13.062 / 11.396 / 11.604 / 11.771 | 1.151 [0.984, 1.408] | 0.963 [0.825, 1.282] | 0.981 [0.719, 1.207] |
| burst-first | 12.646 / 10.000 / 9.396 / 9.291 | 1.353 [1.126, 1.993] | 1.035 [0.782, 1.483] | 1.049 [0.639, 1.434] |
| burst-last | 12.729 / 8.521 / 11.000 / 10.000 | 1.198 [1.032, 1.456] | 0.792 [0.533, 1.047] | 1.047 [0.856, 1.256] |
| burst-middle | 12.604 / 8.687 / 9.313 / 9.688 | 1.320 [1.050, 1.703] | 0.852 [0.486, 1.177] | 0.999 [0.712, 1.328] |
| burst-miss | 0.792 / 0.875 / 0.875 / 0.875 | 0.905 [0.843, 0.953] | 1.000 [0.451, 1.100] | 1.000 [0.952, 1.645] |
| burst-mix | 12.646 / 8.021 / 9.542 / 10.250 | 1.351 [0.634, 1.618] | 0.859 [0.287, 1.494] | 0.918 [0.731, 1.300] |
| burst-mix-shared | 12.771 / 12.896 / 11.625 / 11.562 | 1.108 [0.924, 1.418] | 1.092 [0.984, 1.246] | 1.014 [0.886, 1.204] |
| burst-near-first | 13.104 / 16.813 / 9.334 / 9.229 | 1.411 [1.189, 2.013] | 1.829 [1.590, 2.548] | 1.028 [0.636, 1.376] |
| burst-near-last | 12.875 / 16.833 / 16.625 / 16.625 | 0.775 [0.710, 0.853] | 1.018 [0.936, 1.091] | 0.994 [0.930, 1.551] |
| burst-shared | 13.104 / 16.646 / 9.375 / 8.875 | 1.449 [1.096, 1.808] | 1.765 [1.289, 2.316] | 0.991 [0.821, 1.326] |
| burst-single | 3.375 / 2.896 / 3.354 / 3.375 | 1.012 [0.976, 4.500] | 1.000 [0.231, 4.556] | 1.006 [0.234, 1.291] |
| burst-sparse | 10.938 / 3.938 / 3.709 / 3.938 | 3.023 [2.191, 4.030] | 1.113 [0.708, 2.176] | 0.897 [0.600, 1.518] |
| steady-dense | 18.834 / 20.000 / 17.208 / 17.250 | 1.110 [1.029, 1.300] | 1.156 [1.106, 1.304] | 0.995 [0.910, 1.111] |
| steady-diverge | 18.334 / 18.938 / 19.209 / 19.416 | 0.958 [0.918, 0.993] | 0.989 [0.893, 1.029] | 0.998 [0.921, 1.035] |
| steady-early | 18.270 / 16.750 / 17.166 / 17.166 | 1.070 [1.000, 1.136] | 0.973 [0.881, 1.083] | 1.001 [0.937, 1.062] |
| steady-first | 17.667 / 15.812 / 15.062 / 15.188 | 1.201 [1.125, 2.852] | 1.061 [0.960, 1.164] | 0.985 [0.908, 1.119] |
| steady-last | 17.980 / 14.459 / 16.730 / 16.250 | 1.078 [1.009, 1.161] | 0.880 [0.824, 1.093] | 1.002 [0.933, 1.076] |
| steady-middle | 18.021 / 15.292 / 15.916 / 15.875 | 1.126 [1.065, 1.263] | 0.956 [0.830, 1.059] | 1.013 [0.940, 1.084] |
| steady-miss | 0.792 / 0.875 / 0.875 / 0.875 | 0.905 [0.780, 0.953] | 1.000 [0.840, 1.050] | 1.000 [0.953, 1.050] |
| steady-mix | 17.854 / 14.312 / 15.938 / 15.854 | 1.122 [1.050, 1.193] | 0.912 [0.843, 1.018] | 1.009 [0.894, 1.111] |
| steady-mix-shared | 18.291 / 17.917 / 17.188 / 17.479 | 1.060 [1.012, 1.107] | 1.034 [1.005, 1.091] | 0.998 [0.946, 1.042] |
| steady-near-first | 18.208 / 19.479 / 15.437 / 15.125 | 1.192 [1.114, 1.347] | 1.269 [1.201, 1.401] | 1.035 [0.940, 1.103] |
| steady-near-last | 18.334 / 19.416 / 19.416 / 19.333 | 0.948 [0.890, 0.980] | 1.001 [0.967, 1.052] | 0.996 [0.956, 1.024] |
| steady-shared | 18.291 / 19.104 / 15.084 / 15.063 | 1.221 [1.151, 5.815] | 1.259 [1.196, 2.784] | 0.993 [0.879, 1.128] |
| steady-single | 3.416 / 3.417 / 3.417 / 3.438 | 0.994 [0.976, 1.859] | 1.000 [0.988, 1.038] | 1.000 [0.963, 1.013] |
| steady-sparse | 15.812 / 4.125 / 4.083 / 3.833 | 3.829 [2.829, 4.367] | 0.981 [0.889, 1.161] | 1.017 [0.884, 1.209] |

## Verification

672 processes, 6,881,280 scheduled insert/remove pairs and 77,463,396,023
concurrent lookups with full 16-rank checks. All four corrected
implementations matched the exact serial oracle on 79,737 queries
each. See the [release tests and environment](system.txt). Synthetic
Apple M6 CPU metadata only. No inference, GPU hours or cloud spend.

[Manifest](manifest.json) · [Raw samples](samples.json.gz) · [Build hashes](source.json)

```sh
python3 -m scripts.owner_rank --verify experiments/BLK-015/runs/m6-37
```
