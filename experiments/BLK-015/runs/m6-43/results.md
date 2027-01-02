# BLK-015 | Warm paged KV under cache churn

**The scheduler patch saved 6.8% of CPU admission time with the allocator
kept warm.** It won 23 of 24 paired trials and met both [primary
criteria](protocol.md). Including the time to release the pages saved
6.7%. The [previous study](../m6-42/results.md) started each batch with
a fresh allocator and also found a 6.8% admission saving.

**Keeping the allocator warm had a separate cost.** With the upstream
scheduler, CPU admission took 13.6% longer than with a fresh allocator.
With the patch it took 12.4% longer. In both comparisons the share of
eligible prompt pages found doubled from 37.5% to 75%. Each batch
shared 48 pages within the batch and the warm allocator recovered
another 48 from earlier batches, out of 128 eligible pages.

The fresh control excludes allocator construction. Neither timer includes
GPU prefill, so this comparison cannot tell us whether the extra hits
improve time to first token. Resetting the allocator would lose reuse.

## What changed with pressure

* Of 32 jobs, 16 reused four hot prefixes. Replacing eight of the other
  16 per batch at 65 tokens displaced 32 indexed pages on average. With
  all 16 replaced it displaced 64. The patch still saved 5.6% in that case.
* At four times the capacity, all eligible pages hit after warmup and
  evictions stopped even with full turnover. Upstream warm admission still
  cost 6.0% more than fresh. Eviction alone cannot explain the difference.
  The next CPU test should separate the cost of matching, moving pages
  on the free list and updating the prefix index, using the same streams.
* With half turnover the patch saved 1.5% at 193 tokens and 1.1% at
  8,192. At 8,192 the warm upstream cost was 35.8% above fresh.
  These synthetic probes do not establish the production length mix.
* With 1,000 and 5,000 scheduled insert/remove pairs per second on the
  separate L1 owner index, warm admission at 65 tokens took 5.9% and
  6.3% less time with the patch. All duplicate medians met the protocol
  limits. Writer p95 varied widely even between identical runs, especially
  at 193 tokens. There is no reliable writer latency estimate there.
* The separate warm calibration at 65 tokens gave G/E of 0.951 with
  ordered bounds spanning parity. Its duplicate A/X gave 0.948. The
  5% target passed in the primary trial and was marginal on repeat.

## Scope and reproducibility

This [CPU harness](../../../../benchmarks/cpu-warm/churn.rs) uses pinned
Rust scheduler admission code and the upstream paged allocator on one
Apple M6. Jobs finish in admission order and release every reference
before the next batch. Only the allocator carries state forward. Active
sequences never overlap between batches. There is no live server,
decode, model execution or tensor conversion. GPU usage and cost were zero.

All eight [optimized tests](system.txt) passed. Before timing, independent
models checked the routing, physical page IDs, reference counts, free-list
order, hits and occupancy for every stream. See the [manifest with rerun
commands](manifest.json), [source digests](source.json), [raw samples](samples.json.gz),
[counters](counters.json) and [summary](summary.json). Verify from the lab root.

```sh
python3 -m scripts.warm_admission --verify experiments/BLK-015/runs/m6-43
```

E is upstream eager lookup and G combines guarded hash reuse with a
rank bound. At 65 tokens the single-block path returns before the bound.
Both retain the allocator. C and D use the same respective implementations
with a fresh allocator per batch. Ratios below one favor the numerator.
Each ratio is the median of 24 paired ratios. Brackets give the second
and 23rd sorted ratios. Arm medians are shown separately.

Stable, half and replace advance the rotating window by 0, 8 and 16 jobs
at 65 tokens. Roomy and roomy-replace repeat strides 8 and 16 with
896 pages. Boundary, three, eight, long and long-tail use stride 8 with
128, 193, 513, 8,192 and 8,193 tokens respectively.

## Allocator behavior

