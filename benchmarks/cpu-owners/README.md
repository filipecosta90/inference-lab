# BLK-015 | Rank ownership index

[Results](../../experiments/BLK-015/runs/m6-14/results.md) and [source extraction](../../scripts/owner_index.py).
Use Python 3.11+ from the lab root to check all manifest digests, the
two counterexamples, trace counts, timing orders and recalculated summaries.
Earlier failures are expected.

```sh
python3 -m scripts.owner_index --verify experiments/BLK-015/runs/m6-12
python3 -m scripts.owner_index --verify experiments/BLK-015/runs/m6-13
python3 -m scripts.owner_index --verify experiments/BLK-015/runs/m6-14
```

For a fresh run, use a clean lab checkout and the designated memory
backend. Cache the pinned engine and Rust dependencies first.

```sh
git clone --no-checkout https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell.git .cache/upstream
cargo fetch --locked --manifest-path benchmarks/cpu-owners/Cargo.toml
python3 -m scripts.owner_index --output .cache/owner-check
```

Use a new directory each time. If the engine checkout already exists, fetch
the revision in the manifest instead of cloning again. For measured trials,
check out each run's recorded lab commit and follow its reproduction commands.
The runner applies the candidate patch to an isolated copy, extracts both
index implementations and two Rust regressions, and builds offline in a
temporary crate. Neither the engine checkout nor its model files are modified.

## Lazy hashing and lock contention

Read the [query study](../../experiments/BLK-015/runs/m6-15/results.md),
[writer interval study](../../experiments/BLK-015/runs/m6-16/results.md)
and [independently scheduled writes](../../experiments/BLK-015/runs/m6-17/results.md).
Recompute all serial and contention summaries from the lab root.

```sh
python3 -m scripts.lazy_owners --verify experiments/BLK-015/runs/m6-15
python3 -m scripts.lazy_owners --verify experiments/BLK-015/runs/m6-16
python3 -m scripts.scheduled_owners --verify experiments/BLK-015/runs/m6-17
```

For fresh CPU tests follow the manifest in each directory. The driver
checks that the slot-corrected index matches the PR commit, applies the
lazy patch in a temporary crate and uses the locked dependencies.
The lazy_owners default mode runs correctness checks. Use the original measurement
commit for each timed run, since the second run also measures sleep times.

## Single-reader burst diagnostics

Use [lock traces](../../experiments/BLK-015/runs/m6-18/results.md) for
wait attribution, [placement samples](../../experiments/BLK-015/runs/m6-19/results.md)
for CPU load sensitivity and [same-code controls](../../experiments/BLK-015/runs/m6-20/results.md)
for first-position bias. Each command verifies archived data offline.
Fresh CPU endpoint sampling requires macOS and the driver records only
CPU labels from the device tree. The load controls start up to two local
workers, each with a five-second expiry. Use the measured commit and
commands in each manifest for fresh timings.

```sh
python3 -m scripts.burst_owners --verify experiments/BLK-015/runs/m6-18
python3 -m scripts.placement_owners --verify experiments/BLK-015/runs/m6-19
python3 -m scripts.order_owners --verify experiments/BLK-015/runs/m6-20
```

## Continuous windows and snapshot controls

The [sustained study](../../experiments/BLK-015/runs/m6-21/results.md)
compares eager, lazy and immutable views. The [stress study](../../experiments/BLK-015/runs/m6-22/results.md)
adds a guarded variant and retains the adverse miss results. For an
offline replay, run the commands below. For fresh timings follow the
manifest. The driver applies snapshot.patch after lazy.patch and adds
guarded-snapshot.patch for the stress test in a temporary crate.
The two harness patches change only the lab runner.

```sh
python3 -m scripts.sustained_owners --verify experiments/BLK-015/runs/m6-21
python3 -m scripts.stress_owners --verify experiments/BLK-015/runs/m6-22
```

## Hashing outside the read guard

The [two-pass and batched comparison](../../experiments/BLK-015/runs/m6-23/results.md)
and [immutable chain comparison](../../experiments/BLK-015/runs/m6-24/results.md)
use the same 13 cases and six orders. The driver applies each candidate
independently to lazy.patch in a temporary crate. Forced interleaving
callbacks are compiled only in tests. Fresh runs use up to two local
load workers in the loaded case. Use the manifest in each directory
for measured revisions or replay archived results offline.

```sh
python3 -m scripts.outside_owners --verify experiments/BLK-015/runs/m6-23
python3 -m scripts.chain_owners --verify experiments/BLK-015/runs/m6-24
```

## Separating synchronization, search and hashing costs

The [factorial probe](../../experiments/BLK-015/runs/m6-25/results.md)
pins a permanent guide for controlled measurements. The [depth control](../../experiments/BLK-015/runs/m6-26/results.md)
uses the same binary. Never use the fixture assumption for a mutable
serving index. The [loop comparison](../../experiments/BLK-015/runs/m6-27/results.md)
uses the live chain algorithm with independent indexed and paired-slice
patches. For archived data, run these checks without a compiler or GPU.

