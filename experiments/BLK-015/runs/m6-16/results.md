# BLK-015 | Writer latency depends on the interval between updates

The [initial regression](../m6-15/results.md) repeated when one reader
continuously compared deep prefixes and the writer requested a fixed
100 µs sleep. With varying delays, the candidate improved both the median
and p95. **Fixed-interval regressions remain unresolved for periodic workloads.**

| Requested sleep | Observed median sleep, eager / lazy µs | Writer median, eager / lazy µs | Writer p95, eager / lazy µs |
| --- | ---: | ---: | ---: |
| 50 µs | 79.92 / 79.88 | 39.29 / 5.93 | 42.02 / 8.65 |
| 100 µs | 154.92 / 155.00 | 4.45 / 13.31 | 39.71 / 18.29 |
| 150 µs | 229.96 / 230.06 | 6.15 / 22.46 | 10.65 / 26.96 |
| Variable 25–175 µs | 155.24 / 155.23 | 21.79 / 15.47 | 38.94 / 28.40 |

Under variable delays the median paired ratio was 1.40×, with second
and ninth ratios of 1.36 and 1.44. The four-reader shared-header case
reduced writer p95 from 104.38 to 11.81 µs. For four deep readers the
median paired writer ratio was 1.24× with endpoints 0.90 and 1.47.
Those endpoints leave a slowdown plausible.

This trial used the same index source in both studies. All 20 combinations
used a single follow-up executable. Each condition used ten processes
with 256 writer observations per arm. Reader assertions ran continuously.
Actual sleeps exceeded the requested durations. The writer waited after
each operation, so changing operation cost also changed the achieved rate.
Scheduling or periodic alignment could influence the result. The measurements
cannot isolate the cause or predict a serving latency change.

Next, replay observed arrival times independently of writer completion,
with representative mixtures of prefix depths. Check writer tails and
rank decisions before recommending an upstream change. Apple M6 CPU only,
zero GPU-hours and €0 cloud spend.

[Protocol](protocol.md) · [Manifest](manifest.json) · [All timings](summary.json)
· [Raw data](samples.json.gz) · [Rust workloads](../../../../benchmarks/cpu-owners/src/lookup.rs)
