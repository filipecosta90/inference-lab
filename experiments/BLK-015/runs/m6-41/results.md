# BLK-015 | Mixed first-block hits and misses

**Guarded reuse passed the balanced test.** With 65 tokens, 23 slots
per rank, four readers and steady writes, reader throughput increased
15.7% [14.3%, 16.9%] versus eager. Writer p95 fell from 3.875 to
0.792 µs. The second pair gained 15.6%. With burst writes the primary
pair gained 15.6% and p95 fell from 3.667 to 0.792 µs.

## Limits of this result

* With 50% misses, steady throughput increased 49.8% with one reader
  and 9.4% with eight. Eight readers delivered fewer aggregate queries
  than four in both arms. Concurrency scaling needs separate testing.
* All-miss writer p95 was at parity in both schedules. Reads were within
  0.4% of eager. This agrees with the [probe study](../m6-40/results.md).
* At 193 tokens and 50% misses the steady read ratio was 1.010
  [0.998, 1.028]. Do not project the 65-token result onto longer prompts.
  Synthetic repeated prompts also do not represent a production trace.
* All 20 conditions cleared the two adoption thresholds for G/E and A/C.
  Identical-code reader medians stayed in band. Four writer controls
  exceeded the calibration limits. E/C was 1.133 on burst-dense and
  0.899 on steady-mostly-miss. G/A was 1.133 on steady-dense and 1.184
  on burst-three. The primary condition showed no calibration flags.

Keep the candidate in the lab. The next measurement should include
the scheduler work that uses this vector, partial matches and the cost
of fallback after a miss. A full query result does not guarantee that
the matching rank has a free slot.

## Sustained measurements

Each condition has 24 fresh processes covering all permutations of
four labels. Tables show median paired ratios, with the second and
23rd ordered values in brackets. Arm medians can give a different
ratio. Writer p95 includes queueing from scheduled arrival. The first
512 updates are separate from the following 2,048 in the [summary](summary.json).
See the [protocol](protocol.md) for workload and decision rules.

