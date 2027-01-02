# BLK-015 | Keep paged KV state across admission batches

[Previous evidence](../m6-42/results.md) showed 6.8% less admission time
on short mixed jobs with a new allocator for every batch. Test whether
the combined patch still saves at least 5% when a fixed-size allocator
survives repeated releases, matches and evictions. Separately measure the
cost or benefit of retaining state for the same algorithm.

## Boundaries and state

Use the [same pinned admission code and CPU limitations](../m6-42/protocol.md).
Time classification through slot assignment, block allocation, decode
reservation and queue restoration. Release each job's prompt pages
through the upstream release_blocks method in admission order after
the timer stops. Record that release interval separately. The sum
covers those two timed sections only. Allocator construction, fixture
generation and model work are excluded. Both fresh and retained arms
release all references. Check the free count. A free block can still
be indexed for reuse.

The allocator lives for the full stream in E (eager) and G (guarded
hash reuse with rank bound), including warmup. C and D repeat E and G
with fresh allocators per batch. Only allocator state persists across
completed batches. Each starts with empty active rows and a new slot
pool and affinity map. Four ranks, one reader, 23 fixed L1 entries
per rank and 32 requests per batch. No decode allocations, live GPU,
precision conversion, server, profiler or pinned CPU frequency.

## Churn and checks

[Generator](../../../../benchmarks/cpu-warm/churn.rs) and
[case matrix](../../../../scripts/warm_admission.py). Sixteen requests
reuse four L1-resident prefixes. The other 16 come from a ring of 64
distinct documents with an isolated salt, including token-identical
prefixes in a different partition. Advance the window by 0, 8 or 16
each batch. Shuffle request order per batch with a seeded generator.
Primary half means 65 tokens and eight replacements. Capacity is 32 ×
(ceil(length/16) + 2) physical pages, or 224 pages at length 65. At this
length compare stable, half, full replacement and 4× capacity at both
turnover rates. Also test half turnover at 128, 193, 513, 8192 and
8193 tokens. The final two lengths are synthetic [boundary probes](../m6-42/datasets.md).

Check each stream before timing. A token-level scheduler oracle checks
all ranks and slot decisions. An independent ordered-set LRU model
tracks physical IDs, prefix identity, reference counts and eviction.
For these inputs a document's first token plus salt uniquely identifies
its complete token sequence except for a private incomplete tail.
Require exact agreement on every assigned ID, full free-list order,
allocator invariants, indexed counts, match and miss counters, and
the E/G scheduling and block traces. Distinguish zero-reference hits
carried over from earlier batches from within-batch sharing. Count
evicted indexed pages from the validated model. In fixed timings also
check per-batch hit, miss and indexed counts. In concurrent timings
record aggregate counters and check capacity after each release.
Require all eight Rust tests. Exclude preliminary checks from timing.

## Decision rules

Seed 43, 24 independent processes covering all permutations E/G/C/D.
Another 24 replace C/D with X/A, repeats of warm E/G respectively.
Pair input order and use seeds 4300–4323. Include all samples. Discard
16 warmup batches and summarize the next 80 per arm (8 and 16 for
lengths at least 8192). Use the per-process median ns per request, then
the paired median and second and 23rd ordered ratios, lower is better.
Primary sustained half G/E admission ratio must be at most 0.95 and
the 23rd ratio below one. Check G/E including release separately.
Compare E/C and G/D without charging setup to the fresh controls.

For half and three, repeat warm E/G with duplicate X/A under 1,000
and 5,000 scheduled insert/remove pairs/s, 24 permutations per rate,
seed 430. Use the same unrelated writer as m6-42 with 32 warmup
updates, 512 absolute deadlines and p95 of the last 384 responses.
The reader loops through the same measured batches continuously
without resetting the allocator. Record mean admission and combined
time per request in the full interval. Require median G/E and A/X time
ratios at most 1.05 and writer p95 at most 1.10. Flag duplicate X/E
or A/G time ratios outside 0.95–1.05 or p95 outside 0.90–1.10. Do not
discard failed controls. No upstream change based on one host.
