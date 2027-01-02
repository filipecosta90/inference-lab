# BLK-015 | Scheduler admission with guarded reuse

**The combined patch cut time by 12.6% for routing and 6.8% with
paged KV work included.** On the primary 65-token workload, both
boundaries favored the patch in 24 of 24 process pairs. Each batch
contained 32 jobs with 50% first-block hits. The scheduler used 361
owner pins, 23 load rebalances, 259 affinity choices and 125 cold
placements across the 24 orders. The 5% routing target passed.

| CPU time per request | Eager | Combined | Paired time saved |
|---|---:|---:|---:|
| Ready queue through slot selection and updates | 186.19 ns | 162.75 ns | 12.6% |
| Classification through routing with paged KV | 380.20 ns | 355.47 ns | 6.8% |
| Same with 1,000 updates/s | 400.72 ns | 375.01 ns | 6.5% |
| Same with 5,000 updates/s | 400.14 ns | 373.39 ns | 6.5% |

### What contributed

* E is the pinned eager implementation. H retains the miss probe and
  reuses its first hash on lengths 65–128. B skips later slots when a
  rank has reached its maximum possible match. G combines both.
* On the primary input H and G execute the same one-block algorithm.
  Their medians were effectively tied. G won the predeclared selection
  by less than 0.002 percentage points. The bound adds no demonstrated
  benefit at 65 tokens. H alone saved 6.5% with KV work included.
* With 193 tokens G saved 1.9% in admission. On full hits at 8,192
  and 8,193 tokens the savings were 2.0% and 2.1%. The routing gains
  there were about 8.4%. These are [synthetic length probes](datasets.md).
  H no longer changes the algorithm for these longer requests.
* **B alone failed the 5% regression limit** with the only match in the
  last slot, adding 6.6% to routing. G's worst medians occurred on
  partial matches, adding 2.5% to routing and 0.8% to admission.
  No combined median crossed the rejection limits.
* Under writes the 65-token improvement repeated. At 193 tokens the
  writer p95 ranges were too wide to claim a benefit. All duplicate
  medians met the calibration limits, including writer p95. Individual
  writer trials varied considerably even for identical implementations.

### Scope and verification

The [harness](../../../../benchmarks/cpu-admission/main.rs) compiles
the pinned upstream scheduling logic and paged allocator. CPU substitutes
supply the runner, request transport and reduced sequence records. There
is no CUDA, model execution, live queue, post-selection constraint or
draft setup. The allocator starts fresh per batch. These timings do not
measure time to first token. The rank-pressure cases simulate occupied
slots and free page counts without a running decode workload.

All seven Rust tests passed. Exact token, routing and state checks ran
before both timing boundaries, including comparisons of slot order,
affinity and KV block IDs across variants. With scheduled writes, the
writer uses a separate salt. Its presence was tested separately. The
timing loop omits detailed per-step tracing. See the [protocol](protocol.md),
[environment](system.txt), [branch counts](branches.json), [source hashes](source.json),
[raw times](samples.json.gz), [summary](summary.json) and [manifest](manifest.json).
Apple M6 only. Zero GPU hours and zero cloud expenditure.

Replicate on another CPU and across batches that inherit a warm allocator.
Measure the full engine before extrapolating these nanosecond differences
or proposing an upstream change.

### Reading the tables

Numbers in brackets are second and 23rd ordered ratios from 24 process
pairs. Lower time ratios are better. Ratios use paired samples, so they
can differ from ratios of arm medians. Recompute from the lab root with

```sh
python3 -m scripts.admission --verify experiments/BLK-015/runs/m6-42
```

## Routing

