# BLK-015 | Restoring the miss probe trades some throughput for writer latency

**The original probe restored steady miss writer p95 at 23 slots per
rank.** Eager E and guarded reuse G both measured 0.750 µs. Direct
reuse S measured 0.833 µs. The paired S/G p95 factor was 1.111
[1.052, 1.167] and G/E reader throughput was 0.998 [0.989, 1.003].
The primary test passed. The direct steady miss regression repeated
at 11.1%. Its burst penalty was 7.9%, below the 10% limit this time.

All 16 G/E reader and writer medians cleared the declared thresholds.
On shared 65-token hits G gained 7.0% steady and 5.8% in bursts, versus
37.4% and 37.1% for S. Even with the only match last per rank G gained
14.6% and 14.7% over E. G lost throughput against S in every condition,
including 193-token prompts where the two follow the same algorithm.
Code generation or scheduling may contribute. Do not assign the whole
difference to the extra probe. Identical arms G and A showed a writer
p95 ratio of 1.103 on steady-shared, outside the calibration band.

## Miss timing breakdown

Median of each arm's sustained trial p95 in ns. For each trial, sort
the last 2,048 raw lag and service columns independently and select
the 1,946th value of each. The writer starts on time within clock
resolution at p95 in the median trial. At 23 slots the penalty is
visible during service (registration and removal including lock waits).
This does not isolate time blocked on the lock. Percentiles of the
parts need not sum to the percentile of the total.

| Case | Start lag E / S / G / A | Service E / S / G / A |
|---|---:|---:|
| burst-dense-miss | 0.0 / 0.0 / 0.0 / 0.0 | 1104.5 / 917.0 / 1208.5 / 1166.5 |
| burst-miss | 0.0 / 0.0 / 0.0 / 0.0 | 792.0 / 834.0 / 750.0 / 750.0 |
| burst-sparse-miss | 0.0 / 0.0 / 0.0 / 0.0 | 750.0 / 708.0 / 750.0 / 750.0 |
| steady-dense-miss | 0.0 / 0.0 / 0.0 / 0.0 | 1000.0 / 917.0 / 1000.0 / 1000.0 |
| steady-miss | 0.0 / 0.0 / 0.0 / 0.0 | 750.0 / 833.5 / 750.0 / 791.5 |
| steady-sparse-miss | 0.0 / 0.0 / 0.0 / 0.0 | 750.0 / 708.5 / 750.0 / 750.0 |

The next check mixes hits and misses within each reader and varies
concurrency. These fixed inputs alone do not establish production value.

## Sustained measurements

Each condition has 24 fresh processes covering all permutations of
four labels. Tables show median paired ratios, with the second and
23rd ordered values in brackets. Arm medians can give a different
ratio. Writer p95 includes queueing from scheduled arrival. The first
512 updates are separate from the following 2,048 in the [summary](summary.json).
See the [protocol](protocol.md) for workload and decision rules.