Averages per measured batch across the 24 main trials. Cross-batch and shared counts refer to 16-token pages. The hit percentage is the fraction of all eligible prompt blocks found. A first miss stops matching for that job. Evictions count indexed pages displaced, including those displaced by allocation of a private tail.

| Case | Capacity | Cross-batch | Shared in batch | Warm hit % | Reset hit % | Evictions | Indexed after release |
|---|---:|---:|---:|---:|---:|---:|---:|
| stable | 224 | 80.0 | 48.0 | 100.0 | 37.5 | 0.0 | 80.0 |
| half | 224 | 48.0 | 48.0 | 75.0 | 37.5 | 32.0 | 135.9 |
| replace | 224 | 16.0 | 48.0 | 50.0 | 37.5 | 64.0 | 154.2 |
| roomy | 896 | 80.0 | 48.0 | 100.0 | 37.5 | 0.0 | 272.0 |
| roomy-replace | 896 | 80.0 | 48.0 | 100.0 | 37.5 | 0.0 | 272.0 |
| boundary | 320 | 84.0 | 84.0 | 75.0 | 37.5 | 65.4 | 259.1 |
| three | 480 | 144.0 | 144.0 | 75.0 | 37.5 | 96.0 | 395.8 |
| eight | 1120 | 384.0 | 384.0 | 75.0 | 37.5 | 256.0 | 1037.6 |
| long | 16448 | 6132.0 | 6132.0 | 75.0 | 37.5 | 4097.5 | 16389.7 |
| long-tail | 16480 | 6144.0 | 6144.0 | 75.0 | 37.5 | 4096.0 | 16397.6 |

## Admission


| Case | ns/request E / G / C / D | G/E | D/C | E/C | G/D |
|---|---:|---:|---:|---:|---:|
| stable | 384.09 / 360.68 / 361.98 / 338.55 | 0.939 [0.932, 0.949] | 0.936 [0.929, 0.946] | 1.061 [1.052, 1.072] | 1.062 [1.053, 1.075] |
| half | 413.41 / 382.49 / 362.64 / 339.84 | 0.932 [0.896, 0.987] | 0.935 [0.929, 0.943] | 1.136 [1.091, 1.166] | 1.124 [1.092, 1.173] |
| replace | 403.64 / 379.55 / 363.28 / 339.84 | 0.944 [0.912, 0.964] | 0.935 [0.928, 0.950] | 1.112 [1.093, 1.145] | 1.119 [1.084, 1.147] |
| roomy | 382.81 / 360.69 / 361.98 / 339.20 | 0.939 [0.931, 0.949] | 0.935 [0.928, 0.946] | 1.058 [1.047, 1.068] | 1.062 [1.053, 1.069] |
| roomy-replace | 384.11 / 360.67 / 363.28 / 338.54 | 0.939 [0.932, 0.946] | 0.934 [0.928, 0.946] | 1.060 [1.054, 1.065] | 1.066 [1.053, 1.073] |
| boundary | 609.05 / 584.66 / 492.19 / 467.44 | 0.963 [0.950, 0.978] | 0.950 [0.942, 0.954] | 1.234 [1.226, 1.247] | 1.251 [1.240, 1.267] |
| three | 861.34 / 846.36 / 710.94 / 697.91 | 0.985 [0.970, 0.992] | 0.981 [0.978, 0.984] | 1.211 [1.199, 1.220] | 1.213 [1.199, 1.227] |
| eight | 2036.46 / 2015.62 / 1570.31 / 1540.70 | 0.989 [0.979, 0.998] | 0.981 [0.978, 0.984] | 1.297 [1.292, 1.304] | 1.308 [1.300, 1.316] |
| long | 28697.26 / 28387.36 / 21105.80 / 20738.93 | 0.989 [0.985, 0.995] | 0.982 [0.978, 0.984] | 1.358 [1.349, 1.364] | 1.369 [1.363, 1.374] |
| long-tail | 28795.57 / 28506.52 / 21286.45 / 20898.45 | 0.989 [0.985, 0.993] | 0.982 [0.977, 0.987] | 1.354 [1.349, 1.359] | 1.363 [1.356, 1.372] |

