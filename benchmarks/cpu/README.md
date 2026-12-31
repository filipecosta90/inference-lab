# CPU checks for the pinned Rust engine

Use Python 3.11+, Git and stable Rust with edition 2024 and let-chain support.
The checkout must contain the engine commit from `sources.lock.json`. To fetch
only that revision into a new directory, run these commands from the lab root.

```sh
git init .cache/upstream
git -C .cache/upstream fetch --depth 1 https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell.git d6837b65612825eb0b8615a3a13c9281be8810d4
git -C .cache/upstream checkout --detach FETCH_HEAD
```

With an existing checkout, skip the fetch. Use `--upstream PATH` for another
location. Cargo can fetch the locked `anyhow` dependency on the first run.

```sh
python3 -m scripts.cpu_checks
python3 -m scripts.cpu_checks --offline --release
```

The [runner](../../scripts/cpu_checks.py) reads Git blobs at the audited revision,
ignoring working-tree edits. It builds a temporary Rust crate and deletes it
after testing. A new pin requires review of all source ranges. Running Cargo
directly in this directory skips the required source assembly.

The suite includes upstream CPU tests and lab checks. Two upstream
performance or scale tests are filtered out. No external model checker runs.
The suite exercises the original CPU modules for prefix policy, image identity,
KV blocks, CacheSlide, speculative decoding and suffix drafting. The frontend
image type and model constants come from the same commit.

## Reading the results

Tests named `baseline_*` pass **when they reproduce the specified failure**.
These checks isolate host behavior. They cannot establish production reachability,
GPU stream safety or end-to-end speed.