| Case | Thousand reads/s, E / S / G / A | S/E | G/E | G/S | A/G |
|---|---:|---:|---:|---:|---:|
| burst-dense-miss | 12207.257 / 13937.771 / 12213.182 / 12202.753 | 1.144 [1.119, 1.154] | 1.000 [0.991, 1.011] | 0.875 [0.865, 0.893] | 0.999 [0.996, 1.006] |
| burst-first | 11477.682 / 16340.180 / 13394.351 / 13408.614 | 1.425 [1.397, 1.469] | 1.167 [1.158, 1.174] | 0.817 [0.788, 0.836] | 1.001 [0.996, 1.010] |
| burst-last | 11319.136 / 16414.863 / 13008.056 / 12996.063 | 1.453 [1.431, 1.491] | 1.147 [1.135, 1.157] | 0.794 [0.769, 0.799] | 0.999 [0.990, 1.010] |
| burst-miss | 13433.025 / 16381.911 / 13481.482 / 13481.223 | 1.219 [1.194, 1.238] | 1.004 [0.993, 1.009] | 0.822 [0.808, 0.839] | 0.999 [0.992, 1.010] |
| burst-one-block | 12075.089 / 16537.775 / 12798.754 / 12786.619 | 1.371 [1.355, 1.381] | 1.058 [1.050, 1.068] | 0.774 [0.764, 0.783] | 1.000 [0.991, 1.005] |
| burst-shared | 9252.896 / 12949.506 / 11934.710 / 11958.494 | 1.399 [1.382, 1.419] | 1.292 [1.264, 1.304] | 0.923 [0.897, 0.941] | 1.001 [0.989, 1.026] |
| burst-sparse-miss | 14423.027 / 19834.812 / 14668.976 / 14685.531 | 1.377 [1.366, 1.399] | 1.018 [1.012, 1.036] | 0.740 [0.732, 0.747] | 1.000 [0.994, 1.004] |
| burst-tail | 12097.719 / 16527.770 / 12777.650 / 12799.635 | 1.366 [1.348, 1.382] | 1.058 [1.047, 1.065] | 0.772 [0.768, 0.780] | 1.001 [0.994, 1.010] |
| steady-dense-miss | 12089.922 / 13629.406 / 12193.364 / 12205.887 | 1.126 [1.117, 1.134] | 1.009 [1.002, 1.014] | 0.896 [0.887, 0.903] | 1.001 [0.997, 1.008] |
| steady-first | 11374.254 / 16028.784 / 13416.340 / 13417.812 | 1.410 [1.389, 1.439] | 1.182 [1.173, 1.188] | 0.837 [0.829, 0.852] | 1.000 [0.994, 1.005] |
| steady-last | 11249.660 / 16099.896 / 12903.772 / 12905.192 | 1.434 [1.415, 1.478] | 1.146 [1.137, 1.156] | 0.800 [0.772, 0.807] | 1.001 [0.989, 1.008] |
| steady-miss | 13469.439 / 16035.389 / 13437.397 / 13423.753 | 1.193 [1.177, 1.234] | 0.998 [0.989, 1.003] | 0.836 [0.808, 0.848] | 0.999 [0.994, 1.006] |
| steady-one-block | 11887.356 / 16331.047 / 12744.884 / 12724.667 | 1.374 [1.354, 1.390] | 1.070 [1.061, 1.084] | 0.781 [0.773, 0.787] | 0.999 [0.991, 1.008] |
| steady-shared | 9243.133 / 12729.239 / 11866.432 / 11844.313 | 1.380 [1.359, 1.408] | 1.286 [1.269, 1.306] | 0.932 [0.924, 0.948] | 1.000 [0.988, 1.009] |
| steady-sparse-miss | 14537.664 / 19701.947 / 14642.783 / 14621.804 | 1.358 [1.336, 1.383] | 1.007 [0.998, 1.017] | 0.743 [0.730, 0.753] | 1.000 [0.994, 1.008] |
| steady-tail | 11945.401 / 16331.995 / 12701.419 / 12735.731 | 1.369 [1.349, 1.388] | 1.063 [1.053, 1.080] | 0.778 [0.773, 0.787] | 1.002 [0.994, 1.007] |

