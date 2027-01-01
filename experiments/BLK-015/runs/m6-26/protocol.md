# BLK-015 | Is the mixed-depth residual sensitive to final scan work?

In [m6-25](../m6-25/results.md) the specialized probe ran much faster
than real chain for mixed depths. Keep the executable, first matching
entry, total occupancy, guide length, hash work and number of lock
operations fixed. Compare one matching first block (f) to 92 (a).
In f the other 91 entries differ at token zero. In a they agree through
the requested match. The owner vector changes accordingly. Checking
more entries involves more comparisons, memory traffic and rank updates.
This contrast cannot separate individual machine instructions.

Use four m6-25 modes. 0 holds the guard without extra search or Arc,
b splits the lock with both enabled, c is real lazy and d is real
chain. Run the four balanced orders three times per condition with
seed 26. Match order and query sequences in adjacent processes, balance
which fixture is first. Use one reader at fixed 64, 4096 and 32704
token depths, then mixed depths with one reader or four plus writer.
Use the same two 512-deadline windows. 60 paired comparisons across
120 processes. No optional extensions. CPU only.

Primary difference in sustained reader ns per lookup is (chain minus
lazy with 92 matches) minus (chain minus lazy with one match) for one
mixed reader. Report the same for chain minus b, and report individual
changes for all controls. Use the paired median with second and eleventh
ordered values. A positive range supports a contribution from added
final-pass work. A material residual even with one match calls for
further investigation of hashing and control flow. Do not equate this
contrast to repeating the initial guide search.
