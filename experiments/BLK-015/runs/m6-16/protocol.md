# BLK-015 | Is the deep-match writer regression sensitive to timing?

The [first comparison](../m6-15/summary.json) showed higher median writer
latency with a single deep reader despite a lower p95. Test whether this
holds across requested sleeps of 50, 100 and 150 µs and a deterministic
shuffled sequence between 25 and 175 µs with mean 100 µs. Repeat all five
[contention workloads](../m6-15/protocol.md) using one new executable.
Each reader count, shape and interval uses ten new processes, five per
arm order, with the same 32 warmups per thread and 256 timed writes.
Record actual sleep durations separately. Both arms use the same delay
sequence. Recompute the same paired medians and second and ninth order
statistics. Do not pool with the earlier run.

Primary diagnostic is one deep reader under jitter. A paired writer median
ratio below 1 means slower writes. Report each interval, including adverse
outcomes. Treat p95, p99 and reader rate as separate descriptive outcomes.
Sleep duration and OS scheduling are uncontrolled. The closed-loop writer
sleeps after each update, so the achieved write rates need not match.
No changes to the selector, no optional extensions and no GPU use.
