# BLK-015 | When does a prefix eviction index pay for itself?

**Prefer the guarded stateless scan for integration testing.** It measured
8.545× on the primary trace of 64 nested snapshots, with the second and
ninth paired ratios at 8.536 and 8.600. All 13 controls passed.
The [local Rust patch with regression test](runs/m6-05/prefix-policy.patch)
changes ancestor computation only. It adds no persistent state or work to
inserts without eviction. No upstream submission is part of this run.

The harness measured CPU metadata on one Apple M6. It cannot establish
inference throughput, first-token latency, GPU speed or the frequency of
these workloads in a server. Whole-prompt token fixtures are synthetic.
All results compare against the upstream policy pinned at
[`d6837b6`](https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell/blob/d6837b65612825eb0b8615a3a13c9281be8810d4/crates/ds-engine/src/prefix_policy.rs#L146).
The reference and candidate use the same Rust victim selector.

The [separate lookup study](runs/m6-06/results.md) measured save and restore
decisions outside the eviction loop. Both follow-up candidates missed control
thresholds and remain experimental.

Two later studies tested skipping L1 restore work. [Length pruning and
perfect matches](runs/m6-07/results.md) each missed a short-miss control.
[Skipping only after a better match](runs/m6-08/results.md) measured
1.78× on branched prompts and 4.85× on repeated prompts. Three short
misses remained inconclusive. Keep these changes separate from eviction.

The [192-token follow-up](runs/m6-09/results.md) passed all 18 local
comparisons and six calibration checks. With saved window blocks and the
16 GiB limit, the median speedup was 1.074× for 23 branched snapshots
and 1.300× for 45 mixed-length snapshots after eviction.

The [submitted selector and full snapshot layout](runs/m6-11/results.md)
measured 1.076× on the primary and 2.012× on repeated prompts. The first
trial failed two short-miss calibrations. A separate comparison balanced
arm order within each process and passed all controls.

The [cross-rank routing study](runs/m6-14/results.md) found two ways in
which eviction can leave inaccurate ownership hints. Tracking rank-local
slot numbers eliminated all 4,367 disagreements in a synthetic stress trace
and passed 13 timing controls.

[Lazy owner lookup](runs/m6-15/results.md) avoided hashing the rest of
a long prompt when only the first block matched. The [writer interval
study](runs/m6-16/results.md) found adverse median latency for one deep
reader at two fixed update periods. Keep the candidate experimental.

With [independently scheduled writes](runs/m6-17/results.md) and four
readers split evenly across five prefix depths, lazy hashing reduced
p95 write response from 114.40 to 71.73 µs. Two one-reader burst trials
roughly doubled p95. [Lock tracing](runs/m6-18/results.md) found that
reader holds overlapped most long-write service time. [CPU load and
placement](runs/m6-19/results.md) showed losses concentrated in the
first run. [Same-code controls](runs/m6-20/results.md) reproduced severe
slowdowns against identical code. Report startup and sustained latency
separately. The original outliers remain unattributed.

[Shortening the read lock](runs/m6-21/results.md) with an immutable
snapshot reduced sustained writer p95 from 36.21 to 2.29 µs in the
one-reader mixed-depth case with two competing tasks. [Miss and short
prompt controls](runs/m6-22/results.md) ruled out both snapshot variants
as general defaults. With four short miss readers, p95 rose from 1.42
to 22.06 µs. A guard reduced it to 1.65 µs.

[Hashing outside the guard](runs/m6-23/results.md) retained the fast
first-block miss but lost reader throughput on every hit workload.
[Using one immutable hash chain](runs/m6-24/results.md) reduced sustained
writer p95 from 91.21 to 38.56 µs for long mixed-depth hits. Reader
throughput still fell 19.8% there, so retain lazy hashing as the owner
lookup reference.

[Isolated reader costs](runs/m6-25/results.md) showed that an extra
lock release and acquisition added 230 ns per short lookup with four
readers and a writer. [Additional final comparisons](runs/m6-26/results.md)
did not explain the single-reader mixed-depth gap. [Paired hash
iteration](runs/m6-27/results.md) recovered mixed-depth throughput at
fixed synchronization, but lost 46.8% on 64-token matches. Keep the
candidate experimental.

[Checking block two under the guard](runs/m6-28/results.md) doubled
reader throughput on 64-token matches versus the previous chain.
Mixed-depth writer p95 fell from 92.27 to 40.36 µs versus lazy hashing.
Sparse reads lost 7.2% versus lazy, failing the 95% floor. Keep the
change experimental pending a sweep of table size and match depth.

[Crossing occupancy and depth](runs/m6-29/results.md) reproduced the
sparse mixed loss at 7.0%. The 512-token matches account for most of it.
Against lazy, mixed throughput reached parity near eight entries per rank
and gained 4.8% at 64. Against the previous chain, the extra locked
block still slowed full matches at every occupancy tested.

[Specializing the first two comparisons](runs/m6-30/results.md)
gained 12.5% in mixed reader throughput over the previous chain at
64 entries per rank. The primary sparse full-match gain was inconclusive
at 2.1% [−0.5%, +5.2%]. Two reader and two writer controls failed
against lazy hashing.

[Eight inline hashes](runs/m6-31/results.md) removed the lookup
allocation through 576 tokens. Sparse early reads gained 22.0% over
the fixed chain, but full matches lost 26.5%. [Retaining the push
loop](runs/m6-32/results.md) recovered long-prompt performance and
still lost 26.1% on sparse full matches. Reject both inline variants.

[Allocating only for a third block](runs/m6-33/results.md) gained
15.9% over fixed on sparse 64-token matches while retaining 98.7% on
sparse 512-token matches. Three reader controls against lazy and two
writer comparisons failed. Test handling exactly three blocks locally.

[The third scalar](runs/m6-34/results.md) gained 35.3% over deferred
on the sparse 193-token mismatch and more than doubled four-reader
throughput on the matching probes. Four-reader writer p95 rose and
the single-reader mismatch still lagged lazy hashing by 7.9%.

[Slower scheduled writes](runs/m6-35/results.md) showed that most
of the 3.20× long mixed throughput relative to the eager query came
from lazy hashing. At 193 tokens burst writer p95 rose. [Moving all
three hashes before the guard](runs/m6-36/results.md) helped writer
latency on full matches but cost 75% of sparse miss throughput.

[Skipping later slots](runs/m6-37/results.md) once a rank reached its
maximum improved reads when matches came early. The gain disappeared
when matches came last. [Just the upper bound in the eager algorithm](runs/m6-38/results.md)
gained 27.9% at 193 tokens with 23 shared slots per rank, but lost
8.4% at 65 tokens under bursts.

[Reusing the first hash](runs/m6-39/results.md) improved one-block
burst throughput by 36.3% over eager at 5,000 scheduled pairs/s.
Miss writer p95 rose 10.5–11.1%. Keep this candidate experimental.

[Preserving the original miss probe](runs/m6-40/results.md) restored
steady writer p95 to 0.750 µs on first-block misses. [Mixed hits and
misses](runs/m6-41/results.md) gained 15.7% at four readers on the
65-token primary case. The steady 193-token gain was only 1.0% with
an ordered range spanning parity. The [admission study](runs/m6-42/results.md) found
12.6% less routing time on the balanced 65-token primary input. With
classification and paged KV allocation included the gain was 6.8%.
At 8,192 tokens it was 2.0%. The rank bound alone regressed 6.6% on
last-slot routing. See the [dataset assessment](runs/m6-42/datasets.md).

[Retaining the paged allocator under churn](runs/m6-43/results.md)
preserved the 6.8% short-prompt admission saving. At half turnover,
warm upstream admission used 13.6% more CPU time than fresh and found
75% of eligible pages compared with 37.5%. GPU prefill savings remain
unmeasured.

[Reusing the KV key iterator](runs/m6-44/results.md) saved 27.0% of
warm admission time at 8,192 tokens and 16.5% at 65 tokens under half
turnover. The patch preserved eager rank lookup. Overlapping job
lifetimes and a live server remain untested.

## Final comparison

Check the lengths first. If all lengths agree, no strict ancestor exists.
Otherwise sort scratch slot IDs by length, prove a common token prefix
when the salts permit it, and search for the longest exact match first.
Check the full positioned image history. Do not change the stored slot order.
For varied lengths it retains the original scan below eight or above 64 entries.

Each cell is based on ten pairs of 1,000-mutation traces. A fresh process
runs each arm. The driver includes the first fill, all eviction decisions
and swap removals. Token generation, duplicate lookup, the correctness
oracle and teardown are excluded. Ratios are medians of individual paired
ratios, so they can differ from ratios of column medians. Higher is better.
The intervals are per trace, conditional on independent paired observations
with the same distribution. They do not give simultaneous coverage.

| Trace | Scan µs/mutation | Guarded µs/mutation | Paired speed ratio | 2nd to 9th of 10 |
| --- | ---: | ---: | ---: | ---: |
| 64 nested | 570.272 | 66.747 | 8.54× | 8.54–8.60 |
| 8 nested | 18.099 | 7.852 | 2.30× | 2.30–2.31 |
| 32 nested | 207.546 | 33.706 | 6.16× | 6.15–6.16 |
| 64 disjoint | 2.598 | 1.574 | 1.64× | 1.63–1.68 |
| 64 with protected user branches | 374.065 | 66.052 | 5.66× | 5.66–5.67 |
| Early divergence | 2.657 | 1.632 | 1.62× | 1.60–1.67 |
| Late divergence | 2012.445 | 66.019 | 30.48× | 30.46–30.65 |
| Mixed families | 394.446 | 184.934 | 2.13× | 2.13–2.14 |
| Three tenant salts | 506.438 | 65.866 | 7.68× | 7.49–7.70 |
| Short nested | 6.263 | 2.082 | 2.99× | 2.94–3.05 |
| Shared template | 7.672 | 5.489 | 1.39× | 1.38–1.41 |
| Equal lengths, late | 0.727 | 0.315 | 2.31× | 2.30–2.36 |
| Equal lengths, early | 0.728 | 0.315 | 2.33× | 2.24–2.42 |
| Two lengths | 960.774 | 66.449 | 14.46× | 14.45–14.48 |

All 65,960 victim decisions per arm and final slot orders matched.
Across the fourteen cases the largest absolute relative difference between
order medians was 2.75% and between half medians was 2.58%.
The six-pair stability pilot used the same binary and is excluded here.
A temporary patched build passed 73 CPU tests, including the additional
policy regression test. The differential build with the original policy
passed 72. Both omit two upstream timing and scale tests.

See the [protocol](runs/m6-05/protocol.md), [manifest](runs/m6-05/manifest.json),
[summary](runs/m6-05/summary.json), [all 280 process outputs](runs/m6-05/paired.json.gz)
and [patched test log](runs/m6-05/patch-release.txt). To assess deployment
value, first capture representative counts of saves, exact hits and evictions
and the share of request time spent in the selector. The next comparison
should include the engine's full save path and real cache pressure.

## How the design changed

An eager index was fast under sustained eviction but expensive on first fill.
A stateless alternative removed the insertion cost. A later control uncovered
a regression when lengths match. This led to the guard in the final version.

### Sustained turnover

The pinned engine compares snapshot views at eviction to find each snapshot's
longest strictly shorter ancestor. That length affects the eviction score.
The first candidate maintains a 64-bit ancestor mask per snapshot, repairing
both rows and columns when Rust swaps the last entry into a removed slot.
Both arms use the same upstream selector. Every timed process replays 1,000
mutations, starting empty. There are 468 evictions at capacity 64.

| Trace | Scan µs/mutation | Eager µs/mutation | Paired speed ratio | 2nd to 9th of 10 |
| --- | ---: | ---: | ---: | ---: |
| 64 nested | 564.676 | 70.152 | 8.04× | 8.03–8.10 |
| 8 nested | 17.945 | 7.831 | 2.29× | 2.28–2.29 |
| 32 nested | 206.310 | 34.906 | 5.91× | 5.89–5.96 |
| 64 disjoint | 2.493 | 0.448 | 5.54× | 5.46–5.73 |
| 64 with protected user branches | 371.373 | 70.201 | 5.28× | 5.22–5.31 |

The primary and four control thresholds passed. All 23,840 victim decisions
per arm and final slot orders matched across ten pairs. At capacity 64, the
requested peak vector payload went from 10,752 to 11,264 bytes. The number
of vector allocations counted from the source fell from 1,405 to 938.
These estimates exclude allocator overhead, fixtures and output buffers.
The largest logical snapshot charge was 2,280,639,284 bytes, below 16 GiB.
The harness allocates token vectors and models KV charges. It does not allocate
the corresponding KV data.

See [m6-01 protocol](runs/m6-01/protocol.md), [manifest](runs/m6-01/manifest.json),
[summary](runs/m6-01/summary.json) and [raw processes](runs/m6-01/paired.json.gz).
Three pilot runs are archived separately. The intervals are conditional on
independent paired ratios with the same distribution. Scheduling and CPU
frequency were OS-controlled.

### Why the first win does not justify eager indexing

A second run includes a lookup for an exact match on every save. The inputs
have distinct lengths so these lookups miss cheaply. Each lifecycle starts
with a fill of 64, then replaces the specified number of entries. The third
arm sorts scratch slots by length on eviction and stops at the longest exact
match. There is no change to physical slot order.

| Family | Replacements | Pinned scan µs | Eager µs | Longest first µs |
| --- | ---: | ---: | ---: | ---: |
| Nested | 0 | 0.584 | 4,301.719 | 0.625 |
| Nested | 1 | 502.104 | 4,385.626 | 145.980 |
| Nested | 4 | 1,962.624 | 4,790.750 | 558.417 |
| Nested | 16 | 7,715.937 | 6,421.000 | 2,184.563 |
| Nested | 64 | 31,605.750 | 13,040.521 | 8,835.917 |
| Disjoint | 64 | 309.292 | 63.698 | 189.562 |
| Eight branches | 16 | 27,111.333 | 4,998.584 | 12,390.145 |
| Late divergence | 16 | 69,180.688 | 6,323.834 | 69,042.563 |

These are medians per **whole lifecycle**, with all six arm orderings and 144
fresh processes. This exploratory comparison bounds the observed nested
crossover between four and sixteen replacements. It cannot locate a universal
threshold. At zero replacements the scan and longest-first paths each do
less than a microsecond of work. Avoid interpreting their small difference.
When long prompts diverge near the end, searching longest first alone still
requires repeatedly reading the common text.

See [m6-02 protocol](runs/m6-02/protocol.md), [manifest](runs/m6-02/manifest.json),
[summary](runs/m6-02/summary.json) and [raw processes](runs/m6-02/raw.json.gz).

### Stateless comparison

The [local patch](runs/m6-03/prefix-policy.patch) changes one function in
[`prefix_policy.rs`](https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell/blob/d6837b65612825eb0b8615a3a13c9281be8810d4/crates/ds-engine/src/prefix_policy.rs#L146).
It keeps slot order and the eviction selector intact. No additional work runs
on a save without eviction. On eviction it sorts a scratch array of slot IDs,
proves the common token prefix across snapshots of the same salt and checks
the remaining suffixes longest first. Positioned image identities are always
compared from the beginning. Mixed salts disable the shared-token shortcut.
The array takes 512 bytes on arm64. The original scan handles counts below
eight and above 64.

A first version skipped only full blocks of 256 tokens. All six early-divergence
tuning ratios fell below 1.0. The revised version locates the first difference
inside the mismatching block, so the first token it tests can rule out a
candidate. The [protocol](runs/m6-03/protocol.md) gives the complete workload
definitions and decision rules. These results use the same timed boundary
as m6-01. The two comparisons each have their own contemporaneous baseline.

| Trace | Scan µs/mutation | Stateless µs/mutation | Paired speed ratio | 2nd to 9th of 10 |
| --- | ---: | ---: | ---: | ---: |
| 64 nested | 570.645 | 66.862 | 8.53× | 8.44–8.56 |
| 8 nested | 18.543 | 8.345 | 2.22× | 2.20–2.23 |
| 32 nested | 208.191 | 34.145 | 6.10× | 6.08–6.11 |
| 64 disjoint | 2.608 | 1.594 | 1.64× | 1.63–1.66 |
| 64 with protected user branches | 374.974 | 66.711 | 5.62× | 5.61–5.63 |
| Early divergence | 2.684 | 1.653 | 1.63× | 1.62–1.65 |
| Late divergence | 2012.988 | 66.215 | 30.41× | 29.98–30.44 |
| Mixed families | 395.652 | 185.046 | 2.14× | 2.13–2.14 |
| Three tenant salts | 506.634 | 66.102 | 7.67× | 7.66–7.67 |
| Short nested | 6.175 | 2.027 | 3.03× | 3.02–3.07 |
| Shared template | 7.621 | 5.408 | 1.41× | 1.40–1.42 |

See [m6-03 manifest](runs/m6-03/manifest.json), [summary](runs/m6-03/summary.json)
and [raw processes](runs/m6-03/paired.json.gz). The generator applied the patch
to a temporary copy of the exact source file and checked that the result
matched the measured function. Both the [original](runs/m6-03/rust-release.txt)
and [patched](runs/m6-03/patch-release.txt) isolated CPU suites passed 72 tests.
Two upstream timing and scale tests were filtered in each. The full engine,
GPU code and physical cache operations remain untested.

### A missing control changed the recommendation

The stateless candidate above passed all ten controls, including shared
templates, and matched 51,920 eviction decisions per arm. The difference
between orders on the shared template was 0.2% in confirmation. Every
insertion within each trace had a unique length.

When all lengths match, the answer for every slot must be zero. Finding
a common prefix first can needlessly read all the snapshot tokens.
The next version checks lengths before touching tokens. The lifecycle
comparison below times filling and replacing entries, including the
exact duplicate lookup on each save. The elapsed times are medians over
six permutations of the three implementations.

| Lifecycle | Pinned scan µs | Unguarded µs | Guarded µs |
| --- | ---: | ---: | ---: |
| Fill only | 0.645 | 0.605 | 0.615 |
| One nested replacement | 493.312 | 142.000 | 142.334 |
| 64 nested replacements | 32,067.708 | 9,065.376 | 9,065.062 |
| 64 equal lengths, diverge early | 128.771 | 115.895 | 72.230 |
| 64 equal lengths, diverge late | 13,182.813 | 21,997.916 | 13,149.062 |
| 64 replacements, two lengths | 147,711.188 | 15,599.980 | 15,588.584 |

**Reject the unguarded patch.** Late divergence with equal lengths made
it about 67% slower than the original. The guard removed this penalty.
The exact-lookup cost remains in every arm. This exploratory result
motivated a fresh confirmation. See the [m6-04 protocol](runs/m6-04/protocol.md),
[manifest](runs/m6-04/manifest.json), [all eleven cases](runs/m6-04/summary.json)
and [raw samples](runs/m6-04/raw.json.gz).

## Recheck locally

From the repository root with Python 3.11 or newer, verify the recorded
checksums and recompute the comparisons without Rust, network or credentials.

```sh
python3 -m scripts.verify_blk015 experiments/BLK-015/runs/m6-01
python3 -m scripts.turnover --verify experiments/BLK-015/runs/m6-02
python3 -m scripts.verify_blk015 experiments/BLK-015/runs/m6-03
python3 -m scripts.turnover --verify experiments/BLK-015/runs/m6-04
python3 -m scripts.verify_blk015 experiments/BLK-015/runs/m6-05
python3 -m scripts.lookup --verify experiments/BLK-015/runs/m6-06
python3 -m scripts.lookup --verify experiments/BLK-015/runs/m6-07
python3 -m scripts.lookup --verify experiments/BLK-015/runs/m6-08
python3 -m scripts.occupancy --verify experiments/BLK-015/runs/m6-09
```

For fresh timings use the source commits and commands in each manifest
from a clean worktree. The [CPU harness](../../benchmarks/cpu/README.md)
explains the prerequisites. The original plan remains the reviewed design
snapshot. The run manifests hold the outcomes. Prior searches used the
committed local Git index, which covers only indexed evidence available in
that checkout. These runs consumed zero GPU-hours and €0 in cloud services.
