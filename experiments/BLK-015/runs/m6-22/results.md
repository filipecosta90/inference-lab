# BLK-015 | Short prompts and misses rule out a general snapshot default

**Keep both candidates experimental.** With four readers missing at the
first token, taking an immutable snapshot reduced reader throughput by
12.9% and raised sustained writer p95 from 1.417 to 22.062 µs. Screening
misses under the guard recovered most of the loss, but writer p95 was
still 1.645 µs. With one reader missing, the guarded version lost 10.2%
of reader throughput. Both violated the [predeclared limits](protocol.md).

L is lazy hashing. S is the [immutable snapshot](../m6-21/results.md).
G adds a [guard](../../../../benchmarks/cpu-owners/guarded-snapshot.patch)
to S. A first-block miss returns before cloning the reference, and queries
up to 513 tokens retain the read lock for the search. Longer potential hits
take a snapshot while the lock still protects the first-block check.

## Sustained traffic

Writer p95 is scheduled arrival to completion, in µs. Reader rates are
thousands of exact rank lookups per second. Each number is the median
of 12 processes balanced across all six orders. Each arm ran 512 initial
updates then 2,048 sustained updates. The [summary](summary.json) also
reports the initial phase and per-process values.

| Workload | Writer p95 L / S / G | Reader rate L / S / G |
|---|---:|---:|
| Short miss, 4 readers | 1.417 / 22.062 / 1.645 | 12,377 / 10,829 / 12,327 |
| Short miss, 1 reader | 0.625 / 9.229 / 0.708 | 7,180 / 6,049 / 6,433 |
| Long miss, 4 readers | 1.333 / 12.416 / 1.000 | 11,759 / 10,645 / 12,576 |
| Short hit, 1 reader | 8.312 / 10.791 / 7.125 | 1,085 / 1,071 / 1,134 |
| Short hit, 4 readers | 19.355 / 23.167 / 20.063 | 3,485 / 3,216 / 3,478 |
| Sparse short hit, 1 reader | 3.187 / 0.542 / 0.770 | 3,745 / 3,589 / 3,639 |
| Long hit, 4 readers | 90.354 / 9.959 / 9.334 | 328 / 359 / 360 |
| Long hit and insertion, 4 readers | 432.354 / 181.459 / 186.105 | 217 / 360 / 365 |
| Writer only, short insertion | 0.209 / 0.208 / 0.208 | — |
| Writer only, long insertion | 149.750 / 149.750 / 149.750 | — |

The long insert registers 32,768 tokens. Even without readers its service
can back up the 10 µs spacing within each burst. The short writer-only
times approach clock resolution. Reported latencies include queueing.

## Decision by paired evidence

Ratios are median per-process comparisons with second and eleventh
ordered values in brackets. Reader ratios are candidate/L and time ratios
are L/candidate. Above one favors the candidate. The worst reader case
for both candidates was one short miss reader. The worst writer case was
four short miss readers.

| Case and measure | S | G |
|---|---:|---:|
| Short miss, 4 readers, reader rate | 0.871 [0.864, 0.883] | 0.995 [0.990, 1.007] |
| Short miss, 4 readers, writer p95 | 0.064 [0.062, 0.072] | 0.845 [0.506, 0.971] |
| Short miss, 1 reader, reader rate | 0.843 [0.835, 0.883] | 0.898 [0.806, 0.906] |
| Long hit, 4 readers, writer p95 | 8.930 [7.882, 9.607] | 9.861 [8.129, 22.057] |
| Long hit and insertion, writer p95 | 2.386 [1.932, 2.417] | 2.329 [2.284, 3.255] |

S missed four reader limits and five writer limits. G missed one of
each. A long prompt alone is insufficient to select S. It regressed
on long misses too. Copying a live list of 256 entries and reference
count contention are possible costs. This run measured neither copy
counts nor allocator traffic. [Position effects](../m6-20/results.md)
can also move results. Test a design that keeps the original miss path
and avoids per-write reference checks before considering integration.

## Evidence and recovery

All 120 processes finished and saved raw samples before the summary
script tried to read an absent eager arm. The [analysis fix](https://github.com/filipecosta90/inference-lab/commit/73e1f994ecc30855f3d1544809ddad93f2586c7c)
selects the first configured implementation. Its rebuilt executable and
every Rust module matched the measured SHA-256. No timings were replaced.
The manifest pins the original measurement and uses the corrected commit
for reproduction. The final environment check was taken after recovery.

Apple M6 CPU, 921,600 writes and 354,633,988 concurrent lookups. Eight
Rust tests passed. Eager and all three tested implementations passed
79,737 exact serial oracle queries each. Concurrent checks accepted only
valid complete rank vectors. No KV buffers, model arithmetic or GPU
execution. Zero GPU hours and €0 cloud spend.

[Manifest](manifest.json) · [Raw samples](samples.json.gz) · [Source hashes](source.json)

```sh
python3 -m scripts.stress_owners --verify experiments/BLK-015/runs/m6-22
```
