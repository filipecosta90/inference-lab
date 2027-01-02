# BLK-015 | Three hashes before the read lock

**Reject unconditional precomputation.** At 193 tokens and 23 slots
per rank, four readers with full matches and burst writes reduced
writer p95 from 16.625 µs for the guarded third scalar T to 10.833 µs
for precomputation B. The paired T/B factor was 1.504 [1.331, 1.706].
B delivered 1.138× the eager reference E but only **0.890× T**. This
misses the 95% reader floor. At 256 tokens the reader ratio was 0.892.

B does two extra hashes on a first-block miss and one extra on a
64-token match. Single-reader burst misses retained 25.1% of T and
64-token hits retained 58.5%. On a full match with one reader, the
two implementations were close at 1.006×. The branch also eliminates
a separate first-match probe, so the writer benefit cannot be assigned
solely to lock duration.

B failed the throughput floor against T in 18 of 28 conditions and
against E in eight. Writer p95 exceeded the cap in two versus T and
six versus E. The four-reader miss penalty affected both metrics.
At 257 tokens T and B both use the same longer path. Its burst B/E
throughput of 0.685 warrants separate investigation.

A repeats B. All calibration medians were inside the declared bands.
Burst-next B/A writer p95 of 0.905 was close to the lower limit and
the wide ranges for some sparse writer tails discourage conclusions
about small changes. Preserve lazy misses and try skipping redundant
comparisons once a rank reaches the maximum possible match.

## Sustained measurements

Each condition has 24 fresh processes covering all permutations of
four labels. Tables show median paired ratios, with the second and
23rd ordered values in brackets. Arm medians can give a different
ratio. Writer p95 includes queueing from scheduled arrival. The first
512 updates are separate from the following 2,048 in the [summary](summary.json).
See the [protocol](protocol.md) for workload and decision rules.

