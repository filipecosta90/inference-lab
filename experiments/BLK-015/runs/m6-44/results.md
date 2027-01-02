# BLK-015 | Reuse the KV key iterator during admission

**Single-pass key generation reduced CPU admission time by 27.0% at
8,192 tokens under half turnover.** The warm median fell from 29.50 to
21.55 µs per request. Including page release, the reduction was 25.9%.
Fresh allocation saved 18.5%. All 24 process pairs favored the patch
on all 11 workloads, both warm and fresh. All duplicate admission
medians were within the planned 2% margin.

The [Rust patch](../../../../benchmarks/cpu-single/single-pass.patch)
changes matching and allocation in two upstream files. The matcher
returns the first missed key followed by the unconsumed suffix.
If it stops at the last-token limit, allocation still receives that
last block. The caller checks capacity before consuming the iterator.
No key vector is added. Both paths use eager owner lookup, so these
numbers exclude the earlier [owner lookup change](../m6-43/results.md).

## What the change explains

* In a separate optimized test build, the 32-job warm 8,192-token
  batch made 28,656 chain calls upstream and 16,384 with the patch.
  A fresh batch went from 22,536 to 16,384. These counts match the
  [pre-timing predictions](../../next/README.md).
* Median warm overhead relative to fresh dropped from 7.82 to 3.88 µs
  per job. The median paired fraction remaining was 0.496. It narrowly
  passed the 0.5 gate. The ordered range of 0.474–0.509 crosses that
  threshold, so the exact fraction is uncertain.
* At 65 tokens and half turnover, admission saved 16.5%. With full
  turnover it saved 11.3%, but 84% of the warm penalty remained.
  With four times the usual capacity at 8,192 tokens, all eligible
  pages hit and warm admission became faster than fresh. Index and
  free-list costs still need independent measurement.
* This comparison isolates a change in how keys are generated and
  consumed. It cannot assign every saved nanosecond to the hash function.

## Evidence and limits

The [protocol](protocol.md) and [harness](../../../../scripts/single_pass.py)
were committed before timing. One Apple M6 ran 2,113,536 measured jobs
in 24 main processes and the same number in 24 calibration processes.
Each 32-job batch finished before the next. There were no concurrent
writers. The scheduler used CPU substitutes for runner, sequences and
transport. Even the fresh control has within-batch prefix sharing.
No full CUDA build, GPU validation, live server, prefill or decode was
performed. GPU-hours and cloud expenditure were zero.

All 13 optimized harness tests passed, including rollback, deferral,
image identity, strict block boundaries and chain counts. The preflight
compared scheduler decisions, physical IDs, index contents, image
serials, block phases and free-list order. The independent routing and
LRU models checked each synthetic stream. A separate [module check](../../../../scripts/check_single_pass.py)
ran 28 tests in both debug and release on the patched allocator,
block lifecycle, prefix policy, image identity and numeric helpers.
It includes the original matching wrapper. It excludes the scheduler
and the optional external TLA+ checker. See the [test log](system.txt).

Before upstream review, test zero shared prefixes, requests that stay
live across batches, and deferral under capacity pressure. Measure
whether this improvement matters in a running engine.

The [manifest](manifest.json) records revisions and rerun commands.
See [raw timings](samples.json.gz), [allocator counters](counters.json),
[build inputs](source.json) and the [complete summary](summary.json).
Verify the committed evidence from the lab root.

```sh
python3 -m scripts.single_pass --verify experiments/BLK-015/runs/m6-44
```

E and C are warm and fresh upstream. S and T are warm and fresh
single-pass. X duplicates E and A duplicates S. Times and gaps are
medians. Ratios are computed within each paired process before taking
the median. Brackets show the second and 23rd sorted ratios. A negative
fraction means the candidate was faster warm than fresh. Workload
names follow [m6-43](../m6-43/results.md) with the addition of
roomy-long, a fourfold increase in page capacity at 8,192 tokens.

## Admission

| Case | ns/request E / S / C / T | S/E | T/C | E−C ns | S−T ns | Fraction remaining |
|---|---:|---:|---:|---:|---:|---:|
| stable | 410.16 / 324.22 / 377.59 / 336.58 | 0.790 [0.782, 0.800] | 0.893 [0.883, 0.906] | 33.52 | -11.74 | -0.347 [-0.481, -0.292] |
| half | 437.50 / 358.07 / 377.59 / 335.94 | 0.835 [0.797, 0.897] | 0.890 [0.880, 0.897] | 60.56 | 20.18 | 0.437 [0.253, 0.934] |
| replace | 420.56 / 375.00 / 377.61 / 337.23 | 0.887 [0.853, 0.904] | 0.890 [0.883, 0.900] | 42.97 | 36.45 | 0.840 [0.595, 1.066] |
| roomy | 411.47 / 326.81 / 377.61 / 337.89 | 0.794 [0.777, 0.804] | 0.894 [0.883, 0.913] | 32.56 | -11.72 | -0.356 [-0.534, -0.240] |
| roomy-replace | 411.47 / 325.50 / 377.61 / 337.22 | 0.790 [0.781, 0.806] | 0.890 [0.883, 0.900] | 33.84 | -11.73 | -0.346 [-0.499, -0.218] |
| boundary | 636.72 / 509.77 / 515.62 / 442.72 | 0.800 [0.788, 0.841] | 0.859 [0.854, 0.865] | 121.09 | 66.41 | 0.552 [0.487, 0.746] |
| three | 909.19 / 718.43 / 742.19 / 638.02 | 0.792 [0.780, 0.801] | 0.859 [0.855, 0.864] | 164.72 | 79.76 | 0.486 [0.424, 0.537] |
| eight | 2125.65 / 1619.14 / 1627.59 / 1362.00 | 0.763 [0.753, 0.769] | 0.836 [0.833, 0.841] | 498.05 | 257.14 | 0.514 [0.480, 0.548] |
| long | 29495.45 / 21553.39 / 21683.59 / 17660.48 | 0.730 [0.726, 0.734] | 0.815 [0.811, 0.819] | 7818.37 | 3882.81 | 0.496 [0.474, 0.509] |
| long-tail | 29628.59 / 21682.30 / 21857.43 / 17835.30 | 0.731 [0.727, 0.737] | 0.817 [0.811, 0.822] | 7791.34 | 3859.05 | 0.497 [0.475, 0.519] |
| roomy-long | 27165.70 / 16763.01 / 21737.96 / 17666.34 | 0.616 [0.613, 0.620] | 0.813 [0.790, 0.815] | 5436.21 | -904.63 | -0.168 [-0.194, -0.155] |

