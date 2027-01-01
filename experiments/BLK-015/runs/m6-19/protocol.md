# BLK-015 | Placement sampling without lock instrumentation

[Guard probes](../m6-18/results.md) changed the comparison. Test whether
controlled competing CPU load reproduces severe burst tails in both
implementations without changing either lock. Check whether slow updates
coincide with reader CPU changes or different CPU classes.

Replay m6-17's burst-equal-1 workload with the same ten 100-query cycles,
92 snapshots and 512 scheduled updates. Cross both arm orders with zero,
one or two independent runnable Python processes, in both the original
plain build and a build sampling CPU IDs outside the index. Run twice,
shuffling all 120 combinations per round using one seed-19 stream.
Each pressure process signals readiness before the benchmark process
launches, loops on its own monotonic clock throughout both arms and
terminates on completion or after five seconds. Reject early exits.
No priority changes or CPU pinning. No new variants after observation.
Local Apple M6 only. Use the same exact serial and concurrent checks.

Primary comparison is the number of uninstrumented pairs with lazy p95
arrival-to-completion time at least 1.5× eager, by CPU load. Also report
all losses, medians, reader rates and the number of arms exceeding
60 µs p95 in each algorithm. A small or zero severe loss count need
not imply good absolute latency if both arms slow down.

Check the sampling effect against the plain build at each load. Treat
sampling as materially disruptive if either median reader rate or writer
p95 differs from plain by over 10% at that load. Keep the samples
descriptive regardless. Check engine module hashes against m6-17.

Record reader [completion ns, CPU] after the correctness check and
writer CPU after each update, plus the monotonic writer epoch relative
to the same origin. Group writes by reader CPU samples immediately
before and after write start. Flag differing IDs as change and missing
neighbors as edge. Otherwise group by reader then writer cluster label
from the device tree. Report counts and fraction of writes taking over
40 µs in service, by group. CPU changes bracket the write start and
can follow a lock wakeup. These data cannot prove placement throughout
a critical section or the direction of causation.
