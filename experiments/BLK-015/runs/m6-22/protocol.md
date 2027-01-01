# BLK-015 | Where does shortening the read lock hurt?

The [first snapshot test](../m6-21/results.md) exercised long matching
prompts. Reference count contention and copying the entry vector could
outweigh saved lock waits on short or missing queries. Test that boundary.

Compare L (lazy), S (lazy with an immutable snapshot) and G (guarded
snapshot). G holds the read guard for first-block screening and prompts
of at most 513 tokens. On a longer first-block match it clones the Arc
before releasing the guard and searching the same version. The threshold
corresponds to at most eight full strict blocks and is a diagnostic choice.
All use the same slot fix, integer block hashing, exact salt semantics and
rank-vector oracle. No model precision changes.

Apply the m6-21 schedule, warmups, preflight, continuous reader checks,
first 512 and sustained 2,048 measurements with eight-write bursts and
zero competing tasks. Every arm order appears twice in each case across
120 processes. Shuffle within each of two rounds with seed 22. Fixed
sample size, no extensions. Use four resident ranks plus one temporary
rank. Table sizes model CPU metadata only. No KV buffers or GPU.

| Case | Readers | Slots per rank | Tokens per slot | Prompt | Insert | Match |
|---|---:|---:|---:|---:|---:|---|
| idle-short | 0 | 64 | 1024 | 513 | 128 | preflight |
| idle-long | 0 | 23 | 32768 | 32769 | 32768 | preflight |
| sparse | 1 | 1 | 1024 | 513 | 128 | short |
| short-1, short-4 | 1, 4 | 64 | 1024 | 513 | 128 | short |
| miss-1, miss-4 | 1, 4 | 64 | 1024 | 513 | 128 | first token differs |
| long-miss | 4 | 23 | 32768 | 32769 | 128 | first token differs |
| long-read | 4 | 23 | 32768 | 32769 | 128 | equal |
| long-both | 4 | 23 | 32768 | 32769 | 32768 | equal |

Equal means 20% each at 64, 512, 4096, 16384, 32704 tokens. Short caps
each depth at 512, giving 20% at 64 and 80% at 512.

Primary control is miss-4 sustained reader throughput versus L. Flag
regression if median paired reader rate falls below 95% or writer p95
rises above 110% of L in any case. Report paired medians with second and
eleventh endpoints for the primary control and each variant's worst
case. Require both endpoints on the adverse side of parity for a clear
direction. Flag near-resolution measurements separately. A broad default
requires every control to pass and writer p95 to improve for long-read.
Report identical-code caveats from m6-20. Guard probes are disabled.