| Case | Thousand reads/s, E / T / B / A | B/E | B/T | A/B |
|---|---:|---:|---:|---:|
| burst-diverge-four | 9346.241 / 11896.202 / 10571.383 / 10570.177 | 1.133 [1.125, 1.148] | 0.889 [0.884, 1.017] | 0.999 [0.855, 1.008] |
| burst-diverge-one | 5153.209 / 7293.396 / 7356.375 / 7362.218 | 1.427 [1.398, 1.533] | 1.011 [0.991, 1.045] | 1.001 [0.987, 1.023] |
| burst-diverge-sparse | 11200.845 / 12597.229 / 12274.617 / 12273.981 | 1.096 [1.076, 1.102] | 0.974 [0.950, 0.983] | 1.000 [0.991, 1.020] |
| burst-early-four | 9945.852 / 12581.267 / 10614.654 / 10604.452 | 1.067 [1.059, 1.079] | 0.843 [0.827, 0.848] | 1.000 [0.996, 1.023] |
| burst-early-one | 5180.854 / 12819.875 / 7516.720 / 7516.847 | 1.447 [1.397, 1.463] | 0.585 [0.581, 0.592] | 1.000 [0.993, 1.023] |
| burst-early-sparse | 11200.949 / 13133.504 / 11502.559 / 11502.224 | 1.026 [1.021, 1.057] | 0.876 [0.872, 0.880] | 1.000 [0.997, 1.003] |
| burst-miss-four | 13493.600 / 13711.102 / 10517.552 / 10518.342 | 0.779 [0.773, 0.786] | 0.768 [0.741, 0.774] | 1.000 [0.996, 1.010] |
| burst-miss-one | 29608.003 / 29812.425 / 7484.813 / 7490.563 | 0.253 [0.251, 0.258] | 0.251 [0.251, 0.259] | 1.000 [0.989, 1.010] |
| burst-miss-sparse | 14675.975 / 15456.763 / 11696.036 / 11694.049 | 0.798 [0.793, 0.818] | 0.756 [0.745, 0.801] | 1.000 [0.994, 1.003] |
| burst-next | 7875.843 / 5569.125 / 5388.094 / 5385.800 | 0.685 [0.678, 0.697] | 0.980 [0.957, 1.008] | 1.001 [0.981, 1.019] |
| burst-tail | 9283.857 / 11847.776 / 10562.523 / 10566.643 | 1.139 [1.131, 1.148] | 0.892 [0.884, 0.915] | 1.001 [0.993, 1.010] |
| burst-third-four | 9284.505 / 11871.738 / 10566.661 / 10570.435 | 1.138 [1.132, 1.147] | 0.890 [0.882, 0.904] | 0.999 [0.996, 1.007] |
| burst-third-one | 5144.930 / 7248.390 / 7295.859 / 7318.044 | 1.421 [1.393, 1.448] | 1.006 [0.980, 1.073] | 1.000 [0.958, 1.028] |
| burst-third-sparse | 11238.107 / 12612.295 / 12264.451 / 12277.390 | 1.091 [1.081, 1.116] | 0.971 [0.963, 0.978] | 1.001 [0.996, 1.010] |
| steady-diverge-four | 9274.261 / 11816.719 / 10574.058 / 10564.416 | 1.139 [1.132, 1.155] | 0.895 [0.883, 0.904] | 1.000 [0.982, 1.006] |
| steady-diverge-one | 5145.654 / 7253.111 / 7354.172 / 7352.982 | 1.430 [1.410, 1.520] | 1.017 [0.995, 1.064] | 0.998 [0.964, 1.012] |
| steady-diverge-sparse | 11330.318 / 12746.850 / 12170.886 / 12160.546 | 1.074 [1.061, 1.084] | 0.955 [0.946, 0.960] | 1.000 [0.995, 1.004] |
| steady-early-four | 9877.915 / 12641.731 / 10624.918 / 10616.695 | 1.074 [1.065, 1.083] | 0.840 [0.830, 0.848] | 1.000 [0.994, 1.008] |
| steady-early-one | 5183.702 / 12826.562 / 7513.659 / 7513.624 | 1.449 [1.398, 1.462] | 0.586 [0.579, 0.597] | 1.000 [0.986, 1.019] |
| steady-early-sparse | 11324.026 / 13269.812 / 11560.208 / 11555.469 | 1.021 [1.014, 1.043] | 0.871 [0.868, 0.877] | 1.000 [0.996, 1.003] |
| steady-miss-four | 13635.473 / 13904.911 / 10551.675 / 10557.125 | 0.774 [0.768, 0.779] | 0.759 [0.755, 0.766] | 1.000 [0.965, 1.006] |
| steady-miss-one | 29645.613 / 29857.224 / 7499.631 / 7494.275 | 0.254 [0.251, 0.256] | 0.252 [0.250, 0.261] | 0.998 [0.986, 1.009] |
| steady-miss-sparse | 14241.931 / 15257.938 / 11713.243 / 11712.943 | 0.822 [0.815, 0.835] | 0.768 [0.762, 0.783] | 1.000 [0.997, 1.004] |
| steady-next | 7839.550 / 5635.896 / 5449.224 / 5430.392 | 0.700 [0.685, 0.707] | 0.975 [0.935, 1.001] | 1.001 [0.978, 1.019] |
| steady-tail | 9219.150 / 11772.784 / 10580.271 / 10565.226 | 1.147 [1.139, 1.178] | 0.899 [0.889, 0.954] | 0.999 [0.987, 1.042] |
| steady-third-four | 9212.405 / 11792.277 / 10559.845 / 10588.862 | 1.149 [1.136, 1.155] | 0.899 [0.884, 0.908] | 1.002 [0.962, 1.009] |
| steady-third-one | 5135.525 / 7204.846 / 7364.626 / 7317.800 | 1.433 [1.403, 1.534] | 1.018 [0.999, 1.045] | 0.999 [0.973, 1.017] |
| steady-third-sparse | 11363.787 / 12743.482 / 12172.998 / 12174.281 | 1.070 [1.055, 1.093] | 0.955 [0.945, 0.964] | 1.000 [0.994, 1.006] |

