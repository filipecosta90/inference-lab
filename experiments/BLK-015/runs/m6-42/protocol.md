# BLK-015 | Multi-rank scheduler admission on CPU

Following the [admission plan](../../admission.md), test whether guarded
one-block reuse plus the per-rank bound reduces routing time by at least
5% on short mixed prompts. Test whether the gain survives the extra
work of admitting the request. The [builder](../../../../scripts/admission.py)
reads only the pinned Git blobs. Reuse the Wafer and CPU evidence
guides in sources.lock.json. Use integer state and exact comparisons.

## Boundary

Compile the [scheduler](https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell/blob/c405fdab9cf131c1b3ef79232086cc304656bf55/crates/ds-engine/src/scheduler.rs#L5377-L5673)
at c405fdab9cf131c1b3ef79232086cc304656bf55, including its free slot
pool, batch hash, classification, per-rank state, affinity, load and KV
checks, rebalancing, slot choice and reservations. Include the original
CPU paged allocator, block keys and intrusive free list. The only owner
changes are [guarded reuse](../../../../benchmarks/cpu-owners/after-probe.patch)
(H), [rank bound](../../../../benchmarks/cpu-owners/bound.patch) (B)
or both (G). E is unchanged. Caller types are reduced to fields the
scheduler reads, using borrowed synthetic jobs, connected senders,
the full-mode output budget and a runner backed by each real index.
Metrics are off. Keep the actual slot and KV results in reduced active
rows. Skip post-selection RNG, masks, draft preparation, model and GPU
work. No active sequence decoding or live server.

* Route measures the ready loop starting just before the first ready
  pop after rank setup. Bypass per-job KV matching and reservation
  costs, retain the original rank filtering, lookup, fallback, slot
  and state updates. End after deferred queue restoration.
* Admit measures from the start of classification, including both
  passes and the same routing block with real paged KV matching,
  allocation and decode reservation. End at the same queue boundary.
  Each batch starts with a fresh allocator and can reuse blocks within
  it. Pool, jobs, resident index and allocator creation and destruction
  are outside both timers. Initial busy slots model routing load only.

## Inputs and verification

[Fixtures](../../../../benchmarks/cpu-admission/fixtures.rs) use 32 jobs,
32 output tokens each, 64 sequence slots, 23 L1 snapshots per rank,
four ranks and one reader except the single-rank control. Primary
balanced has 65 tokens, 16 hits, eight mismatched salts and eight
different prefixes. Shuffle each process with seeds 4200–4223.
Include absent, empty and distinct salt keys. Sweep strict boundaries,
long and partial matches, 256-token owner eligibility, unavailable
and overloaded owners, low KV, final-slot hits, cold and repeated
prefixes and image spans. The 8192 and 8193 cases have 8128 and 8192
eligible tokens respectively. Only the length comes from the
[Mistral dataset](https://huggingface.co/datasets/filipecosta90/mistral-kv-cache-8k-fp8/tree/eab548215684005dc2559c3b6c086b29d4c219b4).
All inputs and frequencies are synthetic.

Before timing every trace, compare all four arms in both boundaries
against the eager decisions and the [independent oracle](../../../../benchmarks/cpu-admission/oracle.rs).
Check all 16 hints, branch, rank and slot, remaining pool, loads, token
counts and affinity entries after every request. Require identical KV
block IDs across arms and exact reservation counts. Require seven
release tests including deferred FIFO order, block invariants and a
transient unrelated writer. Exclude instrumented runs and smoke checks.

## Decision rules

Each of 24 fresh processes covers every case with a different permutation
of E/H/B/G. Another 24 run E/C/D/F through the same eager code. Randomize
case and control order with seed 42. Alternate route/admit order by seed.
Warm up four batches per arm. Use the median time per 32-job batch divided
by 32 over 96 measured batches, or four at lengths 8192 and above.
Keep all raw times. Report median paired ratios, second and 23rd ordered
ratios. Lower is better. G/E is the planned primary comparison on
route/balanced. Require median at most 0.95 and 23rd below one. Check
admit/balanced separately. Reject general adoption if any median exceeds
1.05. Flag duplicate timing ratios outside 0.95–1.05. Report the three
alternatives separately without selecting a new primary endpoint.

Select the lowest median route/balanced ratio among H, B and G for a
follow-up under independently scheduled writes, even if none qualify.
Break ties H, B, G. Repeat E and the selected arm twice per process
through identical code with fresh state. Shuffle all 24 permutations
with seed 420, at each of 1000 and 5000 insert/remove pairs/s, on
balanced and n193. Use one continuous admission reader, 32 untimed
writes then 512 absolute deadlines per arm. Insert and remove a private
128-token entry at rank 3 slot 23 with an unrelated salt. Measure mean
in-boundary ns per request over the entire interval, retaining wall
time and batch count. For writer p95 use nearest rank over the last
384 arrival-to-completion times. Reject any median time ratio above
1.05 or writer p95 above 1.10. Check repeats separately and flag same-code
p95 ratios outside 0.90–1.10. Single CPU host, native scheduler, no clock
pinning, sanitizer, profiler, GPU, paid resources or inference claim.
