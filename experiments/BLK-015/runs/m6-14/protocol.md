# BLK-015 | Keep a flat index with explicit rank-local slot numbers

Both earlier designs removed stale routing hints but cost more on empty
indexes. Retain the original query loop and storage layout. Replace the
length field with the slot number. Append one entry per snapshot. On
eviction remove by rank and slot and remap the moved slot under the same
write lock. This avoids rehashing a prefix on removal and the duplicate
search on insertion. Moving a survivor can require a second linear scan.

Apply the same [correctness and measurement rules](../m6-12/protocol.md)
to the [twelve existing cases](../m6-13/protocol.md). Include a thirteenth
case that repeatedly removes and reinserts the middle slot of rank 3
in a 4×64 cache. Alternate its original and last entries to restore order
every two updates. One operation is removal plus reinsertion. Keep all
results, flag each lower endpoint below 1/1.02 and do not extend the trial.
This measures isolated index costs with no lock contention or end-to-end
inference claims. Zero GPU-hours or cloud spend.
