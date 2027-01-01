# BLK-015 | Bound out-of-lock hashing by existing entry hashes

[Two-pass and batched hashing](../m6-23/results.md) retained the fast
initial miss but computed too many hashes on long, early divergence.
Test two independent patches on lazy.patch against the same L baseline.

C stores each entry's block hashes in an immutable Arc slice. On a
possible extension it clones one reference, releases the read lock, and
hashes only until the first mismatch or the end of that chain or prompt.
Reacquire and recompute the entire output from the current table.
Discard all earlier rank decisions. The third unlock hashes any
remaining blocks to bound rescans. H is the same except it keeps up to
eight complete strict blocks under the lock for short queries, or only
through block two for longer queries, to avoid reacquisition on early
divergence. Miss screening precedes prompt allocation and reference
cloning in both. Converting the registration vector into an Arc slice
can add allocation and copying. Include both writer-only controls.

Use the [m6-23 protocol](../m6-23/protocol.md), the identical 13 cases,
orders mapped T to C and B to H, seed 23, same two rounds, independent
new binary and 156 new processes. Do not pool across builds. The primary
gain is sustained long-read writer p95. The primary control is sustained
miss-4 reader rate. Apply the same 95% reader floor, 110% writer p95
ceiling in every case and both ordered p95 ratio endpoints above one
for long-read. No additional trials. Check strict token boundaries,
salt, interleaved eviction, all current owners, serial token oracle and
the three-rescan bound on several diverging branches. Integer routing
metadata only. No GPU or model execution.
