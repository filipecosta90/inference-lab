# BLK-015 | Hashing after the miss check improves writer latency but hurts hits

**Both candidates passed the fast miss control. Both failed the reader
throughput floor on all eight hit workloads.** Keep L as the reference.

On four readers missing at the first token, sustained rates were 12.55,
12.58 and 12.60 million lookups/s. The paired median rate ratio was
1.004 for both candidates and both ranges crossed parity. All three
miss workloads cleared the median thresholds. This does not establish
identical performance.

On four readers with equal match depths, writer p95 fell from 89.42 µs
to 29.00 or 35.75 µs. But paired reader rates fell to 35.1% and 63.4%
of L. Readers ran closed loop. Reducing the number of completed queries
can lower contention and improve writer latency.

## Explanation and correctness

L hashes only as needed under one shared guard. [T](../../../../benchmarks/cpu-owners/two-pass.patch)
releases that guard after the first-block check and hashes the entire
remaining strict prefix. [B](../../../../benchmarks/cpu-owners/batched.patch)
hashes progressively larger batches outside the lock and checks for a
possible longer match between batches. Both patches apply independently
on lazy.patch. Neither changes registration or removal.

When every long query matches just 64 tokens, L needs two blocks, while
T computes 512. B computes two but has to reacquire the guard. On deeper
hits B can compute past the first mismatch. Timing alone cannot isolate
the cost of extra hashing, guard handoffs and altered compiler output.

[Test-only callbacks](../../../../benchmarks/cpu-owners/outside_tests.rs)
verified that the lock was available for writing between passes. Forced
removal, slot replacement and salt changes produced only the final
view's owners. No first-block miss reached suffix hashing. All 12 Rust
tests passed. The eager reference and all three timed implementations
matched the token oracle on 79,737 queries each. All 416,621,701
concurrent lookups matched permitted rank vectors across 1,198,080
updates. This is a finite test, not a proof of linearizability.

## Sustained comparisons

Each row covers 12 processes balanced across six orders. The first
512 updates and next 2,048 ran continuously. See the [protocol](protocol.md)
for workloads and limits. Medians of per-process values can differ from
ratios computed on pairs. Brackets show second and eleventh ordered
paired ratios. Above one favors the candidate.

| Case | Writer p95 µs, L / T / B | L/T | L/B |
|---|---:|---:|---:|
| deep | 299.812 / 41.146 / 40.938 | 7.360 [6.905, 7.494] | 7.327 [6.686, 7.546] |
| early | 3.750 / 0.271 / 3.354 | 14.084 [11.602, 17.551] | 1.249 [1.012, 2.017] |
| idle-long | 149.730 / 149.667 / 149.771 | 1.000 [0.999, 1.001] | 1.000 [0.996, 1.001] |
| idle-short | 0.208 / 0.208 / 0.209 | 1.000 [0.995, 1.005] | 0.998 [0.832, 1.005] |
| loaded | 36.188 / 15.083 / 13.000 | 2.478 [2.226, 3.074] | 3.037 [2.672, 3.502] |
| long-both | 429.250 / 212.270 / 246.084 | 2.030 [1.984, 2.051] | 1.748 [1.697, 1.798] |
| long-miss | 0.896 / 0.917 / 0.875 | 1.025 [0.954, 1.250] | 1.073 [0.840, 1.429] |
| long-read | 89.416 / 29.000 / 35.750 | 3.081 [2.943, 3.351] | 2.491 [2.400, 2.633] |
| miss-1 | 0.667 / 0.667 / 0.667 | 1.000 [0.882, 1.002] | 1.000 [0.937, 1.002] |
| miss-4 | 1.292 / 1.208 / 1.250 | 1.064 [0.892, 1.208] | 1.101 [0.966, 1.416] |
| short-1 | 8.646 / 1.000 / 1.000 | 8.301 [5.601, 9.125] | 8.570 [7.125, 9.292] |
| short-4 | 19.395 / 3.479 / 3.500 | 5.530 [4.243, 5.856] | 5.527 [5.227, 5.893] |
| sparse | 2.042 / 0.333 / 0.333 | 6.243 [2.252, 11.271] | 6.118 [2.252, 9.883] |

| Case | Reader rate, thousands/s, L / T / B | T/L | B/L |
|---|---:|---:|---:|
| deep | 99.199 / 89.902 / 89.148 | 0.907 [0.889, 0.924] | 0.896 [0.878, 0.913] |
| early | 10850.339 / 135.171 / 5645.270 | 0.012 [0.012, 0.013] | 0.519 [0.515, 0.527] |
| loaded | 84.720 / 29.370 / 54.113 | 0.346 [0.345, 0.348] | 0.638 [0.633, 0.640] |
| long-both | 216.162 / 114.504 / 203.096 | 0.529 [0.524, 0.533] | 0.937 [0.928, 0.947] |
| long-miss | 12294.056 / 12081.770 / 12165.031 | 0.990 [0.963, 1.002] | 0.985 [0.973, 1.003] |
| long-read | 326.500 / 114.888 / 207.462 | 0.351 [0.349, 0.353] | 0.634 [0.630, 0.636] |
| miss-1 | 7168.832 / 7183.105 / 7172.947 | 1.001 [0.835, 1.013] | 1.002 [0.829, 1.012] |
| miss-4 | 12553.879 / 12583.879 / 12595.769 | 1.004 [0.991, 1.016] | 1.004 [0.994, 1.011] |
| short-1 | 1086.395 / 990.363 / 1026.726 | 0.901 [0.888, 0.922] | 0.937 [0.926, 0.973] |
| short-4 | 3462.958 / 3277.131 / 3256.321 | 0.946 [0.941, 0.970] | 0.942 [0.933, 0.961] |
| sparse | 3773.410 / 2357.654 / 2718.854 | 0.625 [0.620, 0.636] | 0.723 [0.710, 0.737] |

Short idle times are near timer resolution. No median writer p95 broke
the 10% limit. Next test an immutable reference to one matching entry
to bound suffix hashing without copying the entire index. Revalidate
against the live table before returning any owner.

Apple M6 CPU, integer routing metadata only. Zero GPU hours and €0 cloud
spend. No inference throughput claim.

[Manifest](manifest.json) · [Raw samples](samples.json.gz) ·
[Initial and sustained results](summary.json) · [Build hashes](source.json)

```sh
python3 -m scripts.outside_owners --verify experiments/BLK-015/runs/m6-23
```