## Admission plus release


| Case | ns/request E / G / C / D | G/E | D/C | E/C | G/D |
|---|---:|---:|---:|---:|---:|
| stable | 401.03 / 377.59 / 378.91 / 355.47 | 0.940 [0.932, 0.948] | 0.940 [0.932, 0.945] | 1.058 [1.052, 1.067] | 1.059 [1.051, 1.073] |
| half | 429.36 / 399.09 / 378.91 / 355.47 | 0.933 [0.900, 0.987] | 0.937 [0.931, 0.947] | 1.129 [1.089, 1.159] | 1.119 [1.088, 1.164] |
| replace | 420.24 / 395.19 / 378.91 / 355.47 | 0.945 [0.916, 0.964] | 0.938 [0.930, 0.952] | 1.106 [1.089, 1.140] | 1.112 [1.080, 1.142] |
| roomy | 399.75 / 377.59 / 378.91 / 355.47 | 0.942 [0.932, 0.948] | 0.938 [0.929, 0.948] | 1.055 [1.045, 1.062] | 1.060 [1.049, 1.066] |
| roomy-replace | 401.03 / 377.27 / 378.91 / 355.47 | 0.941 [0.934, 0.945] | 0.935 [0.931, 0.948] | 1.056 [1.052, 1.062] | 1.062 [1.051, 1.070] |
| boundary | 633.14 / 609.70 / 516.91 / 492.18 | 0.964 [0.951, 0.981] | 0.951 [0.945, 0.957] | 1.223 [1.216, 1.235] | 1.238 [1.229, 1.255] |
| three | 899.75 / 885.41 / 749.36 / 736.66 | 0.986 [0.970, 0.993] | 0.982 [0.977, 0.985] | 1.200 [1.189, 1.208] | 1.202 [1.189, 1.214] |
| eight | 2128.91 / 2108.72 / 1662.75 / 1634.11 | 0.989 [0.980, 0.998] | 0.982 [0.980, 0.985] | 1.280 [1.275, 1.287] | 1.291 [1.281, 1.300] |
| long | 30032.55 / 29716.15 / 22432.95 / 22058.59 | 0.989 [0.985, 0.995] | 0.983 [0.980, 0.985] | 1.337 [1.329, 1.343] | 1.347 [1.343, 1.352] |
| long-tail | 30143.23 / 29846.68 / 22617.18 / 22229.49 | 0.989 [0.986, 0.993] | 0.983 [0.978, 0.988] | 1.333 [1.329, 1.339] | 1.341 [1.335, 1.350] |

## Warm repeats

A repeats G and X repeats E in separate calibration processes. The last two columns check same-code admission timing.

| Case | Admission G/E | Admission A/X | X/E | A/G |
|---|---:|---:|---:|---:|
| stable | 0.939 [0.926, 0.947] | 0.939 [0.931, 0.944] | 1.000 [0.992, 1.010] | 1.000 [0.993, 1.009] |
| half | 0.951 [0.902, 1.003] | 0.948 [0.895, 0.997] | 1.015 [0.950, 1.059] | 1.009 [0.948, 1.059] |
| replace | 0.942 [0.909, 0.976] | 0.946 [0.922, 0.977] | 1.004 [0.962, 1.036] | 1.007 [0.983, 1.035] |
| roomy | 0.939 [0.932, 0.949] | 0.938 [0.931, 0.949] | 1.000 [0.990, 1.007] | 1.000 [0.984, 1.009] |
| roomy-replace | 0.939 [0.935, 0.945] | 0.939 [0.930, 0.943] | 1.000 [0.997, 1.010] | 1.000 [0.993, 1.007] |
| boundary | 0.961 [0.907, 0.976] | 0.958 [0.940, 0.979] | 1.001 [0.986, 1.019] | 0.999 [0.971, 1.057] |
| three | 0.986 [0.970, 1.004] | 0.987 [0.971, 0.997] | 1.000 [0.983, 1.020] | 0.998 [0.988, 1.009] |
| eight | 0.986 [0.972, 0.998] | 0.988 [0.972, 0.996] | 0.996 [0.971, 1.010] | 1.000 [0.986, 1.009] |
| long | 0.988 [0.983, 0.993] | 0.988 [0.982, 0.994] | 1.001 [0.993, 1.009] | 0.999 [0.997, 1.004] |
| long-tail | 0.988 [0.983, 0.995] | 0.988 [0.984, 0.992] | 1.001 [0.994, 1.006] | 1.000 [0.995, 1.006] |