| Case | Thousand reads/s, E / C / G / A | G/E | A/C | C/E | A/G |
|---|---:|---:|---:|---:|---:|
| burst-balanced | 11237.001 / 11230.493 / 12988.150 / 12968.845 | 1.156 [1.144, 1.172] | 1.155 [1.142, 1.165] | 1.000 [0.988, 1.013] | 0.999 [0.993, 1.012] |
| burst-dense | 10232.095 / 10230.626 / 12188.175 / 12175.245 | 1.192 [1.180, 1.209] | 1.191 [1.175, 1.239] | 0.999 [0.964, 1.010] | 0.998 [0.987, 1.006] |
| burst-eight | 8992.739 / 8959.692 / 9828.658 / 9785.051 | 1.093 [1.073, 1.110] | 1.094 [1.074, 1.112] | 0.997 [0.984, 1.011] | 0.996 [0.980, 1.014] |
| burst-last | 11369.719 / 11367.889 / 13121.475 / 13128.633 | 1.153 [1.128, 1.159] | 1.154 [1.139, 1.167] | 1.000 [0.995, 1.007] | 1.001 [0.995, 1.011] |
| burst-miss | 13453.748 / 13434.962 / 13431.934 / 13464.559 | 0.999 [0.992, 1.007] | 1.001 [0.981, 1.007] | 0.999 [0.996, 1.007] | 1.002 [0.992, 1.006] |
| burst-mostly-hit | 11557.709 / 11561.705 / 12864.617 / 12842.416 | 1.114 [1.105, 1.124] | 1.112 [1.102, 1.123] | 1.000 [0.990, 1.010] | 0.999 [0.990, 1.006] |
| burst-mostly-miss | 12295.977 / 12289.820 / 13419.539 / 13404.867 | 1.090 [1.083, 1.101] | 1.090 [1.084, 1.103] | 0.999 [0.989, 1.017] | 1.000 [0.994, 1.008] |
| burst-single | 6821.644 / 6824.102 / 10199.293 / 10186.641 | 1.495 [1.473, 1.532] | 1.496 [1.451, 1.530] | 1.001 [0.984, 1.014] | 1.000 [0.993, 1.002] |
| burst-sparse | 12102.834 / 12096.981 / 15052.391 / 15058.799 | 1.245 [1.227, 1.263] | 1.244 [1.236, 1.259] | 1.001 [0.990, 1.011] | 1.000 [0.996, 1.006] |
| burst-three | 10957.053 / 10968.076 / 11145.552 / 11123.384 | 1.018 [1.008, 1.025] | 1.014 [1.005, 1.031] | 1.000 [0.992, 1.007] | 0.998 [0.989, 1.006] |
| steady-balanced | 11114.153 / 11119.141 / 12873.498 / 12874.972 | 1.157 [1.143, 1.169] | 1.156 [1.149, 1.169] | 1.001 [0.988, 1.007] | 1.000 [0.992, 1.008] |
| steady-dense | 10156.897 / 10152.914 / 12117.202 / 12099.105 | 1.192 [1.183, 1.212] | 1.193 [1.180, 1.199] | 0.999 [0.992, 1.010] | 0.998 [0.989, 1.004] |
| steady-eight | 9034.565 / 9035.015 / 9891.237 / 9915.132 | 1.094 [1.074, 1.114] | 1.095 [1.075, 1.117] | 1.001 [0.984, 1.022] | 1.000 [0.989, 1.018] |
| steady-last | 11276.756 / 11276.505 / 13019.285 / 13035.441 | 1.154 [1.149, 1.161] | 1.156 [1.147, 1.162] | 1.001 [0.994, 1.005] | 1.000 [0.996, 1.006] |
| steady-miss | 13458.966 / 13447.694 / 13419.706 / 13429.734 | 0.997 [0.987, 1.006] | 0.997 [0.988, 1.009] | 1.000 [0.994, 1.008] | 1.001 [0.993, 1.008] |
| steady-mostly-hit | 11389.140 / 11369.115 / 12759.571 / 12743.122 | 1.123 [1.113, 1.138] | 1.120 [1.114, 1.133] | 0.999 [0.989, 1.013] | 0.999 [0.991, 1.003] |
| steady-mostly-miss | 12206.512 / 12193.290 / 13347.936 / 13341.784 | 1.092 [1.078, 1.099] | 1.094 [1.082, 1.108] | 0.998 [0.986, 1.004] | 1.000 [0.995, 1.012] |
| steady-single | 6821.614 / 6840.483 / 10212.582 / 10216.980 | 1.498 [1.442, 1.548] | 1.501 [1.453, 1.549] | 0.997 [0.980, 1.033] | 1.001 [0.994, 1.004] |
| steady-sparse | 12029.386 / 12014.257 / 14845.101 / 14842.962 | 1.234 [1.227, 1.248] | 1.237 [1.225, 1.247] | 1.000 [0.987, 1.007] | 0.999 [0.996, 1.008] |
| steady-three | 10879.276 / 10876.074 / 10981.090 / 10991.541 | 1.010 [0.998, 1.028] | 1.010 [0.997, 1.033] | 1.000 [0.984, 1.013] | 1.001 [0.989, 1.013] |

