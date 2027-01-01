# BLK-015 | Restoring the push loop still leaves inline full matches slower

**Reject the eight-hash local push buffer.** With one entry per rank,
513-token prompts and 512 matching tokens, it reached 73.9% of fixed
throughput [69.7%, 74.8%]. It lost all 12 pairs and took an extra
110.5 ns per lookup [106.6, 127.2]. The [protocol](protocol.md)
required at least 95%. The initial window also lost 27.2%.

## What changed

[The first inline implementation](../m6-31/results.md) used a shared
mutable slice, an explicit filled count and a zeroed heap fallback.
This [second implementation](../../../../benchmarks/cpu-owners/pushed.patch)
uses one macro for the fixed scan with two storage types. Short prompts
use a local array and push method. Longer prompts use the original
capacity-reserved vector. The harness checks the scan source against F.

The [allocation tests](../../../../benchmarks/cpu-owners/inline_tests.rs)
again confirmed zero allocations on the lookup thread for hits through
576 tokens, one above that through 1,025, and zero on tested misses.
Both variants used the same tests. See [test output](system.txt).
No allocation counter ran in the timed binary.

## Sustained reader results

| Workload | Local push vs fixed | Local push vs lazy |
|---|---:|---:|
| Sparse, 64 matched | +19.2% | +12.8% |
| Sparse, 512 matched | −26.1% | −30.6% |
| Sparse, shuffled mix | −24.4% | −26.1% |
| Sparse, grouped mix | −24.5% | −26.8% |
| Two entries per rank, 64 matched | +37.0% | +11.4% |
| 64 entries per rank, mixed | −16.3% | −4.2% |
| 576 tokens, 512 matched | −25.2% | −29.3% |
| 577 tokens, 512 matched | +3.4% | −1.0% |
| 577 tokens, 576 matched | +1.9% | +4.7% |
| Long mixed, four readers | +1.0% | +7.3% |

The early path saved 17.2 ns on sparse 64-token matches. The full
match still paid a penalty with the original scan source. At 577
tokens and on long mixed reads, the paired ranges versus fixed
included parity. The large long-prompt regression from the first study
did not recur. Comparisons are against the reference in each binary.
These experiments cannot identify the responsible instructions.

Four reader cases missed the floor versus lazy, and six versus fixed.
No median writer p95 exceeded 110% of either reference. Long-read
writer p95 fell from 93.146 µs on lazy to 40.709 µs, a paired factor
of 2.353 [2.130, 2.521]. The fixed median was 39.999 µs. Smaller
writer timings approach clock resolution.

Keep fixed as the comparison point. Next, try keeping the first two
hashes in scalar locals and allocating the existing vector only when
an entry needs a third block. That would target the early-divergence
benefit while retaining the vector for full matches.

## Measurements

L is lazy, F is the fixed chain, P uses the local push buffer. Each
case used 12 processes with all six orders twice. The first 512
updates are separate in the [summary](summary.json). The tables show
the next 2,048 updates. Brackets give second and eleventh ordered
values of paired ratios. Above one favors the newer implementation.
Individual arm medians may give a different ratio.

| Case | Thousand reads/s, L / F / P | F/L | P/L | P/F |
|---|---:|---:|---:|---:|
| 01-512 | 3409.672 / 3199.390 / 2360.778 | 0.946 [0.937, 0.995] | 0.694 [0.688, 0.715] | 0.739 [0.697, 0.748] |
| 01-64 | 9911.505 / 9348.541 / 11244.606 | 0.944 [0.855, 0.978] | 1.128 [1.100, 1.199] | 1.192 [1.164, 1.352] |
| 01-group | 3520.508 / 3489.423 / 2578.964 | 0.971 [0.917, 1.016] | 0.732 [0.722, 0.752] | 0.755 [0.735, 0.787] |
| 01-mix | 3438.378 / 3383.857 / 2541.016 | 0.976 [0.957, 1.035] | 0.739 [0.737, 0.757] | 0.756 [0.729, 0.772] |
| 02-64 | 9727.256 / 7888.345 / 10817.635 | 0.814 [0.787, 0.940] | 1.114 [1.083, 1.132] | 1.370 [1.152, 1.389] |
| 64-mix | 1076.773 / 1242.925 / 1036.415 | 1.141 [1.111, 1.178] | 0.958 [0.935, 0.975] | 0.837 [0.808, 0.872] |
| deep | 96.419 / 116.262 / 118.208 | 1.202 [1.138, 1.221] | 1.211 [1.155, 1.255] | 1.015 [0.992, 1.061] |
| early | 10979.752 / 11861.902 / 11911.688 | 1.070 [1.037, 1.092] | 1.082 [1.043, 1.099] | 1.006 [1.000, 1.014] |
| edge-576-512 | 3281.775 / 3051.226 / 2307.288 | 0.943 [0.920, 0.956] | 0.707 [0.689, 0.723] | 0.748 [0.721, 0.773] |
| edge-577-512 | 2942.334 / 2806.015 / 2868.374 | 0.954 [0.944, 0.993] | 0.990 [0.961, 1.031] | 1.034 [0.982, 1.084] |
| edge-577-576 | 2777.093 / 2776.563 / 2872.848 | 1.000 [0.977, 1.054] | 1.047 [0.995, 1.078] | 1.019 [0.997, 1.091] |
| loaded | 84.249 / 86.251 / 86.410 | 1.023 [1.019, 1.030] | 1.024 [1.019, 1.029] | 1.002 [0.997, 1.014] |
| long-read | 322.929 / 343.184 / 345.915 | 1.056 [1.041, 1.071] | 1.073 [1.043, 1.080] | 1.010 [0.994, 1.029] |
| short-4 | 3497.898 / 3680.563 / 3493.662 | 1.051 [1.045, 1.064] | 0.998 [0.986, 1.031] | 0.948 [0.939, 0.966] |