| Case | Writer p95 µs, E / S / G / A | E/S | E/G | S/G | G/A |
|---|---:|---:|---:|---:|---:|
| burst-dense-miss | 1.312 / 0.958 / 1.375 / 1.375 | 1.369 [0.961, 1.501] | 0.969 [0.765, 1.115] | 0.697 [0.647, 0.886] | 1.000 [0.811, 1.222] |
| burst-first | 1.792 / 0.834 / 0.791 / 0.792 | 2.151 [1.666, 4.251] | 2.270 [1.789, 4.500] | 1.080 [1.000, 1.167] | 1.000 [0.947, 1.105] |
| burst-last | 3.125 / 0.834 / 0.792 / 0.792 | 3.595 [1.952, 4.761] | 3.866 [2.105, 4.995] | 1.053 [0.999, 1.106] | 1.000 [0.951, 1.053] |
| burst-miss | 0.792 / 0.834 / 0.770 / 0.750 | 0.927 [0.899, 0.951] | 1.001 [0.947, 1.056] | 1.108 [1.053, 1.167] | 1.000 [0.947, 1.056] |
| burst-one-block | 4.375 / 0.833 / 0.792 / 0.792 | 5.119 [4.197, 10.342] | 5.385 [4.419, 10.890] | 1.052 [0.999, 1.106] | 1.000 [0.908, 1.053] |
| burst-shared | 10.292 / 8.146 / 8.396 / 7.729 | 1.173 [0.841, 2.086] | 1.197 [0.675, 2.699] | 0.979 [0.520, 2.183] | 1.046 [0.587, 2.159] |
| burst-sparse-miss | 0.750 / 0.708 / 0.750 / 0.750 | 1.059 [1.000, 1.117] | 1.000 [0.945, 1.059] | 0.945 [0.888, 1.058] | 1.000 [0.944, 1.059] |
| burst-tail | 4.188 / 0.834 / 0.812 / 0.792 | 4.974 [4.102, 7.653] | 5.212 [4.352, 7.653] | 1.051 [1.000, 1.105] | 1.001 [0.999, 1.052] |
| steady-dense-miss | 1.000 / 0.917 / 1.000 / 1.000 | 1.091 [0.999, 1.434] | 1.021 [0.622, 1.435] | 0.917 [0.639, 1.043] | 0.959 [0.800, 1.435] |
| steady-first | 1.709 / 0.834 / 0.791 / 0.791 | 2.050 [1.699, 4.102] | 2.243 [1.789, 4.445] | 1.054 [1.052, 1.167] | 1.000 [0.947, 1.056] |
| steady-last | 3.542 / 0.833 / 0.792 / 0.792 | 4.226 [2.851, 4.809] | 4.445 [2.999, 5.313] | 1.052 [1.000, 1.111] | 1.000 [0.905, 1.053] |
| steady-miss | 0.750 / 0.833 / 0.750 / 0.792 | 0.900 [0.857, 0.953] | 1.000 [0.947, 1.056] | 1.111 [1.052, 1.167] | 1.000 [0.947, 1.055] |
| steady-one-block | 4.125 / 0.875 / 0.792 / 0.792 | 4.807 [4.095, 9.103] | 5.204 [4.367, 9.574] | 1.105 [1.000, 1.106] | 1.000 [0.950, 1.001] |
| steady-shared | 9.688 / 8.666 / 9.834 / 7.812 | 1.188 [0.629, 2.308] | 1.101 [0.709, 2.020] | 0.940 [0.536, 2.081] | 1.103 [0.546, 2.475] |
| steady-sparse-miss | 0.750 / 0.709 / 0.750 / 0.750 | 1.058 [1.000, 1.126] | 1.000 [0.947, 1.000] | 0.945 [0.888, 1.001] | 1.000 [0.947, 1.000] |
| steady-tail | 4.125 / 0.834 / 0.833 / 0.812 | 4.877 [4.143, 9.334] | 5.025 [4.446, 9.838] | 1.050 [0.999, 1.106] | 1.000 [0.950, 1.054] |

## Verification

384 processes, 3,932,160 scheduled insert/remove pairs and 10,623,567,908
concurrent lookups with full 16-rank checks. The corrected
implementations matched the exact serial oracle on 79,737 queries
each. See the [release tests and environment](system.txt). Synthetic
Apple M6 CPU metadata only. No inference, GPU hours or cloud spend.

[Manifest](manifest.json) · [Raw samples](samples.json.gz) · [Build hashes](source.json)

```sh
python3 -m scripts.owner_probe --verify experiments/BLK-015/runs/m6-40
```