## Concurrent registration and removal


| Pairs/s and case | Admission ns E / G / X / A | G/E | A/X | X/E | A/G |
|---|---:|---:|---:|---:|---:|
| 1000/half | 418.233 / 392.860 / 416.037 / 392.772 | 0.941 [0.918, 0.964] | 0.942 [0.918, 0.975] | 0.996 [0.977, 1.024] | 1.004 [0.977, 1.032] |
| 1000/three | 883.968 / 869.902 / 885.888 / 869.791 | 0.984 [0.972, 0.990] | 0.982 [0.978, 0.993] | 1.002 [0.979, 1.006] | 1.000 [0.989, 1.007] |
| 5000/half | 417.402 / 390.955 / 417.751 / 392.462 | 0.937 [0.914, 0.965] | 0.940 [0.910, 0.969] | 0.996 [0.973, 1.033] | 1.000 [0.978, 1.031] |
| 5000/three | 886.734 / 871.579 / 886.493 / 871.344 | 0.982 [0.975, 0.987] | 0.982 [0.977, 0.988] | 0.998 [0.992, 1.004] | 0.999 [0.995, 1.004] |

| Pairs/s and case | Admission + release ns E / G / X / A | G/E | A/X | X/E | A/G |
|---|---:|---:|---:|---:|---:|
| 1000/half | 435.265 / 410.126 / 433.015 / 409.827 | 0.943 [0.921, 0.966] | 0.945 [0.921, 0.976] | 0.996 [0.977, 1.024] | 1.005 [0.978, 1.031] |
| 1000/three | 924.689 / 910.224 / 926.368 / 909.044 | 0.984 [0.971, 0.992] | 0.982 [0.977, 0.992] | 1.002 [0.979, 1.006] | 1.000 [0.989, 1.007] |
| 5000/half | 434.566 / 408.211 / 435.022 / 409.462 | 0.939 [0.917, 0.967] | 0.942 [0.913, 0.971] | 0.997 [0.974, 1.031] | 1.000 [0.978, 1.030] |
| 5000/three | 927.340 / 911.347 / 926.939 / 910.389 | 0.982 [0.975, 0.986] | 0.983 [0.978, 0.988] | 0.999 [0.992, 1.004] | 0.999 [0.996, 1.005] |

| Pairs/s and case | Writer p95 µs E / G / X / A | G/E | A/X | X/E | A/G |
|---|---:|---:|---:|---:|---:|
| 1000/half | 3.417 / 0.375 / 3.417 / 0.375 | 0.110 [0.106, 0.740] | 0.110 [0.107, 0.500] | 0.988 [0.214, 1.766] | 1.000 [0.600, 1.109] |
| 1000/three | 3.333 / 3.292 / 3.375 / 0.709 | 0.988 [0.195, 3.809] | 0.335 [0.198, 1.295] | 1.006 [0.200, 4.445] | 0.994 [0.200, 1.700] |
| 5000/half | 3.375 / 0.375 / 3.375 / 0.375 | 0.113 [0.110, 0.429] | 0.126 [0.110, 0.631] | 1.000 [0.222, 3.857] | 1.000 [0.562, 1.333] |
| 5000/three | 2.625 / 1.083 / 1.875 / 0.812 | 0.942 [0.200, 4.208] | 0.724 [0.200, 4.622] | 0.918 [0.200, 4.943] | 0.916 [0.200, 4.622] |