| Case | ns/request E / H / B / G | H/E | B/E | G/E | Eager repeats C/E, D/E, F/E |
|---|---:|---:|---:|---:|---:|
| balanced | 186.19 / 162.75 / 177.73 / 162.75 | 0.874 [0.867, 0.889] | 0.955 [0.945, 0.965] | 0.874 [0.860, 0.883] | 1.000, 1.000, 1.000 |
| n64 | 84.64 / 84.62 / 84.62 / 84.64 | 0.996 [0.984, 1.000] | 1.000 [0.970, 1.015] | 1.000 [0.985, 1.000] | 1.000, 1.000, 1.000 |
| n128 | 186.20 / 162.75 / 178.38 / 162.75 | 0.873 [0.860, 0.889] | 0.952 [0.937, 0.965] | 0.868 [0.856, 0.888] | 1.000, 1.000, 1.000 |
| n129 | 216.16 / 218.09 / 205.72 / 204.42 | 1.006 [0.988, 1.012] | 0.946 [0.930, 0.952] | 0.940 [0.919, 0.951] | 1.000, 1.000, 1.000 |
| n192 | 216.80 / 218.75 / 207.03 / 204.42 | 1.003 [0.988, 1.024] | 0.949 [0.935, 0.958] | 0.940 [0.929, 0.952] | 1.000, 1.000, 1.000 |
| n193 | 246.09 / 246.09 / 231.78 / 230.47 | 1.000 [0.989, 1.010] | 0.938 [0.932, 0.947] | 0.936 [0.930, 0.947] | 1.000, 1.000, 1.000 |
| n513 | 397.13 / 394.53 / 367.19 / 365.91 | 0.993 [0.984, 1.011] | 0.926 [0.916, 0.934] | 0.923 [0.915, 0.930] | 1.000, 1.000, 1.000 |
| n8192 | 7597.66 / 7595.38 / 6961.91 / 6958.34 | 1.000 [0.983, 1.005] | 0.916 [0.904, 0.920] | 0.916 [0.902, 0.925] | 0.999, 0.999, 1.000 |
| n8193 | 7653.97 / 7658.86 / 7007.81 / 7009.77 | 1.000 [0.980, 1.009] | 0.915 [0.888, 0.919] | 0.916 [0.889, 0.921] | 1.000, 1.000, 1.000 |
| n32769 | 30468.75 / 30477.87 / 27701.50 / 27754.24 | 1.001 [0.991, 1.007] | 0.909 [0.901, 0.915] | 0.910 [0.904, 0.921] | 1.000, 0.999, 0.999 |
| competing | 628.91 / 646.48 / 575.52 / 574.22 | 1.030 [0.988, 1.056] | 0.919 [0.891, 0.933] | 0.916 [0.891, 0.925] | 1.000, 1.000, 1.000 |
| partial | 580.08 / 582.03 / 595.06 / 595.06 | 1.003 [0.998, 1.007] | 1.025 [1.018, 1.034] | 1.025 [1.018, 1.034] | 1.000, 1.000, 1.000 |
| unavailable | 201.81 / 156.57 / 195.31 / 157.53 | 0.779 [0.769, 0.787] | 0.968 [0.962, 0.980] | 0.780 [0.769, 0.787] | 1.000, 1.000, 1.000 |
| overload | 132.81 / 87.25 / 126.31 / 87.25 | 0.662 [0.651, 0.701] | 0.956 [0.942, 0.979] | 0.663 [0.651, 0.701] | 1.000, 1.000, 1.000 |
| lowkv | 511.72 / 515.62 / 520.84 / 520.84 | 1.008 [1.005, 1.008] | 1.018 [1.018, 1.021] | 1.018 [1.018, 1.025] | 1.000, 1.000, 1.000 |
| last | 217.44 / 165.38 / 231.77 / 165.38 | 0.763 [0.756, 0.778] | 1.066 [1.056, 1.079] | 0.766 [0.761, 0.784] | 1.000, 1.000, 1.000 |
| cold | 197.94 / 197.91 / 197.94 / 197.91 | 1.000 [0.987, 1.013] | 1.000 [0.990, 1.013] | 1.000 [0.987, 1.010] | 1.000, 1.000, 1.000 |
| warm | 217.47 / 217.47 / 217.44 / 218.75 | 1.000 [0.988, 1.006] | 1.000 [0.988, 1.006] | 1.000 [0.994, 1.024] | 1.000, 1.000, 1.000 |
| images | 147.12 / 145.84 / 147.12 / 147.12 | 0.991 [0.982, 1.000] | 1.000 [0.983, 1.028] | 1.000 [0.991, 1.009] | 1.000, 1.000, 1.000 |
| single | 2.62 / 2.62 / 2.62 / 2.62 | 1.000 [0.988, 1.012] | 1.000 [0.988, 1.012] | 1.000 [0.994, 1.012] | 1.000, 1.000, 1.000 |

## Admission with paged KV allocation