| Case | Pinned code and test boundary | Candidate checked locally |
| --- | --- | --- |
| BLK-007 | [Copy-on-write wrapper](https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell/blob/d6837b65612825eb0b8615a3a13c9281be8810d4/crates/ds-engine/src/model/paged_kv.rs#L436) on the real CPU page core. A fake enqueue rejects either copy, yet the wrapper publishes the page and reports readiness. | Stage one shared tail under exclusive fixture ownership. Keep the old mapping through drain, distinguish exhaustion from errors and check bytes, retry and reclamation. |
| Snapshot save | [Page retain loop](https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell/blob/d6837b65612825eb0b8615a3a13c9281be8810d4/crates/ds-engine/src/model/paged_kv.rs#L231) retains the first mapped page before returning an error on the next unmapped page. Releasing the slot leaves one unowned reference. | Preflight the complete span before retaining. Inject a hole in each of four positions and retry successfully. |
| BLK-015 | [Full ancestor recomputation](https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell/blob/d6837b65612825eb0b8615a3a13c9281be8810d4/crates/ds-engine/src/prefix_policy.rs#L146) and original victim selection. | Maintain an ancestor bit mask per snapshot. Compare longest ancestor lengths and victims after 1,000 mutations each at 8, 32 and 64 entries with 32,768 shared tokens and after 2,000 mixed mutations. Check empty sets, ties and protected branches separately. |

The pinned copy wrapper gets status codes only. The candidate simulates byte copies in
host buffers. The eviction fixture checks the 16 GiB logical cap for text with
no extra window blocks or MTP. It does not allocate the corresponding KV data.

These are CPU regression fixtures. The reviewed plans remain open. Formal
measurements need a successful shared-history search and independent trial
manifests. The wall time printed by the unit-test runner has no speedup meaning.

## MXFP4 scalar checks for HOP-003 and HOP-005

[Precision tests](src/precision.rs) compile the original
[portable scalar functions](https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell/blob/d6837b65612825eb0b8615a3a13c9281be8810d4/crates/ds-engine/src/model/cpu_mxfp4.rs#L55).
The independent [Python decoder](../../scripts/mxfp4_reference.py) generates
4,096 binary32 references from exact binary64 products, using nearest-even
rounding, subnormals, no saturation and the upstream byte-255 zero convention.
Test all 256 packed bytes across a scale boundary. Keep the low nibble at even K.
The integer lookup table loses the sign of E2M1 negative zero. Twelve valid
nibble and scale combinations overflow binary32. The guard checks both nibbles
and rejects byte 255 and any nonfinite materialized weight.

The single-token path accumulates doubled integer weights times activations with
FP32 fused multiply-add, then applies the half-scale per 32 values. The multi-token
path applies the half-scale first, then accumulates in FP32. These operations
have different intermediate ranges. Each example uses one nonzero weight and
otherwise zero inputs.

| E2M1 value | Scale byte | Activation | Exact dot | Single | Multi |
| --- | --- | --- | --- | --- | --- |
| 4 | 254 | 0.25 | 2^127 | 2^127 | +∞ |
| 4 | 254 | 0 | 0 | 0 | NaN |
| 4 | 1 | 2^126 | 4 | +∞ | 4 |

The last case passes weight preflight and still overflows the single-token
accumulator. Neither path is a universal numerical oracle. These synthetic
fixtures say nothing about the frequency of such inputs in the checkpoint,
AVX-512, native GPU reductions or model quality.

## BLK-015 trace driver

Run `python3 -m scripts.blk015` to validate all five workloads offline without
reading the timing clock. After the initial Cargo dependency fetch, this needs
only the pinned Git objects and local toolchain. Pass `--output .cache/blk015-check`
to retain the identities of every victim and survivor, binary digest and checksums
in a new directory.

Each [Rust trace](src/eviction/trace.rs) starts empty. A mutation inserts one
snapshot or evicts one victim by swap removal at capacity. The 1,000 mutations
include initial fill. The primary case uses 64 snapshots sharing 32,768 tokens.
The four protected controls use nested prefixes at 8 and 32 entries, disjoint
first tokens at 64 and a protected user branch every fourth insertion at 64.
The deterministic length increment is twice `(17 * insertion_id) mod 541`.
Insertion IDs double as unique logical last-use times. Both arms call the pinned
victim selector. Only the baseline recomputes ancestors at eviction.

The verifier compares all ancestor masks, lengths and victim choices after
each mutation. It also compares full eviction and final slot order for both
uninstrumented loops. Peak logical snapshot charge is checked against 16 GiB.
Reported vector allocation counts and peak metadata bytes are source-level
estimates of requested payloads, excluding allocator overhead, token storage
and trace buffers. They are separate from physical resident memory.

The [driver](../../scripts/blk015.py) also supports `--mode pilot` and
`--mode paired` runs with a new private `--output` directory. They require a
successful shared project search and a clean source tree. Review prior evidence
and freeze the environment and trial manifest before collecting measurements.
The two-pair pilot exercises both orders. Review stability and order effects
before the ten-pair comparison. Use the [shared rules](../../docs/experiment-protocol.md#controls-and-timing)
for interpretation. The driver reports intervals and leaves promotion undecided.

One fresh process runs each arm. The measured interval starts after token fixture
generation and includes index allocation, all mutations, eviction decisions and
victim logging. Verification, final survivor serialization and final teardown
are outside timing. Durations use whole-trace nanoseconds. Divide by 1,000
mutations and 1,000 ns/µs for µs per mutation. Every process must reproduce the
verified identities. Preserve incomplete runs. Search results in measured output
may be private and require review before publication.

## BLK-015 follow-ups

Read [the evidence and limitations](../../experiments/BLK-015/results.md) first.
Use new output directories. With cached upstream and Cargo objects, these
commands run an untimed check, regenerate a patch and exercise it against
the pinned Rust policy in a temporary tree.

```sh
python3 -m scripts.turnover --lengths --output .cache/turnover-check
python3 -m scripts.blk015 --variant guarded --output .cache/guarded-check
python3 -m scripts.prefix_patch --test --with-tests --output .cache/prefix-policy.patch
```

The [turnover driver](../../scripts/turnover.py) measures a fill plus a specified
number of replacements. The default compares the pinned scan, eager masks and
a longest-first search. With `--lengths` it compares the pinned scan and both
stateless variants. The [guarded variant](src/eviction/common.rs)
changes the ancestor function only and retains the original slot order.
It returns zeros for uniform lengths. Otherwise it proves a common token prefix before comparing the remaining suffixes
and all positioned image histories. The Rust tests include equality at
block boundaries, near misses, duplicate lengths, different salts,
empty inputs and oversized calls. The patch test replaces the policy in
a temporary CPU build. Run `scripts.cpu_checks` on the original as well
to preserve the independent differential oracle.

The paired driver defaults to the original eager comparison. Use `--variant
shared` for the unguarded algorithm or `--variant guarded` for all fourteen
cases with the final candidate. The six-pair `--mode stability` pilot keeps
its output separate from the ten-pair `--mode paired` confirmation.
For measured trials follow the respective checked-in protocol and manifest.
The CPU comparison does not compile CUDA or exercise live request handling.

## L1 restore selection

The [restore comparisons](../../experiments/BLK-015/runs/m6-08/results.md)
use the pinned restore loop. To verify the stored evidence, including
unsuccessful controls, run the following from the lab root.

```sh
python3 -m scripts.lookup --verify experiments/BLK-015/runs/m6-07
python3 -m scripts.lookup --verify experiments/BLK-015/runs/m6-08
```

A successful replay means the archived numbers match. The verifier prints
the failed performance gates separately. For local CPU correctness tests,
cache the locked Cargo dependencies and both upstream commits in
`.cache/upstream`. The patch target is
`5bbc02b665ede77d5773009c64afaeedd4565dff`.

```sh
python3 -m scripts.cpu_checks --offline --release
python3 -m scripts.check_restore_patches
```

The first command tests the original 256-token ring. The second regenerates
all three diffs, applies each to a temporary copy of the target files,
checks the selector bodies against the harness and runs the isolated Rust
tests with the 192-token ring and patched length helper. Neither builds the
CUDA engine. For new measurements, follow the frozen commit and commands
in each run manifest. The `--prune` and `--winner` drivers require the
configured history search even for an untimed check.

The [192-token ring trial](../../experiments/BLK-015/runs/m6-09/results.md)
charges saved blocks and replays eviction under both occupancy limits.
The first command verifies the archive offline with Python. The second
builds the untimed fixtures with cached Cargo dependencies and both Git
revisions available locally. Use a fresh output directory.

```sh
python3 -m scripts.occupancy --verify experiments/BLK-015/runs/m6-09
python3 -m scripts.occupancy --output .cache/occupancy-check
```

For timings follow the run manifest in a clean checkout. The driver
calibrates the short misses against the original selector before measuring
the candidate. Each process runs one pair of interleaved arms.
