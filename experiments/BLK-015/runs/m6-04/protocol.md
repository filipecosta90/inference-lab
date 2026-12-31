# BLK-015 | Uniform-length snapshots

The first three studies assigned a unique length to every insertion. With only
one length, no strictly shorter parent exists. The unguarded stateless scan
can needlessly read all the prompt tokens. Check whether returning all zeros
after a metadata-only length comparison avoids this cost without changing
victims. Unequal lengths still use the m6-03 algorithm.

Use the [m6-02 lifecycle protocol](../m6-02/protocol.md), including exact
duplicate lookups on every save. Compare the pinned scan, m6-03 algorithm
and guarded algorithm in all six permutations with seed 211. Repeat all eight
m6-02 cases and add three 64-replacement controls. Equal-length prompts have
32,768 tokens with unique tokens at index 32,760 or index 1. A two-length
case alternates 32,768 and 33,024 tokens and diverges at index 32,760.
All three cases have distinct prompt identities. Duplicate lookups may read
most tokens on the two late-divergence fixtures. Include that cost.

Require the full differential oracle after every mutation, exact victim and
survivor identities on each timed trace and at most 16 GiB logical charge.
Use all 198 fresh processes. As in m6-02, measure median microseconds per
whole lifecycle and median paired scan/candidate ratios. Preserve every
sample. Exploratory characterization only. The m6-03 confirmation applies
to the unguarded algorithm. A modified binary requires a new comparison.

```sh
export LAB_MEMORY_BACKEND=git LAB_MEMORY_OWNER=inference-lab
export LAB_MEMORY_NAMESPACE=research LAB_AGENT_ID=codex
python3 -m scripts.cpu_checks --offline --release
python3 -m scripts.prefix_patch --test --with-tests --output .cache/lengths.patch
python3 -m scripts.turnover --lengths --mode explore --output .cache/lengths
```
