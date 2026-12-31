# BLK-015 | Two ways to skip L1 restore work

**Hold both patches.** Each improved its primary workload and missed one
of 23 controls. The 960 timed processes agreed with the pinned selector on
slot, length, exactness and encoder replay. Later tiers remain outside the
measurement.

| Policy and case | Baseline µs | Candidate µs | Median speedup | Second to ninth paired ratio |
| --- | ---: | ---: | ---: | ---: |
| [Length cutoff](bounds.patch), branched prompts | 263.79 | 57.73 | 4.570× | 4.512–4.621 |
| Length cutoff, same-tenant miss | 0.1242 | 0.1367 | 0.913× | 0.886–0.984 |
| [Exact exit](perfect.patch), repeated prompt | 267.17 | 78.82 | 3.390× | 3.362–3.416 |
| Exact exit, first-token miss | 0.0965 | 0.0957 | 1.005× | 0.933–1.030 |

A length cutoff avoids reading tokens even without a perfect hit. Charging
each matching tenant for the cutoff cost about 12 ns on a full miss.
The exact exit had a different problem. Its median first-token miss was
slightly faster, but the lower paired ratio fell below 0.9804. We cannot
exclude a slowdown above 2%. Both policies passed the order and drift checks.

The [next experiment](../m6-08/results.md) moves the length check into the
winner update. It also examines how cache order, memory limits and a change
to the upstream sliding window constrain these results.

## Reproduce

[Protocol](protocol.md) · [Manifest and commands](manifest.json) ·
[All 48 comparisons](paired.json) · [Raw receipts](paired.json.gz)

Five pilots and one separate confirmation on an Apple M6 used warm,
synthetic CPU data. The paired ratios use ten fresh process pairs per case.
The timing target is the pinned 256-token ring. These measurements do not
establish end-to-end inference gains. Zero GPU-hours and €0 cloud cost.
