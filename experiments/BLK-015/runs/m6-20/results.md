# BLK-015 | Identical code can reproduce a burst slowdown

**Run order is a material source of error under competing CPU load.**
When lazy hashing ran against itself with two other CPU tasks, the
first arm was slower than the second in 19 of 20 processes, including
two slowdowns of at least 1.5×. The two identical-code comparisons
were 57.71 versus 37.83 µs and 54.96 versus 36.21 µs. Eager hashing
against itself had seven such slowdowns. No changes were made to either
index module. Each arm started with a fresh index, a new reader and
the usual warmups.

## Same-code controls

E is eager hashing and L is lazy. All times are medians of process
p95s from scheduled write arrival to completion, in µs. Each row has
20 independent processes. Ratios compare positions within a process.
Brackets show the second and nineteenth ordered ratios.

| Other tasks | Order | 1 | 2 | 3 | 4 | First / second | First / last | First slower | At least 1.5× |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | EEEE | 35.29 | 35.10 | 35.21 | 35.42 | 1.010 [0.929, 1.087] | 1.00 | 12 | 1 |
| 0 | LLLL | 27.83 | 27.92 | 28.02 | 28.17 | 0.995 [0.978, 1.037] | 0.99 | 8 | 0 |
| 2 | EEEE | 77.12 | 42.81 | 41.56 | 40.79 | 1.126 [0.970, 2.122] | 1.74 | 17 | 7 |
| 2 | LLLL | 39.46 | 36.17 | 36.17 | 36.38 | 1.106 [1.033, 1.518] | 1.12 | 19 | 2 |

Only loaded LLLL met the [predeclared rule](protocol.md) for a
consistent first-position penalty. The two endpoints for loaded EEEE
span one despite several large slowdowns. The median of paired ratios
can differ substantially from the ratio of position medians.

## Mirrored comparisons

The two loss counts compare lazy against eager in positions 1–2 and
3–4. The last columns average the two p95s per algorithm within each
process, then compare eager to lazy. Ratios above one favor lazy.

| Tasks | Order | 1 | 2 | 3 | 4 | Lazy losses 1–2 | Lazy losses 3–4 | Mean-based losses | Paired eager / lazy |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | ELLE | 35.21 | 28.00 | 28.04 | 35.35 | 1 | 2 | 1 | 1.258 [1.109, 1.506] |
| 0 | LEEL | 27.60 | 34.92 | 35.94 | 27.92 | 0 | 1 | 1 | 1.281 [1.227, 1.914] |
| 2 | ELLE | 78.42 | 37.23 | 36.62 | 41.38 | 0 | 2 | 0 | 1.567 [1.273, 1.767] |
| 2 | LEEL | 46.17 | 42.40 | 41.17 | 36.52 | 11 | 0 | 8 | 1.050 [0.858, 1.408] |

With two competitors, the final pair favored lazy in 38 of 40 processes.
Median paired eager/lazy ratios for those final pairs were 1.136 in
ELLE and 1.133 in LEEL. Averaging the first pair with the last leaves
a large order effect. Reporting just the favorable order would overstate
the benefit. First-use latency also matters for short-lived workloads.

## What this explains

The [earlier exceptions](../m6-17/results.md) both ran lazy first.
[Lock tracing](../m6-18/results.md) found long writes dominated by waits
overlapping reader holds. [Sampling outside locks](../m6-19/results.md)
linked elevated tails to competing tasks and changing CPU placement.
This trial demonstrates that comparing a first arm with a later one
can produce a severe loss against identical code. The old samples lack
CPU and lock traces, so this cannot prove the cause of those two events
or rule out a code-specific regression. No CPU placement policy was
tested as a mitigation.

Keep lazy hashing experimental. Measure first use separately from
sustained traffic, retain same-code controls and test representative
server arrivals before making a deployment claim.

## Evidence

Apple M6 CPU, 160 processes, 327,680 writes, 2,017,164 concurrent
lookups. Four Rust tests and 79,737 exact serial oracle queries passed.
All concurrent rank vectors matched allowed states. Integer routing
metadata only. Zero GPU hours and €0 cloud spend.

[Manifest](manifest.json) · [Raw observations](samples.json.gz) ·
[Process summaries](summary.json) · [Source hashes](source.json)

```sh
python3 -m scripts.order_owners --verify experiments/BLK-015/runs/m6-20
```