| Case | ns/request E / H / B / G | H/E | B/E | G/E | Eager repeats C/E, D/E, F/E |
|---|---:|---:|---:|---:|---:|
| balanced | 380.20 / 355.47 / 371.09 / 355.47 | 0.935 [0.928, 0.942] | 0.976 [0.969, 0.983] | 0.932 [0.925, 0.942] | 1.000, 1.000, 1.000 |
| n64 | 223.96 / 223.94 / 223.30 / 222.66 | 1.000 [0.988, 1.012] | 1.000 [0.988, 1.012] | 1.000 [0.985, 1.017] | 1.000, 1.000, 1.000 |
| n128 | 521.48 / 493.50 / 511.72 / 493.47 | 0.946 [0.940, 0.953] | 0.982 [0.975, 0.987] | 0.947 [0.938, 0.955] | 1.000, 1.000, 1.000 |
| n129 | 589.84 / 589.84 / 577.16 / 577.47 | 1.000 [0.993, 1.007] | 0.980 [0.971, 0.987] | 0.980 [0.973, 0.987] | 1.001, 1.000, 1.000 |
| n192 | 729.16 / 730.79 / 717.45 / 717.44 | 1.000 [0.996, 1.005] | 0.984 [0.979, 0.987] | 0.984 [0.979, 0.989] | 1.000, 1.000, 1.000 |
| n193 | 763.67 / 763.03 / 749.68 / 750.00 | 1.000 [0.995, 1.007] | 0.980 [0.978, 0.990] | 0.981 [0.976, 0.990] | 0.999, 1.000, 1.000 |
| n513 | 1752.59 / 1750.00 / 1721.38 / 1725.27 | 0.999 [0.996, 1.002] | 0.982 [0.979, 0.986] | 0.984 [0.981, 0.992] | 1.000, 1.000, 1.000 |
| n8192 | 28852.86 / 28923.50 / 28194.98 / 28277.01 | 1.002 [0.996, 1.006] | 0.977 [0.971, 0.985] | 0.980 [0.974, 0.992] | 1.001, 1.000, 1.001 |
| n8193 | 28993.81 / 29004.55 / 28309.25 / 28369.14 | 1.000 [0.994, 1.006] | 0.976 [0.970, 0.982] | 0.979 [0.973, 0.991] | 0.999, 0.999, 0.999 |
| n32769 | 115263.02 / 115413.41 / 112654.30 / 112553.39 | 1.001 [0.996, 1.007] | 0.977 [0.971, 0.980] | 0.976 [0.971, 0.989] | 1.001, 1.000, 1.000 |
| competing | 2062.50 / 2074.22 / 2009.77 / 2011.40 | 1.005 [1.002, 1.011] | 0.975 [0.969, 0.984] | 0.975 [0.969, 0.980] | 1.000, 1.000, 0.999 |
| partial | 1998.38 / 2000.00 / 2012.70 / 2015.30 | 1.001 [0.998, 1.004] | 1.007 [1.004, 1.010] | 1.008 [1.005, 1.018] | 1.000, 1.000, 1.000 |
| unavailable | 372.39 / 329.43 / 367.84 / 326.83 | 0.882 [0.852, 0.915] | 0.986 [0.959, 1.005] | 0.877 [0.852, 0.926] | 1.007, 1.004, 1.000 |
| overload | 313.81 / 269.53 / 306.32 / 268.25 | 0.857 [0.851, 0.873] | 0.979 [0.971, 0.992] | 0.855 [0.851, 0.873] | 1.000, 1.000, 1.000 |
| lowkv | 1944.67 / 1947.91 / 1955.08 / 1956.39 | 1.002 [0.999, 1.005] | 1.005 [1.002, 1.018] | 1.005 [1.001, 1.010] | 1.000, 0.999, 1.000 |
| last | 414.06 / 362.96 / 428.38 / 364.58 | 0.880 [0.866, 0.888] | 1.035 [1.031, 1.044] | 0.881 [0.872, 0.891] | 1.000, 1.000, 1.000 |
| cold | 364.56 / 364.56 / 364.58 / 363.92 | 0.999 [0.993, 1.007] | 0.997 [0.989, 1.011] | 1.000 [0.989, 1.011] | 1.000, 0.998, 0.999 |
| warm | 403.64 / 403.66 / 404.30 / 402.34 | 1.000 [0.981, 1.026] | 1.000 [0.979, 1.013] | 0.999 [0.975, 1.013] | 1.002, 1.000, 1.000 |
| images | 318.36 / 317.71 / 316.41 / 317.72 | 0.996 [0.988, 1.008] | 0.996 [0.988, 1.002] | 0.996 [0.990, 1.006] | 1.000, 1.000, 1.000 |
| single | 204.42 / 204.41 / 204.44 / 204.41 | 1.000 [0.994, 1.007] | 1.000 [0.994, 1.007] | 1.000 [0.994, 1.010] | 1.000, 1.000, 1.000 |