```sh
python3 -m scripts.owner_costs --verify experiments/BLK-015/runs/m6-25
python3 -m scripts.owner_prefix_costs --verify experiments/BLK-015/runs/m6-26
python3 -m scripts.owner_hash_loop --verify experiments/BLK-015/runs/m6-27
```

[Checking block two under the initial guard](../../experiments/BLK-015/runs/m6-28/results.md)
compares lazy hashing with two paired-slice chains. Apply zipped.patch
and second.patch independently over lazy.patch. Test-only counters check
guard releases for strict block boundaries and divergent entries.

```sh
python3 -m scripts.owner_second_block --verify experiments/BLK-015/runs/m6-28
```

[Occupancy and depth sweep](../../experiments/BLK-015/runs/m6-29/results.md)
reuses the same binary for seven table sizes and isolates the 64-token
and 512-token matches in the prior 513-token mixed case. The results
include commands for reproducing the paired nanosecond differences.

```sh
python3 -m scripts.owner_occupancy --verify experiments/BLK-015/runs/m6-29
```

[Fixed first-two-block comparisons](../../experiments/BLK-015/runs/m6-30/results.md)
test fixed.patch and second.patch applied independently over lazy.patch.
The 36 cases combine the occupancy sweep with additional miss, long-prompt,
multi-reader and writer controls.

```sh
python3 -m scripts.owner_fixed --verify experiments/BLK-015/runs/m6-30
```

[Inline slice storage](../../experiments/BLK-015/runs/m6-31/results.md)
and [a local push buffer](../../experiments/BLK-015/runs/m6-32/results.md)
compare two eight-hash implementations to the fixed comparison chain.
The allocation counter runs only in the temporary crate's test build.

```sh
python3 -m scripts.owner_inline --verify experiments/BLK-015/runs/m6-31
python3 -m scripts.owner_pushed --verify experiments/BLK-015/runs/m6-32
```

[Deferred allocation](../../experiments/BLK-015/runs/m6-33/results.md)
keeps two scalar hashes before allocating a vector on the first extension.
The test-only counter checks misses, short entries and repeated handoffs.

```sh
python3 -m scripts.owner_deferred --verify experiments/BLK-015/runs/m6-33
```

[Exactly three complete strict blocks](../../experiments/BLK-015/runs/m6-34/results.md)
use a third scalar only on eligible hits. The [paced campaign](../../experiments/BLK-015/runs/m6-35/protocol.md)
adds the eager reference and repeats identical code for calibration.
An interrupted campaign can use the same output directory with
`--resume` after the source and build receipts match.

```sh
python3 -m scripts.owner_triple --verify experiments/BLK-015/runs/m6-34
```

### Calibrated ownership comparisons

The first three studies build on lazy hashing. The last two apply
small changes directly to the pinned eager implementation. The
[rank bound](bound.patch) skips later slots only after an exact strict
maximum on that rank. [First hash reuse](first.patch) handles lengths
65 through 128 with a direct scan. Apply both patches to reproduce
the final candidate. All generated Rust modules live in a temporary
crate. See each manifest for exact source revisions and build inputs.

| Study | Results | Replay command |
|---|---|---|
| Paced writes | [m6-35](../../experiments/BLK-015/runs/m6-35/results.md) | `python3 -m scripts.owner_pulse --verify experiments/BLK-015/runs/m6-35` |
| Precompute hashes | [m6-36](../../experiments/BLK-015/runs/m6-36/results.md) | `python3 -m scripts.owner_before --verify experiments/BLK-015/runs/m6-36` |
| Vary slot order | [m6-37](../../experiments/BLK-015/runs/m6-37/results.md) | `python3 -m scripts.owner_rank --verify experiments/BLK-015/runs/m6-37` |
| Eager rank bound | [m6-38](../../experiments/BLK-015/runs/m6-38/results.md) | `python3 -m scripts.owner_bound --verify experiments/BLK-015/runs/m6-38` |
| First hash reuse | [m6-39](../../experiments/BLK-015/runs/m6-39/results.md) | `python3 -m scripts.owner_first --verify experiments/BLK-015/runs/m6-39` |

[Guarded reuse](../../experiments/BLK-015/runs/m6-40/results.md) uses
[bound.patch](bound.patch) plus [after-probe.patch](after-probe.patch)
on the pinned eager implementation. It moves the one-block scan after
the original early return for misses. [Mixed requests](../../experiments/BLK-015/runs/m6-41/results.md)
exercise that candidate with one, four or eight readers. The
[admission plan](../../experiments/BLK-015/admission.md) includes the
second upstream pin for the compatibility check.

```sh
python3 -m scripts.owner_probe --verify experiments/BLK-015/runs/m6-40
python3 -m scripts.owner_blend --verify experiments/BLK-015/runs/m6-41
```
