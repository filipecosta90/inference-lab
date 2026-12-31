# BLK-015 | Can L1 restore skip work safely?

Compare two independent changes to the first-tier restore selector. The
[previous study](../m6-06/results.md) found longer scans expensive but a
block-based comparison hurt early misses. Here every comparison that still
runs uses upstream's original token and image logic.

- **Bounds** keeps the minimum useful snapshot length. Initially 64, it
  becomes the winner's length plus one for an exact match and the winner's
  length for a partial match. The latter preserves a later exact tie.
  Every partial selection is at most the shared length, even after alignment,
  coverage adjustment or encoder replay. That shared length cannot exceed
  the snapshot length. Adding one cannot overflow because every winning
  length is at most the prompt length minus one.
- **Perfect** exits the L1 loop when the first exact winner reaches the
  prompt length minus one. Longer matches are impossible and another exact
  tie cannot win. Neither change bypasses later cache tiers.

## Test boundary

Use the L1 loop in upstream d6837b65612825eb0b8615a3a13c9281be8810d4.
The [generator](../../../../scripts/restore_policy.py) checks this loop against
5bbc02b665ede77d5773009c64afaeedd4565dff before generating patches. Use the same
specialized candidate bodies in the CPU harness with the original shared
method retained for the baseline. The caller wrapper in the bounds patch
is for compatibility with unrelated users. Those paths are outside timing.

Compare selected slot, length, exact and encoder replay flags. Require zero
differences, including the 4,096 generated cache states in both orders with
salts, images, empty sets, different block coverage and mixed lengths.
The fixtures have 64 slots for timing. No CUDA, transfers, eviction, model
loading, token generation or cache setup inside the clock. Each batch queries
the same warm data. See [the fixture code](../../../../benchmarks/cpu/src/lookup/prune.rs).

## Tuning and decision

Archive five two-pair pilots separately. The initial version compared lengths
on each iteration. A second computed the threshold on winner changes. A
third checked salt first but could compare it twice. The fourth moved the
cutoff into the shared method. The fifth isolated the helper to avoid any
change to the separate eviction patch generator. Timing variation on tiny
misses and one odd-length outlier remain risks. The same-tenant initial
mismatch may regress. Retain all observations.

Use the final pilot executable SHA-256
`65e049d302a8b775124d71d03471d405792e89ea5242b7bc443138b3c378ae16`.
Primary for bounds is branches, a quarter of slots on the same branch with
different lengths. Primary for perfect is repeat, which adds a maximum strict
hit at slot 17. These fixtures were available during tuning. For each policy
all other fixtures are controls, including oldest-first and newest-first
lengths, early misses and no perfect hit. No frequency assumptions.

Run ten new pairs per policy and case, five AB and five BA with seed 17.
Use one process per arm, 20 warmups and 30 timed batches. Divide each process
median by its batch size. Report the median ratio of paired baseline to
candidate latency and second and ninth order statistics. Require the lower
endpoint above 1.05 for the primary and at least 1/1.02 for each control.
Require AB/BA and late-half/early-half median ratios within [0.90, 1.10].
Inspect for host instability and persistent trends. No optional extension.
If any gate fails for a policy, report its measurements without recommending
that policy for general deployment. This comparison cannot predict inference
throughput. No GPU or cloud resources.
