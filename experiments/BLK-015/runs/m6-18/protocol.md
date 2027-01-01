# BLK-015 | Separating burst timing, placement and lock acquisition

In [m6-17](../m6-17/results.md), lazy p95 write response doubled in two
single-reader burst trials. Their lazy readers completed 85–87k queries/s
versus about 104k elsewhere. Test if the same seeds reproduce the loss
in both arm orders, and whether waiting on a reader dominates long writes.

## Replay

Keep m6-17's slot fix, lazy patch, 92 snapshots, 100-query shuffled equal
mix, one reader, exact rank checks, 64 bursts of eight writes and FIFO
deadlines. Repeat every one of the ten reader patterns with each arm
first, three times in a plain build and three times in a traced build.
Check all plain Rust module hashes against m6-17. Add one pair per order
and seed for each of two scheduling controls in the traced build. Set
background QoS on just the reader or just the writer. This can change
priority as well as placement and cannot pin a CPU. Shuffle within each
round with seed 17, including the controls in round one. 160 processes,
no extensions, no GPU use. Run the prior oracle and release tests on both
builds. Never pool traced timings with uninstrumented comparisons.

## Diagnostics

Primary endpoint is the frequency of severe slowdowns in the 60 plain
pairs, defined as lazy/eager p95 response at least 1.5. Count smaller
losses too. Compare seeds 3 and 4 against other seeds and stratify by
arm order. Compare traced and plain timing to expose probe effects.
These are exploratory diagnostics on synthetic traffic.

The traced build wraps the two write guards and the one read guard.
Record per-thread vectors of [request, acquisition, before drop, after
drop, CPU before request, CPU after drop]. Times are ns from a common
origin per arm. Sample CPU IDs via pthread_cpu_number_np and use local
device-tree cluster labels. Endpoint samples cannot exclude migrations
or measure descheduling. Probes buffer records until the run ends.

For writes with service over 40 µs (39 and 45 occurrences in the two
original outliers), report the fraction of total service spent acquiring
the two locks, holding them and releasing them. Intersect each wait with
reader hold intervals. Call the reader the dominant observed contributor
only when actual hold overlap exceeds half of aggregate long-write service.
Unexplained wait includes wakeups, scheduling and probe overhead.
Compare reader hold times by depth and CPU class. Do not assign CPU
placement retrospectively to the previous uninstrumented trials.
