# KV-cache review and optimization candidates

Status: static review of upstream `d6837b65612825eb0b8615a3a13c9281be8810d4`.
The engine already implements KV caching. Inference Lab has not run or validated
these paths on a GPU. Shared-history lookup is still blocked by configuration.
This extends the original-SM120 [Blackwell plan](blackwell.md), initially under
BLK-004 through BLK-010 and BLK-015, and supplies correctness cases for HOP-005/006/009.
Use the GPU skill and Wafer's attention, KV-cache systems and serving sections.
An independent review using `gpt-6.3-astra`, requested by the user, cross-checked
the implementation and identified the failure-path and promotion findings below.

## Existing implementation, not features to reinvent

| Mechanism | Source-confirmed behavior |
| --- | --- |
| Sliding-window cache | A 256-row ring; [window rows][formats] store 512 FP8 values plus 16 UE8M0 scales (528 bytes) |
| Compressed latent attention cache | Four source pools; main rows use E2M1 with per-16 E4M3 scales (288 bytes); index rows use E2M1 with per-32 UE8M0 scales (68 bytes) |
| Paging and sharing | [256-row physical pages][pages], refcounts, shared immutable pages and copy-on-write of partial tails |
| Prefix reuse | [Prefix snapshots][prefix] restore cache and associated state; reuse is not limited to identical full prompts |
| Cache hierarchy | Device pools, host snapshots and [KvPark persistent storage][kvpark]; runtime configuration, directory access and workload determine which tiers are used |
| Retention and coalescing | [Value-per-byte eviction][policy], protected user branches, cache-salt/image identity and in-flight producer/waiter prefill coalescing already exist |
| Edited-prompt reuse | [CacheSlide][slide] already attempts shifted-suffix reuse; enabled by default with an opt-out and eligibility checks |
| Shared-request work | [Same-batch restores][batch] can reuse window/state via D2D copies; decode grouping by first physical page and shared-page indexer paths already exist |
| Metrics | [Prefix query/hit counters][metrics] already exist and count tokens; request hit rate and per-tier restore latency need separate accounting |

Trust allocations over old comments: `PagedKvSource::alloc` uses `DeviceBuf` for
the physical pools and pinned memory for the page table. Some older comments still
describe Grace-UVA/BF16 layouts. Do not copy their memory-size or bandwidth claims
into a Blackwell/Hopper capacity plan. Pool bytes include quantization scales,
page padding and sharing; snapshots also carry ring/compressor/speculation state.

## Correctness cases to reproduce before optimization

Two source-level hazards deserve focused regression tests; neither has been
reproduced on hardware by this lab:

- [Restore selection][promotion] stores `best_idx` for an L1 snapshot, then a deeper
  tier promotion may evict snapshots using `swap_remove`. Successful promotion
  replaces `best_idx`, but failed promotion can fall through using the old index.
  Recompute the surviving L1 match, or return a cache miss, after mutations on a
  failure path. Test insufficient pages after some evictions, upload failures,
  moved/removed matches, and salt/slot isolation before using the selected state.
- [Copy-on-write][cow] discards both CUDA copy results and returns `true` for the
  ready branch. Propagate copy failure distinctly from pool exhaustion and prevent
  publication/use of an incomplete page. Test failures of each copy and ownership
  cleanup; do not recycle memory while an earlier operation can still use it.

These are correctness prerequisites, not performance results or published upstream
bug reports. Add failure-injection tests against actual engine logic before a fix
is considered reviewable; a simplified model alone cannot certify the GPU path.

## First performance candidate: cost-aware tier promotion

The [restore path][promotion] asks for at least 256 additional reusable tokens over
an existing L1 match before considering a deeper tier. It can upload the parked
snapshot's complete compressed-page payload even for a shorter partial match.
The existing logged `load_ms` timer starts after `load_best_prefix`, which may
already have read the full disk payload. That log is not total storage-hit latency.

First instrument lookup through usable restored state, separating index search,
disk read, allocation/eviction, CPU copy, H2D and replay. Candidate: decide using
expected prefill time saved versus actual tier/bytes/restore cost and eviction
impact, rather than a fixed token advantage alone. Preserve the current threshold
as baseline. Partial-payload reads/uploads are a later candidate: snapshots need
ring/compressor state as well as compressed rows, so prefix truncation is not just
shortening a memcpy.

Falsifier: the cost model fails on held-out requests or any savings are outweighed
by cache churn, lookup overhead or decode interference. Compare end-to-end TTFT,
TPOT and deadline-constrained goodput under fixed GPU/host/storage budgets.

## Second performance candidate: pipeline cache export/restore

The [D2H export][export] already coalesces contiguous pages and uses a 16 MiB pinned
staging buffer. It then synchronizes the stream for each chunk before copying that
chunk into host output vectors. [H2D restoration][upload] copies into staging and
waits between chunks before reusing the buffer. This is not a naive page-at-a-time
baseline, so preserve existing coalescing in every comparison.

The [snapshot flush][flush] performs eligible page exports before handing the
payload to the background disk writer. An asynchronous NVMe writer does not make
that preceding export nonblocking. Trace this boundary before changing it.

Candidate: two bounded pinned buffers with completion events, overlapping one
chunk's DMA with the other chunk's CPU copy. Initially preserve synchronous API
completion semantics while pipelining inside the function. Moving all export off
the request path is a separate, more invasive candidate requiring retained source
pages, backpressure and cancellation handling. Do not release pages or overwrite
staging until their consumers complete.