## Concurrent writes

One reader with steady writes. A repeats G, C repeats E.

| Pairs/s and case | ns/request E / C / G / A | G/E | A/C | C/E | A/G |
|---|---:|---:|---:|---:|---:|
| 1000/balanced | 400.715 / 400.318 / 375.011 / 373.605 | 0.935 [0.922, 0.948] | 0.936 [0.921, 0.947] | 0.999 [0.982, 1.017] | 1.000 [0.981, 1.013] |
| 1000/n193 | 807.777 / 807.554 / 794.296 / 792.300 | 0.983 [0.979, 0.991] | 0.983 [0.977, 0.989] | 1.000 [0.993, 1.006] | 0.999 [0.985, 1.003] |
| 5000/balanced | 400.143 / 400.003 / 373.386 / 373.422 | 0.935 [0.920, 0.940] | 0.933 [0.915, 0.941] | 1.000 [0.985, 1.026] | 1.000 [0.995, 1.004] |
| 5000/n193 | 807.328 / 807.132 / 792.561 / 793.108 | 0.982 [0.971, 0.988] | 0.982 [0.978, 0.990] | 1.000 [0.998, 1.003] | 1.000 [0.997, 1.018] |

| Pairs/s and case | writer p95 µs E / C / G / A | G/E | A/C | C/E | A/G |
|---|---:|---:|---:|---:|---:|
| 1000/balanced | 3.417 / 3.458 / 0.416 / 0.416 | 0.121 [0.107, 0.455] | 0.120 [0.107, 0.322] | 1.000 [0.564, 3.726] | 1.000 [0.563, 1.667] |
| 1000/n193 | 3.334 / 3.375 / 3.375 / 3.375 | 1.000 [0.375, 4.701] | 1.000 [0.205, 1.191] | 1.012 [0.451, 4.643] | 0.994 [0.203, 2.734] |
| 5000/balanced | 3.396 / 3.416 / 0.417 / 0.417 | 0.125 [0.110, 0.213] | 0.124 [0.110, 0.253] | 1.000 [0.963, 1.037] | 0.998 [0.834, 1.334] |
| 5000/n193 | 3.292 / 3.292 / 1.917 / 0.812 | 0.717 [0.200, 4.389] | 0.505 [0.200, 1.324] | 1.000 [0.228, 4.208] | 0.960 [0.200, 2.227] |

## Routing decisions

One count per request across 24 input orders. All arms, both timing boundaries and their calibration copies had to agree before timing.

| Case | Bypass | Pinned | KV pressure | Load | Cold | Affinity |
|---|---:|---:|---:|---:|---:|---:|
| balanced | 0 | 361 | 0 | 23 | 125 | 259 |
| n64 | 0 | 0 | 0 | 0 | 231 | 537 |
| n128 | 0 | 361 | 0 | 23 | 125 | 259 |
| n129 | 0 | 361 | 0 | 23 | 125 | 259 |
| n192 | 0 | 361 | 0 | 23 | 125 | 259 |
| n193 | 0 | 361 | 0 | 23 | 125 | 259 |
| n513 | 0 | 361 | 0 | 23 | 125 | 259 |
| n8192 | 0 | 768 | 0 | 0 | 0 | 0 |
| n8193 | 0 | 768 | 0 | 0 | 0 | 0 |
| n32769 | 0 | 768 | 0 | 0 | 0 | 0 |
| competing | 0 | 432 | 0 | 336 | 0 | 0 |
| partial | 0 | 768 | 0 | 0 | 0 | 0 |
| unavailable | 0 | 0 | 0 | 0 | 72 | 696 |
| overload | 0 | 0 | 0 | 768 | 0 | 0 |
| lowkv | 0 | 0 | 768 | 0 | 0 | 0 |
| last | 0 | 768 | 0 | 0 | 0 | 0 |
| cold | 0 | 0 | 0 | 0 | 768 | 0 |
| warm | 0 | 0 | 0 | 0 | 96 | 672 |
| images | 0 | 0 | 0 | 0 | 768 | 0 |
| single | 768 | 0 | 0 | 0 | 0 | 0 |
