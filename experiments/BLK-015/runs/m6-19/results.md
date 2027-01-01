# BLK-015 | Burst regressions depend on load and run order

**All 13 plain losses under two competing CPU tasks happened with lazy
first**, 13 of 20 versus zero of 20 eager first. The placement build
showed the same split, 10 of 20 versus zero of 20. This order breakdown
was exploratory. The original two outliers were also lazy first.
One severe plain loss occurred in 120 pairs. The plain binary hash
matches [m6-17](../m6-17/source.json).

| Build | Competing tasks | Eager / lazy write p95, µs | Eager / lazy reader rate, thousands/s | P95 over 60 µs, eager / lazy | Lazy losses | ≥1.5× slower |
|---|---:|---:|---:|---:|---:|---:|
| Plain | 0 | 34.90 / 28.27 | 30.8 / 103.1 | 1 / 0 | 0 | 0 |
| Plain | 1 | 85.98 / 56.08 | 28.4 / 83.9 | 40 / 10 | 0 | 0 |
| Plain | 2 | 42.83 / 40.98 | 28.7 / 84.7 | 18 / 2 | 13 | 1 |
| Sampled | 0 | 34.92 / 27.96 | 30.7 / 103.1 | 0 / 0 | 1 | 0 |
| Sampled | 1 | 86.58 / 59.23 | 28.4 / 83.5 | 40 / 19 | 0 | 0 |
| Sampled | 2 | 43.73 / 37.38 | 28.7 / 84.1 | 17 / 1 | 10 | 1 |

Each row covers 40 pairs. Shown are medians across processes. At every
load both sampled median rates and p95s stayed within the predeclared
10% of plain values. Individual outcomes can still differ. The plain
severe loss was pair 180, seed 7, with p95 going from 40.33 to 62.21 µs
and lazy throughput of 84,592/s. Adding one competitor hurt absolute
latency more consistently than adding two. Neither workload represents
a measured production distribution.

## Placement

The [protocol](protocol.md) groups writes by the two reader completion
samples bracketing the write start. Each cell below shows long writes
(service over 40 µs) divided by all writes in that group. The first
letter identifies the reader device-tree class and the second the
writer class. Change means the two reader CPU IDs differ.

| Arm | Tasks | Change | PP | PM | MP | MM | EE |
|---|---:|---:|---:|---:|---:|---:|---:|
| Eager | 0 | 134/17649 | 85/2831 | — | — | — | — |
| Lazy | 0 | 15/13739 | 17/6714 | 0/4 | 0/7 | 1/16 | — |
| Eager | 1 | 2096/14238 | 654/5731 | 30/183 | 17/298 | 2/7 | 7/23 |
| Lazy | 1 | 1552/14077 | 296/5254 | 13/248 | 19/776 | 6/125 | — |
| Eager | 2 | 1125/16137 | 211/2233 | 23/80 | 5/98 | 106/1932 | — |
| Lazy | 2 | 431/14199 | 49/1878 | 10/108 | 2/345 | 35/3950 | — |

A change of CPU ID was common even at zero load. As an exploratory check,
distinguish changes across CPU classes from changes within a class.
With two competitors, lazy service exceeded 40 µs for 367/4,375 starts
bracketed by different reader classes (8.39%) and 160/16,105 bracketed
by the same class (0.99%). Eager rates were 635/4,085 (15.54%) and
835/16,395 (5.09%). Several writes can share the same two samples.
The second sample can follow lock release, so a change can be a
consequence of contention.

In sampled pair 30, the severe lazy loss, 364 of 512 lazy writes had
different bracketing reader classes versus zero eager writes. Writer
endpoints were mostly P for lazy and entirely M for eager. Lazy p95
reached 61.58 µs versus 38.33 µs eager. Comparing arms under different
scheduling conditions can reverse the result. The original outliers
have no CPU samples to establish what happened there.

Next, separate first-arm costs from code changes with same-arm controls
and reversed pairs in the same process.

## Evidence

Apple M6 CPU only. All 245,760 writes and 1,467,581 concurrent lookups
completed. All observed vectors matched an allowed state. Both builds
passed 79,737 exact serial queries and four Rust tests. Zero GPU hours,
€0 cloud cost. The workload compares CPU prefix routing only.

[Manifest](manifest.json) · [Raw samples](samples.json.gz) ·
[Per-pair summaries](summary.json) · [Source hashes](source.json)

```sh
python3 -m scripts.placement_owners --verify experiments/BLK-015/runs/m6-19
```
