# BLK-015 | First window, sustained traffic and reader snapshots

[Same-code controls](../m6-20/results.md) showed an order effect. Test
whether it persists past the initial 512 writes without restarting a
reader or index. Also test shortening the shared read lock. At the pinned
slot fix, the only DpL1Entry implementation is local to prefix_cache.rs.

## Comparisons

Use one executable. E is the PR 10 slot-corrected eager index. L is the
same with lazy.patch. S adds snapshot.patch on L, cloning a reference to
an immutable entry vector under the read lock, then hashing and comparing
after it releases the guard. Writers use Arc::make_mut, copying entries
when an old view remains live. Copied entries share salt and block hashes.
Old views may increase peak memory and cloning can delay writers.
Retain integer block hashing, salt checks and strict prefix semantics.
No change to the model, quantization or precision.

Require six release tests including a held snapshot across swap removal,
the prior serial oracle and exact rank-vector checks on every concurrent
query. Check all five depths with the transient rank present and absent.
Reject missing writes, impossible FIFO timings or reader counts inconsistent
with uninterrupted replay.

## Schedule

Use [m6-17](../m6-17/protocol.md) resident data, depths, cycles, warmups,
absolute deadlines and register/remove pairs. Replay each 512-gap sequence
five times continuously. Report the first 512 arrivals separately from
the remaining 2,048, preserving any backlog. Arm duration is nominally
256 ms. First means after warmup, not process creation or a cold cache.
Readers start counting the second phase on observing the first 512 writes
complete. Charge an in-flight lookup to the phase in which it started.
Record reader elapsed time in each phase. Threads and index persist.

Use one equal-mix reader with zero, one or two competing CPU tasks as in
m6-19. With zero competitors also run short-heavy and deep-only one-reader
controls, four equal readers and a writer-only calibration. Use eight-write
bursts for all those cases. Add four equal readers with jitter and zero
competitors. Replay all six possible arm orders twice per case with
matched inputs within each of 96 fresh processes. Shuffle within each
round with seed 21. No optional extensions or GPU use.

## Decision

Primary case is one equal reader, two competitors, sustained burst
arrival-to-completion p95. Report paired ratios E/L and L/S for time,
reversed for reader throughput. Use nearest-rank percentiles, medians
across 12 processes and second and eleventh ordered ratios. Treat
positions and the other workloads as diagnostics. Report the first
and sustained p95 for each implementation by position in the primary
case, with losses by order. Report first-use and writer-only penalties.

Consider S promising only if both p95 ratio endpoints exceed one for
L/S in the primary case and median paired S/L reader rate is at least
0.95 across every active control, including the primary, in sustained
traffic. Separately flag over 10% writer-only p95 regression. No serving
claim or upstream submission follows from a synthetic CPU study.
