# BLK-015 | Changing only the hash loop recovers mixed-depth throughput

**The paired-slice loop increased long mixed-depth reader throughput by
28.0% over the indexed chain** [25.1%, 29.5%]. Separate the cost of the
loop from synchronization when interpreting [the earlier comparison](../m6-24/results.md).
The [factorial study](../m6-25/results.md) found an unexplained mixed-depth
gap and the [depth control](../m6-26/results.md) showed it persisted with
just one matching entry.

| Four readers, equal prefix weights | Lazy | Indexed chain | Paired slices |
|---|---:|---:|---:|
| Lookups/s | 328,652 | 264,532 | 338,855 |
| Writer p95, µs | 89.06 | 38.50 | 40.48 |

The new loop improved paired reader rate 2.9% [0.3%, 4.5%] over lazy
while reducing writer p95 by a paired factor of 2.19 [1.99, 2.34].
Writer p95 increased relative to the indexed chain. The change passed
the primary comparison but **failed the early-divergence reader limit**.
When all prompts matched only the first 64 tokens, throughput was 53.2%
of lazy [51.7%, 54.5%]. In this case the two chain variants performed
similarly. Both pay for a second lock acquisition after hashing just
one extra block. That matches the large measured short-match lock cost.

## What changed

Both [indexed](../../../../benchmarks/cpu-owners/chain.patch) and
[paired-slice](../../../../benchmarks/cpu-owners/zipped.patch) patches
apply independently to lazy.patch. The driver requires identical Rust
index code outside the extension loop. Z walks prompt blocks and cached
hashes in parallel, stopping at their first mismatch. It handles the
bounded third-pass fallback in a separate loop. C uses indexed loads
and checks the fallback condition inside the loop. The comparison
includes compiler and scheduling effects. It cannot identify the cost
of a particular instruction.

One next test is to check only the second block before releasing the
read guard, retaining paired iteration for long suffixes. The previous
hybrid also kept short prompts locked and changed several behaviors.
The results here do not establish that a new combination will pass.

## Full sustained comparison

L is lazy, C is indexed chain and Z is paired slices. Each row has
12 balanced processes. Writer p95 is scheduled arrival to completion.
Above one favors the candidate named second in the L, C, Z sequence.
The paired ratios are medians with second and eleventh ordered values.
Individual arm medians need not yield the median paired ratio.

| Case | Writer p95 µs, L / C / Z | L/C | L/Z | C/Z |
|---|---:|---:|---:|---:|
| deep | 285.479 / 40.000 / 46.000 | 7.132 [6.883, 7.668] | 6.184 [6.070, 6.605] | 0.864 [0.836, 0.907] |
| early | 4.667 / 1.542 / 1.541 | 2.880 [2.046, 4.432] | 2.847 [1.904, 4.435] | 1.001 [0.654, 1.250] |
| idle-long | 149.791 / 150.229 / 150.270 | 0.997 [0.996, 0.998] | 0.997 [0.996, 0.998] | 1.000 [0.999, 1.001] |
| idle-short | 0.208 / 0.208 / 0.208 | 1.000 [0.995, 1.005] | 1.000 [0.995, 1.005] | 1.000 [0.995, 1.000] |
| loaded | 36.353 / 12.438 / 13.229 | 2.969 [2.731, 4.114] | 2.753 [2.130, 3.880] | 0.930 [0.708, 0.981] |
| long-both | 427.938 / 260.500 / 308.688 | 1.654 [1.617, 1.670] | 1.387 [1.375, 1.411] | 0.844 [0.830, 0.859] |
| long-miss | 1.333 / 0.917 / 0.917 | 1.442 [1.260, 1.649] | 1.362 [1.172, 1.542] | 0.965 [0.840, 1.091] |
| long-read | 89.062 / 38.500 / 40.480 | 2.322 [2.049, 2.404] | 2.186 [1.994, 2.341] | 0.952 [0.928, 0.974] |
| miss-1 | 0.667 / 0.645 / 0.645 | 1.065 [1.000, 1.133] | 1.064 [0.941, 1.134] | 1.000 [0.939, 1.000] |
| miss-4 | 1.438 / 1.250 / 1.333 | 1.117 [1.030, 1.242] | 1.093 [0.972, 1.296] | 0.955 [0.782, 1.201] |
| short-1 | 8.312 / 1.083 / 1.083 | 7.718 [6.783, 7.926] | 7.636 [4.756, 8.149] | 1.000 [0.600, 1.080] |
| short-4 | 19.666 / 4.834 / 3.625 | 4.124 [3.485, 5.495] | 5.361 [3.478, 5.821] | 1.174 [0.860, 1.566] |
| sparse | 2.188 / 0.375 / 0.375 | 5.833 [2.000, 8.667] | 5.667 [2.109, 8.667] | 1.000 [0.901, 1.112] |

