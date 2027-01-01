# BLK-015 | More matching entries do not explain the single-reader gap

**The primary hypothesis failed.** With one mixed-depth reader, increasing
the number of long matches from one to 92 added about 3.8 µs to both
implementations. Chain's extra time over lazy changed by −59 ns
[−197, −3]. The expected positive difference did not appear.

## Paired reader time

The [same binary](source.json) as [m6-25](../m6-25/results.md) runs
the first matching guide at position one in both conditions. Only
the other 91 entries differ. Values are median within-process chain
minus lazy time per lookup, in ns. The last column subtracts the two
gaps within each adjacent process pair before taking the median.
Brackets show the second and eleventh ordered differences of 12.

| Reader workload | 1 matching entry | 92 matching entries | Change in gap |
|---|---:|---:|---:|
| 64 tokens | 1.9 | 7.7 | 6.3 [−7.0, 11.5] |
| 4,096 tokens | 1,393 | 1,359 | −32 [−91, 3] |
| 32,704 tokens | 11,313 | 11,093 | −204 [−417, 213] |
| Mixed | 3,701 | 3,637 | −59 [−197, −3] |
| Mixed, 4 readers and writer | 2,669 | 2,991 | 323 [243, 439] |

With four readers and a writer, extra final comparisons did increase
the gap by 323 ns. There was already a 2,669 ns gap with one matching
entry. These costs include contention. Chain reduced writer p95 by
60.3 and 55.3 µs respectively.

For a single mixed reader, the difference between real chain and the
all-enabled probe was 4,387 ns with one match and 4,357 ns with 92.
Its paired change was −40 ns [−176, 119]. The real implementation has
an indexed suffix hashing loop while the probe walks paired slices.
Test that difference directly. Timing does not identify a particular
compiler optimization or machine instruction.

Each process ran 0, b, c and d from the [protocol](protocol.md).
All 15 Rust tests passed. All 61,938,446 concurrent rank vectors were
valid across 98,304 update pairs. The fixed guide is a diagnostic
assumption. CPU metadata only on Apple M6. No GPU use, €0 cloud spend.

[Manifest](manifest.json) · [Raw samples](samples.json.gz) ·
[Process and paired summaries](summary.json)

```sh
python3 -m scripts.owner_prefix_costs --verify experiments/BLK-015/runs/m6-26
```
