# BLK-015 | Guarded prefix eviction policy

## Question

Does the stateless algorithm with a uniform-length guard improve CPU eviction
work without a regression on any declared control? The unguarded comparison
in [m6-03](../m6-03/protocol.md) used distinct lengths. The [m6-04](../m6-04/protocol.md)
lifecycle characterization measured a regression on equal-length prompts
diverging near the end. Use a fresh executable, a separate stability pilot
and an independent fixed confirmation. No earlier samples enter these ratios.

## Design

Change only the ancestor function and its internal helper. When all token
lengths agree, return a zero length for every entry without reading tokens.
Otherwise use the m6-03 implementation. The standalone Rust regression test
in the patch compares against an exhaustive reference, covering partial
image histories, salt boundaries, equal lengths, near misses, duplicate
lengths and the upper bound. Compile and apply the patch in a temporary
copy of the pinned CPU sources. Keep the unpatched source as the oracle for
the paired driver. No change to accuracy, arithmetic precision or device code.

Repeat the eleven m6-03 fixtures. Add three at capacity 64 with IDs increasing
from zero. Two use 32,768 tokens with unique tokens at index 32,621 or index 1.
The third alternates 32,768 and 33,280 tokens and diverges at index 32,621.
These are new fixtures for the guarded comparison. All timing starts after
fixture generation. Include filling the empty cache and all 1,000 mutations.
Exclude duplicate lookup, the correctness oracle, survivor serialization and
teardown. Use the separate m6-04 record for the cost including exact lookup.

Use SHA-256 `bec1505b6e639fd876405284be583516d6f181ea2e6bafb5c3510d4c417071a0`
for both stages. The pilot uses six shuffled pairs per case at
`2d254d6442bc7fa692551c803255d9891b05ea2c`. Every arm runs in a fresh
process. Record all individual durations and compare ordered victims,
survivors, ancestor relationships and logical budget with pinned upstream.

## Decision rule

Apply the [same predeclared rule](../m6-01/protocol.md) to fourteen cases.
Use ten new process pairs per case in seed-17 shuffled order, five AB and
five BA. Report the median paired baseline/candidate latency ratio and
its second and ninth order statistics. On nested64 require the second
smallest above 1.05. On every other case require at least 1/1.02.
For every case, require both the AB/BA median ratio and the late/early
half median ratio in [0.90, 1.10]. Inspect for persistent drift, dependence
or host instability. If any gate fails do not claim a general win. Report
outliers and failures with no optional sampling. Interval coverage is
conditional on independent ratios with the same distribution, per case.
The result applies only to the fixed CPU fixtures on this host.

The six pilot ratios for the primary ranged from 8.541 to 8.607. Across all
cases the AB/BA median ratio and half-to-half ratio each stayed within
4% of one. Early divergence and disjoint inputs showed the most run-order
variation. Check these again on fresh samples. No persistent shift or OS
thermal warning was evident. Use the fixed count without pooling pilot data.