| Case | Writer p95 µs, E / T / B / A | E/B | T/B | B/A |
|---|---:|---:|---:|---:|
| burst-diverge-four | 13.312 / 16.500 / 11.188 / 10.709 | 1.230 [1.007, 1.495] | 1.488 [0.959, 1.938] | 1.009 [0.434, 1.559] |
| burst-diverge-one | 3.375 / 2.667 / 0.459 / 0.500 | 8.094 [4.052, 8.214] | 2.961 [1.000, 8.214] | 1.000 [0.124, 2.002] |
| burst-diverge-sparse | 10.791 / 3.812 / 0.917 / 0.917 | 11.768 [7.067, 13.334] | 4.232 [2.181, 5.000] | 1.001 [0.954, 1.552] |
| burst-early-four | 12.542 / 11.459 / 10.438 / 10.291 | 1.200 [1.051, 1.454] | 1.091 [0.814, 1.401] | 1.027 [0.872, 1.275] |
| burst-early-one | 3.375 / 0.542 / 0.541 / 0.541 | 6.271 [2.256, 6.834] | 1.002 [0.924, 1.166] | 1.000 [0.923, 1.199] |
| burst-early-sparse | 10.875 / 0.875 / 0.875 / 0.875 | 12.428 [9.810, 13.286] | 1.000 [0.952, 1.082] | 1.000 [0.954, 1.050] |
| burst-miss-four | 0.792 / 0.875 / 1.625 / 1.584 | 0.494 [0.305, 0.593] | 0.538 [0.311, 0.667] | 0.957 [0.556, 1.714] |
| burst-miss-one | 0.333 / 0.541 / 0.500 / 0.500 | 0.668 [0.616, 0.846] | 1.082 [0.847, 1.183] | 1.000 [0.847, 1.221] |
| burst-miss-sparse | 0.791 / 0.833 / 0.875 / 0.875 | 0.860 [0.473, 0.905] | 0.952 [0.644, 0.999] | 1.000 [0.954, 1.050] |
| burst-next | 13.333 / 5.188 / 6.083 / 6.438 | 2.259 [1.384, 3.574] | 0.945 [0.651, 1.840] | 0.905 [0.586, 1.696] |
| burst-tail | 13.250 / 16.688 / 11.188 / 11.083 | 1.210 [1.036, 1.495] | 1.497 [1.303, 1.905] | 1.024 [0.771, 1.279] |
| burst-third-four | 13.084 / 16.625 / 10.833 / 10.604 | 1.213 [1.007, 1.404] | 1.504 [1.331, 1.706] | 1.025 [0.875, 1.327] |
| burst-third-one | 3.375 / 1.458 / 0.417 / 0.459 | 8.094 [2.383, 8.212] | 2.301 [0.899, 8.295] | 0.999 [0.159, 3.404] |
| burst-third-sparse | 10.396 / 3.792 / 0.917 / 0.917 | 11.441 [8.324, 13.239] | 4.165 [2.410, 5.680] | 1.000 [0.912, 1.096] |
| steady-diverge-four | 18.208 / 19.312 / 16.375 / 16.229 | 1.114 [0.990, 1.189] | 1.176 [1.089, 1.276] | 1.003 [0.928, 1.158] |
| steady-diverge-one | 3.417 / 3.438 / 0.458 / 0.459 | 7.460 [4.261, 8.214] | 7.498 [2.817, 8.315] | 1.000 [0.715, 1.904] |
| steady-diverge-sparse | 15.875 / 3.938 / 0.875 / 0.875 | 17.974 [16.903, 19.239] | 4.461 [4.044, 4.953] | 1.000 [0.954, 1.048] |
| steady-early-four | 18.208 / 16.917 / 15.896 / 15.854 | 1.135 [1.050, 1.213] | 1.052 [0.990, 1.123] | 1.013 [0.931, 1.091] |
| steady-early-one | 3.417 / 0.541 / 0.417 / 0.480 | 8.192 [4.102, 8.214] | 1.199 [1.000, 1.303] | 1.000 [0.832, 1.202] |
| steady-early-sparse | 15.917 / 0.875 / 0.875 / 0.875 | 18.191 [16.676, 19.333] | 1.000 [0.952, 1.050] | 1.000 [0.952, 1.050] |
| steady-miss-four | 0.792 / 0.875 / 3.437 / 3.416 | 0.247 [0.226, 0.667] | 0.268 [0.244, 0.877] | 1.006 [0.506, 1.729] |
| steady-miss-one | 0.333 / 0.500 / 0.542 / 0.542 | 0.616 [0.571, 0.750] | 0.920 [0.769, 1.410] | 1.000 [0.856, 1.166] |
| steady-miss-sparse | 0.750 / 0.833 / 0.875 / 0.875 | 0.857 [0.857, 1.138] | 0.952 [0.852, 1.049] | 1.000 [0.953, 1.050] |
| steady-next | 18.208 / 10.938 / 11.521 / 11.812 | 1.571 [1.356, 3.000] | 0.967 [0.473, 1.429] | 1.006 [0.675, 2.019] |
| steady-tail | 18.271 / 19.145 / 16.562 / 16.416 | 1.115 [1.063, 2.096] | 1.164 [1.078, 1.250] | 1.031 [0.886, 1.104] |
| steady-third-four | 18.166 / 19.167 / 16.459 / 16.125 | 1.111 [1.034, 1.264] | 1.175 [1.088, 1.317] | 1.021 [0.915, 1.146] |
| steady-third-one | 3.417 / 3.458 / 0.459 / 0.521 | 7.407 [3.370, 8.194] | 7.444 [1.778, 8.293] | 1.000 [0.594, 1.300] |
| steady-third-sparse | 15.959 / 3.792 / 0.875 / 0.875 | 18.166 [16.208, 19.382] | 4.286 [3.792, 5.286] | 1.000 [0.954, 1.091] |

## Verification

672 processes, 6,881,280 scheduled insert/remove pairs and 73,391,644,244
concurrent lookups with full 16-rank checks. All four corrected
implementations matched the exact serial oracle on 79,737 queries
each. See the [release tests and environment](system.txt). Synthetic
Apple M6 CPU metadata only. No inference, GPU hours or cloud spend.

[Manifest](manifest.json) · [Raw samples](samples.json.gz) · [Build hashes](source.json)

```sh
python3 -m scripts.owner_before --verify experiments/BLK-015/runs/m6-36
```
