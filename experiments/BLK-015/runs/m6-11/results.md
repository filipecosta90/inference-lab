# BLK-015 | Skipping ineligible snapshots in L1 restore

The [proposed selector](https://github.com/filipecosta90/deepseek-v4.1-flash-1214-rust-blackwell/commit/fc561d1fa29fb71ba507c8927b7a9fdef92efe3d)
passed all 18 CPU comparisons and six baseline calibrations on an Apple M6
with execution order balanced within processes. Both selectors use the
same 192-token ring and full upstream snapshot types. All decisions matched,
including the original slot, length, exact match and encoder replay flags.
The primary saved about 7 µs per warm selection.

| Synthetic workload | Slots | Baseline µs | Candidate µs | Median paired speedup | Second to ninth ratio |
| --- | ---: | ---: | ---: | ---: | ---: |
| Branched prompt, winner at slot 12 | 23 | 100.90 | 93.64 | 1.076× | 1.073–1.081 |
| Repeated prompt | 23 | 104.36 | 51.83 | 2.012× | 2.001–2.023 |
| Mixed lengths after 64 inserts | 45 | 112.17 | 86.30 | 1.300× | 1.296–1.303 |
| Increasing lengths | 23 | 156.66 | 156.38 | 1.000× | 0.991–1.004 |
| First-token miss | 23 | 0.03626 | 0.03650 | 0.992× | 0.986–1.017 |

The candidate skips consecutive snapshots only after updating the winner.
It can skip every remaining snapshot after a maximum exact hit. Increasing
lengths often prevent skips. The worst median was a 0.8% slowdown on the
23-slot first-token miss. The narrowest control margin came from the
64-slot second-token miss with a lower endpoint of 0.9823 against 0.9804.

## Calibration failure and independent follow-up

In the [first native trial](../m6-10/protocol.md), the primary measured
1.075× but the 23-slot second-token and same-tenant misses failed their
baseline-against-baseline checks. The second-token comparison also missed
its speed threshold. For that calibration, running B first gave ratios
of at least 1.07 and running A first gave at most 0.92, despite both
calling the same code. [First summary](../m6-10/summary.json) ·
[First raw data](../m6-10/raw.json.gz) · [First manifest](../m6-10/manifest.json)

The [second protocol](protocol.md) gave each selector both positions
within each timing block. The six baseline median ratios ranged from
0.9985 to 1.0000. Both trials used ten processes per case, the same
candidate, same inputs and same thresholds. Their samples remain separate.

## Scope and reproduction

These warm microbenchmarks model the engine's logical 16 GiB limit and
use real Rust metadata with empty KV payloads. No eviction, setup, transfers
or other cache tiers are timed. No full CUDA build, live requests or model
inference. Zero GPU-hours and €0 cloud cost. Server CPU effects are unknown.

[Harness](../../../../scripts/native_restore.py) · [Workloads](../m6-09/protocol.md) ·
[Manifest and commands](manifest.json) · [All ratios](summary.json) ·
[Raw data](raw.json.gz) · [Decisions](checks.json)

Replay the archived receipts offline from the lab root with Python 3.11+.

```sh
python3 -m scripts.occupancy --verify experiments/BLK-015/runs/m6-10
python3 -m scripts.occupancy --verify experiments/BLK-015/runs/m6-11
```

For fresh timings follow the [CPU setup](../../../../benchmarks/cpu/README.md)
and the exact lab and engine revisions in the manifest. The isolated test
build includes the two regression tests from the candidate commit.
