# BLK-015 | Grow the rank list on demand

The [fixed array](../m6-12/summary.json) corrected the two eviction errors
but traversing 16 empty rank lists cost 15.5 extra ns on a cold index.
Grow the outer vector on demand and trim empty trailing ranks on eviction.
Keep the shared lock, register every live slot, mirror the exact victim index
and preserve out-of-order rank registration.

Use the [prior protocol](../m6-12/protocol.md) and the same ten timing cases.
Add a drained index after registering and removing rank 15 and a sparse
case with just rank 15 populated. These distinguish a fresh empty cache
from an idle cache and expose the cost of holes in the rank array. Require
the same direct token oracle, two exact examples and zero candidate errors.
Keep the original 1/1.02 lower threshold and report all failures. Use ten
fresh processes per case. No pooling with the first study or extensions.
