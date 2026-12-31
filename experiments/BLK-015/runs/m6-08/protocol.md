# BLK-015 | Skip short runs only after a better restore match

Follow up on [the failed miss controls](../m6-07/protocol.md). Keep the
original comparison on misses. After updating the L1 winner, advance past
consecutive snapshots shorter than the new length, including equal lengths
only if the winner is exact. Resume normal comparison at the first eligible
snapshot. Any subsequent short snapshots still get checked normally until
the winner changes. The same length proof and tie rules apply. L2 and L3
continue as before.

Archive two separate two-pair pilots. The indexed version had slower salt
and same-tenant misses. Use the slice iterator from the second pilot, SHA-256
`407d49706989ac711a9280174994cf2e5db2cdc7fdae28e25d4071e8e8fe39bc`.
The original slot is the cache size less the remaining count less one.
Require exact slot, length and both flags on all checks, including the
generated differential suite in both orders.

Use the same primary as the earlier length cutoff, winner-branches.
Keep all other 23 workloads as controls and add two different orderings
(rounds and staggered) and an eight-slot case (small). All 27 were visible
in tuning. No workload weights or assumed traffic mix.

Use the same warm CPU timing protocol and decision gates as m6-07. Run
ten fresh pairs per case, five AB and five BA with seed 17. Use 20 warmups
and 30 batches per process. Report median paired baseline/candidate ratios
with the second and ninth order statistics. The lower endpoint must exceed
1.05 on branches and reach at least 1/1.02 on each of the 26 controls.
AB/BA and second-half/first-half median ratios must be in [0.90, 1.10].
Inspect host stability. No extensions. No promotion on any failure.