| Case | Scheduled arrival to completion p95 µs, L / F / P | L/F | L/P | F/P |
|---|---:|---:|---:|---:|
| 01-512 | 1.792 / 0.375 / 0.333 | 4.697 [1.799, 8.333] | 5.380 [2.126, 9.634] | 1.126 [1.123, 1.252] |
| 01-64 | 0.459 / 0.604 / 0.396 | 0.841 [0.473, 1.333] | 1.160 [0.500, 1.445] | 1.155 [0.589, 2.109] |
| 01-group | 0.834 / 0.458 / 0.375 | 2.056 [1.542, 7.794] | 2.364 [2.000, 8.667] | 1.221 [1.000, 1.252] |
| 01-mix | 2.542 / 0.416 / 0.375 | 6.005 [1.904, 7.891] | 6.779 [2.000, 8.667] | 1.109 [1.000, 1.221] |
| 02-64 | 0.459 / 0.562 / 0.375 | 0.876 [0.527, 1.101] | 1.047 [0.611, 1.445] | 1.500 [0.555, 2.112] |
| 64-mix | 8.458 / 1.042 / 1.750 | 7.629 [2.569, 8.667] | 5.355 [2.598, 8.003] | 0.923 [0.320, 1.386] |
| deep | 286.522 / 46.166 / 45.750 | 6.361 [5.670, 6.556] | 6.398 [5.767, 6.888] | 1.007 [0.950, 1.025] |
| early | 3.708 / 3.542 / 3.479 | 1.070 [0.913, 1.191] | 1.059 [0.838, 1.191] | 1.006 [0.838, 1.095] |
| edge-576-512 | 3.229 / 0.375 / 0.333 | 8.240 [2.667, 8.779] | 9.635 [2.994, 9.856] | 1.126 [1.109, 1.249] |
| edge-577-512 | 1.333 / 0.375 / 0.375 | 3.415 [1.901, 8.667] | 3.082 [1.910, 8.667] | 1.000 [0.899, 1.112] |
| edge-577-576 | 3.229 / 0.375 / 0.375 | 8.445 [2.000, 8.776] | 7.753 [2.000, 8.667] | 1.000 [0.819, 1.221] |
| loaded | 36.354 / 13.312 / 13.250 | 2.802 [2.387, 3.090] | 2.792 [2.668, 2.943] | 0.998 [0.953, 1.306] |
| long-read | 93.146 / 39.999 / 40.709 | 2.366 [2.105, 2.554] | 2.353 [2.130, 2.521] | 0.993 [0.969, 1.014] |
| short-4 | 19.230 / 3.625 / 3.479 | 5.146 [3.535, 5.808] | 5.405 [3.983, 5.951] | 1.042 [0.764, 1.573] |

## Verification

168 processes, 1,290,240 timed insert/remove pairs and 502,162,402
concurrent lookups with full 16-rank checks. All four corrected
implementations matched 79,737 exact serial token queries each.
All 24 Rust tests passed. Apple M6 CPU, synthetic integer metadata.
No inference, precision changes, GPU hours or cloud spend.

[Manifest](manifest.json) · [Raw samples](samples.json.gz) · [Source hashes](source.json)

```sh
python3 -m scripts.owner_pushed --verify experiments/BLK-015/runs/m6-32
```