| Case | Reader rate, thousands/s, L / C / Z | C/L | Z/L | Z/C |
|---|---:|---:|---:|---:|
| deep | 99.835 / 89.450 / 116.194 | 0.896 [0.884, 0.914] | 1.162 [1.148, 1.179] | 1.299 [1.266, 1.307] |
| early | 10876.002 / 5860.744 / 5826.449 | 0.535 [0.519, 0.541] | 0.532 [0.517, 0.545] | 0.999 [0.987, 1.009] |
| loaded | 84.666 / 68.406 / 85.988 | 0.807 [0.805, 0.810] | 1.014 [0.998, 1.019] | 1.257 [1.235, 1.259] |
| long-both | 218.613 / 257.452 / 299.853 | 1.177 [1.170, 1.189] | 1.374 [1.354, 1.411] | 1.166 [1.153, 1.197] |
| long-miss | 11441.558 / 13335.727 / 13326.644 | 1.170 [1.155, 1.178] | 1.162 [1.152, 1.174] | 1.001 [0.980, 1.006] |
| long-read | 328.652 / 264.532 / 338.855 | 0.805 [0.799, 0.807] | 1.029 [1.003, 1.045] | 1.280 [1.251, 1.295] |
| miss-1 | 7165.946 / 7205.385 / 7225.303 | 1.005 [0.861, 1.012] | 1.007 [1.004, 1.012] | 1.002 [0.999, 1.101] |
| miss-4 | 12252.663 / 12187.248 / 12171.502 | 0.994 [0.988, 1.000] | 0.996 [0.978, 1.003] | 0.999 [0.990, 1.007] |
| short-1 | 1086.700 / 1007.807 / 1176.370 | 0.925 [0.904, 0.940] | 1.082 [1.050, 1.092] | 1.168 [1.147, 1.197] |
| short-4 | 3484.154 / 3112.992 / 3357.740 | 0.894 [0.885, 0.897] | 0.965 [0.947, 0.974] | 1.078 [1.066, 1.086] |
| sparse | 3693.989 / 2582.278 / 3711.933 | 0.693 [0.681, 0.709] | 0.997 [0.976, 1.015] | 1.444 [1.425, 1.462] |

No median paired writer p95 rose more than 10% against lazy. Short
writer-only results approach timer resolution. Z missed one reader
floor and C missed seven. First-phase data and all trials are in the
[summary](summary.json). See the [protocol](protocol.md) for controls.

## Verification

Apple M6 CPU, 156 processes, 1,198,080 update pairs and 442,724,733
concurrent lookups. Fourteen Rust tests passed including interleaved
removal, replacement and the rescan bound. All three timed algorithms
and the eager reference matched the exact serial oracle on 79,737
queries each. Every concurrent output was an allowed rank vector.
Integer CPU metadata only. No GPU execution, €0 cloud spend.

[Manifest](manifest.json) · [Raw samples](samples.json.gz) · [Build hashes](source.json)

```sh
python3 -m scripts.owner_hash_loop --verify experiments/BLK-015/runs/m6-27
```