| Case | Writer p95 µs, E / C / G / A | E/G | C/A | E/C | G/A |
|---|---:|---:|---:|---:|---:|
| burst-balanced | 3.667 / 3.833 / 0.792 / 0.792 | 4.629 [4.000, 8.954] | 4.716 [4.252, 9.219] | 1.006 [0.491, 1.562] | 1.000 [0.948, 1.105] |
| burst-dense | 6.604 / 5.375 / 2.125 / 1.855 | 3.137 [1.494, 4.824] | 2.795 [2.048, 5.462] | 1.133 [0.596, 2.032] | 1.091 [0.573, 2.778] |
| burst-eight | 2.792 / 2.708 / 2.500 / 2.521 | 1.094 [1.000, 1.306] | 1.083 [1.015, 1.167] | 1.008 [0.912, 1.222] | 1.008 [0.952, 1.087] |
| burst-last | 2.688 / 2.333 / 0.792 / 0.792 | 3.315 [1.750, 4.478] | 2.869 [1.843, 4.577] | 1.019 [0.727, 1.772] | 1.000 [0.947, 1.053] |
| burst-miss | 0.791 / 0.791 / 0.792 / 0.750 | 1.000 [0.947, 1.056] | 1.000 [0.948, 1.056] | 1.000 [0.947, 1.056] | 1.000 [0.947, 1.105] |
| burst-mostly-hit | 4.292 / 4.271 / 0.812 / 0.833 | 5.102 [4.197, 7.803] | 5.261 [4.425, 9.588] | 0.966 [0.561, 1.695] | 1.000 [0.951, 1.052] |
| burst-mostly-miss | 2.292 / 2.750 / 0.792 / 0.792 | 3.050 [1.841, 4.723] | 3.499 [1.999, 4.419] | 1.006 [0.506, 2.103] | 1.000 [0.900, 1.111] |
| burst-single | 0.833 / 0.833 / 0.459 / 0.459 | 1.784 [1.582, 2.002] | 1.816 [1.582, 7.096] | 0.999 [0.282, 1.158] | 1.000 [0.918, 1.092] |
| burst-sparse | 0.833 / 0.833 / 0.708 / 0.708 | 1.177 [1.055, 1.314] | 1.177 [1.116, 1.355] | 1.000 [0.904, 1.105] | 1.000 [0.941, 1.063] |
| burst-three | 8.771 / 8.667 / 6.166 / 5.625 | 1.353 [0.793, 3.000] | 1.456 [0.798, 2.817] | 1.018 [0.662, 1.584] | 1.184 [0.470, 1.885] |
| steady-balanced | 3.875 / 3.896 / 0.792 / 0.792 | 4.771 [4.252, 6.852] | 4.840 [4.352, 8.101] | 0.968 [0.623, 1.575] | 1.000 [0.948, 1.053] |
| steady-dense | 5.958 / 6.167 / 2.417 / 1.729 | 2.625 [1.171, 4.918] | 3.397 [1.844, 6.099] | 0.958 [0.543, 1.535] | 1.133 [0.490, 2.129] |
| steady-eight | 2.812 / 2.833 / 2.646 / 2.625 | 1.071 [0.956, 1.371] | 1.081 [1.015, 1.281] | 0.985 [0.827, 1.108] | 1.016 [0.912, 1.135] |
| steady-last | 3.375 / 3.354 / 0.792 / 0.792 | 4.156 [2.000, 4.472] | 4.208 [2.000, 4.525] | 1.012 [0.464, 2.001] | 1.000 [0.999, 1.053] |
| steady-miss | 0.750 / 0.750 / 0.770 / 0.770 | 1.000 [0.947, 1.056] | 1.000 [0.947, 1.056] | 1.000 [0.947, 1.056] | 1.000 [0.947, 1.055] |
| steady-mostly-hit | 5.354 / 4.729 / 0.792 / 0.833 | 6.595 [4.577, 9.628] | 5.828 [4.190, 10.000] | 1.092 [0.447, 1.807] | 0.999 [0.904, 1.053] |
| steady-mostly-miss | 2.208 / 2.646 / 0.792 / 0.791 | 2.839 [1.894, 4.320] | 3.431 [2.054, 4.611] | 0.899 [0.446, 2.000] | 1.001 [0.947, 1.056] |
| steady-single | 3.375 / 3.375 / 0.459 / 0.458 | 7.353 [1.750, 7.461] | 7.369 [2.000, 7.459] | 1.000 [0.259, 1.026] | 1.000 [0.998, 1.002] |
| steady-sparse | 0.834 / 0.833 / 0.709 / 0.709 | 1.176 [1.111, 1.234] | 1.147 [1.111, 1.412] | 1.000 [0.834, 1.158] | 1.000 [0.944, 1.059] |
| steady-three | 8.334 / 8.479 / 6.229 / 4.979 | 1.385 [0.828, 2.648] | 1.543 [0.924, 2.247] | 1.018 [0.605, 1.604] | 0.988 [0.453, 1.970] |

## Verification

480 processes, 4,915,200 scheduled insert/remove pairs and 11,419,112,058
concurrent lookups with full 16-rank checks. The corrected
implementations matched the exact serial oracle on 79,737 queries
each. See the [release tests and environment](system.txt). Synthetic
Apple M6 CPU metadata only. No inference, GPU hours or cloud spend.

[Manifest](manifest.json) · [Raw samples](samples.json.gz) · [Build hashes](source.json)

```sh
python3 -m scripts.owner_blend --verify experiments/BLK-015/runs/m6-41
```
