# BLK-015 CPU confirmation on Apple M6

This run tests the reviewed metadata comparison from [BLK-015](../../plan.json).
It applies the [lab interval rule](../../../../docs/experiment-protocol.md#controls-and-timing)
to the [fixed Rust traces](../../../../benchmarks/cpu/README.md#blk-015-trace-driver).

Use the same release executable as the pilot, SHA-256
`ef79f98cc35b747879e377d923a627d0222d0a63fa7bf00de68563417f354a30`.
A is the pinned pairwise ancestor scan and B is incremental bit masks. Both use
the same Rust victim selector. Include initial fill, mask updates, victim
selection, swap removal and victim logging. Keep input generation, the
correctness oracle, final serialization and teardown outside timing.

## Pilot decision

Three separate two-pair pilots at lab commit `94df468f507e54a981210389132b86eabcf93386`
used the same binary and fresh processes. No change to code or workload followed
the pilot. For nested64 the six speed ratios ranged from 8.008 to 8.102.
Across the five cases, the largest absolute relative difference in medians
between orders was below 2%, and between the first and last three pairs below
3.1%. Each process builds fresh token vectors. No process state is shared.
The pilot cannot establish independence or exclude host scheduling effects.

## Decision fixed before confirmation

Collect one 1,000-mutation trace per fresh process and ten pairs per case,
five AB and five BA in seed-17 shuffled order. Exclude pilots. No further
sampling to resolve uncertainty. Require matching ordered victims and
survivors, all ancestor checks and the 16 GiB logical snapshot cap.

Use the second smallest and second largest paired latency ratios as the interval.
Require the lower endpoint above 1.05 for nested64 and at least 1/1.02 for each
of nested8, nested32, disjoint64 and protected64. Report all controls. Flag
the comparison as inconclusive if either the AB/BA median ratio or the
last-five/first-five median ratio leaves [0.90, 1.10] on any case, if persistent
drift or dependence appears, or if hardware instability is observed. Inspect
each ordered series. Retain all samples including outliers. Confidence coverage
is conditional on independent, identically distributed paired ratios.

This is a fixed-fixture CPU comparison. A change to the workload, cold-cache
hit rate or eviction frequency needs separate evaluation. No model loads,
GPU time, paid services or inference throughput claims. Keep results local.
