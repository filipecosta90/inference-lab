# BLK-015 | Isolating the cost of a second read lock, guide search and Arc

**The second lock acquisition was the largest incremental cost for short
matches under contention.** With four readers, a 64-token match and a
burst writer, adding an immediate release and reacquisition cost 230.4 ns
per lookup [223.9, 238.9]. With a single reader and no writer it cost
1.9 ns [1.3, 2.6]. Four readers without a writer already paid 236.6 ns
[225.4, 245.6]. Reader competition is sufficient to reproduce the penalty.

## Reference counting and repeated searches

Under the actual split-lock pattern with four readers and a writer,
one Arc clone and drop added 38.9 ns [24.9, 73.8] on early matches.
A repeated search finding the guide immediately changed time by −0.07 ns
[−8.32, 6.42]. No clear direction. With 91 preceding misses, that search
cost 23.2 ns [16.7, 31.6] under the same split pattern. Single-reader
controls with one matching entry found a 30.5 ns cost for a last-entry
search versus −0.3 ns with the guide first, averaged over other settings.

The Arc effect changes with lock placement. Its pooled estimate spans
zero in the primary workload. Within split guards the effect is positive.
This measures reader-side reference traffic on an already allocated
slice, including synchronization effects. It excludes registration
allocation, copying and final destruction.

## Sustained reader time

Each column is a matched difference in ns per completed lookup. Positive
means slower. The [protocol](protocol.md) defines the 12 modes. Immediate
adds a release and reacquisition after hashing. Move shifts the release
to before hashing with the same lock count. Split compares unlocking
around hashing with holding one lock throughout. Search and Arc average
over all other settings. Brackets show second and thirteenth ordered
process differences across 14 processes. Medians need not add.

| Case | Immediate | Search | Arc | Move | Split |
|---|---:|---:|---:|---:|---:|
| early-1 | 1.9 [1.3, 2.6] | -0.4 [-1.2, 0.6] | 0.9 [0.6, 1.6] | -0.6 [-1.8, 0.0] | 1.3 [0.8, 2.4] |
| early-4 | 236.6 [225.4, 245.6] | 0.4 [-3.1, 2.6] | 5.6 [-15.8, 26.2] | 39.6 [32.4, 67.8] | 272.2 [268.2, 310.7] |
| early-4w | 230.4 [223.9, 238.9] | 1.6 [-2.6, 5.6] | -11.2 [-17.5, 26.1] | 40.3 [33.5, 50.9] | 270.7 [265.0, 274.6] |
| front-1 | 2.2 [1.5, 2.6] | -0.3 [-0.6, 0.0] | 0.9 [0.8, 1.4] | -0.9 [-1.2, -0.5] | 1.3 [1.0, 1.6] |
| late-1 | 2.5 [-1.0, 3.1] | 30.5 [27.9, 32.3] | 2.1 [1.7, 6.4] | -0.1 [-0.4, 0.8] | 2.4 [-1.1, 6.3] |
| late-4w | 209.6 [204.8, 233.9] | 30.8 [21.5, 36.2] | 5.4 [-0.8, 12.6] | 68.7 [57.8, 82.1] | 276.0 [268.8, 317.5] |
| mixed-1 | 1.6 [-14.0, 152.6] | 2.0 [-102.4, 16.7] | -2.7 [-106.0, 7.5] | 0.8 [-155.7, 32.9] | 4.1 [-15.0, 32.2] |
| mixed-4 | 53.0 [-160.3, 68.0] | 0.4 [-159.1, 202.4] | -41.0 [-102.3, 88.9] | 2.7 [-151.0, 178.7] | 27.2 [-112.9, 116.4] |
| mixed-4w | -90.1 [-133.9, -43.8] | 14.0 [-24.7, 43.8] | 6.6 [-16.2, 46.1] | -332.8 [-361.2, -287.1] | -417.6 [-454.3, -368.2] |

Early has 92 entries sharing the first block. Front and late have one
matching entry at position 1 or 92. All three match only 64 tokens.
Mixed cycles through five depths up to 32,704. Suffix w adds the writer.
The other cases use the same clock thread without updates.

## Sustained writer response p95

Matched differences in µs including queueing, with the same conventions.

| Case | Immediate | Search | Arc | Move | Split |
|---|---:|---:|---:|---:|---:|
| early-4w | -2.5 [-5.9, -1.7] | -0.3 [-1.8, 0.2] | -0.1 [-0.9, 1.0] | -0.2 [-0.4, 0.2] | -2.8 [-5.9, -1.9] |
| late-4w | -2.4 [-3.8, -1.1] | 0.5 [-0.3, 1.9] | 0.7 [-0.2, 1.6] | -0.7 [-1.4, 0.0] | -3.1 [-4.3, -2.0] |
| mixed-4w | -34.1 [-40.5, -29.7] | 0.9 [-3.1, 3.5] | -1.6 [-5.5, 0.7] | -15.8 [-19.7, -13.6] | -50.4 [-58.2, -43.8] |

With mixed prompts and an active writer, splitting the guard improved
both reader time and writer p95 in the diagnostic. Wait-inclusive costs
can be negative because a different lock schedule changes contention.

## What remains unexplained

In early-4w the real chain path cost 275.8 ns more than lazy. The
all-enabled probe differed from real chain by −6.7 ns [−22.6, 0.3].
In mixed-4w real chain cost 2,986 ns more than lazy, and the all-enabled
probe ran 2,500 ns faster than real chain [−2,609, −2,404]. Its specialized
control flow does not reproduce the full algorithm there. Do not add
these effects to explain that residual. Test scaling with the number
of entries requiring long comparisons in the final scan.

The fixed guide is safe only because no permanent entry can disappear
and the transient entry never extends farther. This shortcut is not a
candidate for a live serving index. Apple M6 CPU, 126 processes,
818,686,261 concurrent lookups and 602,112 register/remove pairs. All
observations matched allowed rank vectors. All 15 Rust tests passed,
including reference-count and guard-lifetime checks. The production
paths also passed the serial oracle. Zero GPU hours, €0 cloud spend.

[Manifest](manifest.json) · [Raw samples](samples.json.gz) ·
[Effects, interactions and individual process results](summary.json)

```sh
python3 -m scripts.owner_costs --verify experiments/BLK-015/runs/m6-25
```
