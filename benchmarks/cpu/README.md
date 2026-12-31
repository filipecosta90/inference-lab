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