Falsifier: CPU copy and DMA already contribute little exposed time, copy-engine
contention erases the overlap, or additional buffering reduces serving capacity.
Measure complete save/restore latency and request TTFT/TPOT, plus memory and copied
bytes; a faster isolated memcpy is insufficient. Test contiguous and fragmented
physical pages, transfers spanning one/multiple staging chunks, failures and
concurrent inference. Preserve the existing single-buffer implementation as baseline.

## Other candidates, after measurement

1. **CPU prefix-policy overhead.** Each [eviction][eviction] rebuilds metadata and
   [scans snapshot pairs for shorter ancestors][ancestors]. Benchmark at the actual
   64-snapshot cap before proposing an incremental prefix index; long token
   comparisons may matter, but the nested loop alone proves no bottleneck. A
   candidate must preserve victim choice, salt/image identity, branch protection
   and invalidation on insertion/removal. Test traces against the current policy.
2. **Tier-aware retention.** Current eviction already uses marginal tokens saved
   per byte and hit count. Compare that baseline with measured recomputation time
   saved minus tier restore cost per byte, under identical memory budgets. Account
   for prefix sharing and expert-weight residency; do not optimize cache hit rate
   at the expense of decode latency. Validate on held-out request traces.
3. **Attention over compressed pages.** Profile page-table loads, index selection,
   sparse gathers and FP4/FP8 decoding together. Consider locality or load/decode
   scheduling only if counters support it. Hold selected attention positions,
   formats and precision constant; additional quantization is a separate quality
   experiment. Existing format helpers are not a complete attention oracle.

## Reproducible validation matrix before GPU execution

Separate cold/no-reuse runs from GPU-resident hits, host restores and persistent
storage restores. Fix actual tier state explicitly; a server restart does not
necessarily make storage or the OS page cache cold. Use an isolated experiment
cache directory and retain all timings. Never clear a user's existing cache.

Include exact and partial shared prefixes, divergent continuations, concurrent
requests sharing a prefix, edited prompts exercising CacheSlide, different salts
and image identities, eviction pressure and speculative acceptance/rollback.
Cover lengths around 64/128-token prefix boundaries, the 256-row window ring and
256 compressed-row page boundaries; compressed-row positions are not always
original token positions. Check source compression ratios explicitly.

Compare restored state and continuation outputs against fresh computation at the
same model revision, inputs and arithmetic settings. Track page/refcount
conservation, partial-tail copy-on-write, page-table visibility and graph pointer
lifetimes. Restore ring positions, compressor state, Engram history and speculative
state consistently. Require exact bytes for lossless page transport; numerical
tolerances for attention/logits must be declared separately. Existing upstream
tests are reuse candidates, not tests already run by this lab.

Record per-tier lookup/restore/save time, tokens actually skipped, request TTFT,
decode TPOT, queueing/tail latency, eviction/recompute work, bytes copied and peak
GPU/host/pinned/storage memory. Use matched independent process trials and separate
profiling from timing. Freeze workload, thresholds, implementation commits and
reproduction commands in a run manifest before execution. No cache benchmark or
pipeline implementation is added by this review, and no GPU spend is authorized.

[formats]: https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell/blob/d6837b65612825eb0b8615a3a13c9281be8810d4/crates/ds-cuda/csrc/ds_common.cuh#L71
[pages]: https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell/blob/d6837b65612825eb0b8615a3a13c9281be8810d4/crates/ds-engine/src/model/paged_kv.rs#L318
[prefix]: https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell/blob/d6837b65612825eb0b8615a3a13c9281be8810d4/crates/ds-engine/src/model/prefix_cache.rs#L2004
[kvpark]: https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell/blob/d6837b65612825eb0b8615a3a13c9281be8810d4/crates/ds-engine/src/model/kvpark_l3.rs#L831
[policy]: https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell/blob/d6837b65612825eb0b8615a3a13c9281be8810d4/crates/ds-engine/src/prefix_policy.rs#L1
[slide]: https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell/blob/d6837b65612825eb0b8615a3a13c9281be8810d4/crates/ds-engine/src/model/cacheslide.rs#L61
[metrics]: https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell/blob/d6837b65612825eb0b8615a3a13c9281be8810d4/crates/ds-engine/src/metrics.rs#L1178
[export]: https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell/blob/d6837b65612825eb0b8615a3a13c9281be8810d4/crates/ds-engine/src/model/paged_kv.rs#L552
[upload]: https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell/blob/d6837b65612825eb0b8615a3a13c9281be8810d4/crates/ds-engine/src/model/paged_kv.rs#L645
[flush]: https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell/blob/d6837b65612825eb0b8615a3a13c9281be8810d4/crates/ds-engine/src/model/prefix_cache.rs#L859
[eviction]: https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell/blob/d6837b65612825eb0b8615a3a13c9281be8810d4/crates/ds-engine/src/model/prefix_cache.rs#L956
[ancestors]: https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell/blob/d6837b65612825eb0b8615a3a13c9281be8810d4/crates/ds-engine/src/prefix_policy.rs#L146
[promotion]: https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell/blob/d6837b65612825eb0b8615a3a13c9281be8810d4/crates/ds-engine/src/model/prefix_cache.rs#L2081
[cow]: https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell/blob/d6837b65612825eb0b8615a3a13c9281be8810d4/crates/ds-engine/src/model/paged_kv.rs#L436
[batch]: https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell/blob/d6837b65612825eb0b8615a3a13c9281be8810d4/crates/ds-engine/src/model/prefix_cache.rs#L2378