## Admission plus release

| Case | ns/request E / S / C / T | S/E | T/C | E−C ns | S−T ns | Fraction remaining |
|---|---:|---:|---:|---:|---:|---:|
| stable | 427.09 / 341.16 / 393.88 / 353.52 | 0.799 [0.790, 0.809] | 0.897 [0.890, 0.910] | 33.21 | -12.05 | -0.356 [-0.489, -0.285] |
| half | 454.42 / 375.00 / 394.53 / 352.88 | 0.841 [0.803, 0.901] | 0.894 [0.885, 0.901] | 60.55 | 20.20 | 0.431 [0.250, 0.966] |
| replace | 437.49 / 391.28 / 394.53 / 354.16 | 0.891 [0.862, 0.907] | 0.895 [0.888, 0.907] | 43.30 | 36.45 | 0.841 [0.617, 1.083] |
| roomy | 428.38 / 343.75 / 394.53 / 355.46 | 0.802 [0.788, 0.812] | 0.898 [0.888, 0.917] | 32.56 | -11.72 | -0.366 [-0.534, -0.231] |
| roomy-replace | 428.38 / 342.44 / 394.53 / 354.16 | 0.799 [0.789, 0.813] | 0.895 [0.888, 0.904] | 33.52 | -11.72 | -0.345 [-0.481, -0.222] |
| boundary | 661.47 / 535.48 / 540.38 / 468.09 | 0.807 [0.796, 0.847] | 0.866 [0.861, 0.872] | 121.11 | 66.44 | 0.549 [0.488, 0.752] |
| three | 946.62 / 756.20 / 779.94 / 676.11 | 0.800 [0.789, 0.810] | 0.866 [0.861, 0.870] | 165.04 | 80.08 | 0.490 [0.426, 0.535] |
| eight | 2218.76 / 1713.56 / 1720.06 / 1455.74 | 0.772 [0.763, 0.780] | 0.845 [0.842, 0.850] | 497.08 | 256.84 | 0.515 [0.482, 0.548] |
| long | 30813.15 / 22869.46 / 22993.16 / 18966.80 | 0.741 [0.738, 0.745] | 0.825 [0.821, 0.830] | 7820.62 | 3891.93 | 0.498 [0.476, 0.510] |
| long-tail | 30960.29 / 23013.01 / 23176.45 / 19148.10 | 0.743 [0.739, 0.748] | 0.827 [0.821, 0.832] | 7806.33 | 3877.92 | 0.498 [0.477, 0.520] |
| roomy-long | 28474.62 / 18055.98 / 23043.62 / 18962.88 | 0.634 [0.631, 0.638] | 0.823 [0.802, 0.825] | 5437.51 | -907.56 | -0.169 [-0.194, -0.150] |

## Duplicate admission controls

| Case | S/E | A/X | X/E | A/S |
|---|---:|---:|---:|---:|
| stable | 0.788 [0.784, 0.797] | 0.787 [0.782, 0.795] | 1.000 [1.000, 1.006] | 1.000 [0.996, 1.006] |
| half | 0.851 [0.796, 0.894] | 0.841 [0.799, 0.889] | 1.004 [0.941, 1.060] | 0.995 [0.944, 1.055] |
| replace | 0.883 [0.861, 0.906] | 0.877 [0.847, 0.905] | 1.001 [0.985, 1.025] | 0.995 [0.969, 1.032] |
| roomy | 0.787 [0.782, 0.803] | 0.790 [0.782, 0.799] | 1.000 [0.994, 1.006] | 1.000 [0.996, 1.008] |
| roomy-replace | 0.790 [0.782, 0.797] | 0.788 [0.780, 0.799] | 1.000 [0.997, 1.006] | 1.000 [0.992, 1.004] |
| boundary | 0.794 [0.788, 0.807] | 0.800 [0.752, 0.809] | 0.997 [0.984, 1.012] | 1.002 [0.942, 1.014] |
| three | 0.790 [0.782, 0.799] | 0.791 [0.777, 0.802] | 1.002 [0.979, 1.013] | 0.999 [0.987, 1.020] |
| eight | 0.761 [0.749, 0.769] | 0.761 [0.751, 0.768] | 1.000 [0.986, 1.017] | 1.000 [0.980, 1.010] |
| long | 0.731 [0.728, 0.735] | 0.730 [0.728, 0.734] | 1.000 [0.994, 1.005] | 1.000 [0.989, 1.006] |
| long-tail | 0.731 [0.728, 0.737] | 0.729 [0.724, 0.734] | 1.000 [0.992, 1.008] | 0.997 [0.990, 1.003] |
| roomy-long | 0.617 [0.611, 0.621] | 0.616 [0.608, 0.621] | 1.000 [0.990, 1.005] | 0.999 [0.992, 1.005] |
