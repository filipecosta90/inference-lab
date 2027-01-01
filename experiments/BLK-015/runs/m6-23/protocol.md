# BLK-015 | Hash outside the read lock after the existing miss check

The [snapshot controls](../m6-22/results.md) regressed on first-block
misses. Test whether dropping the guard before computing remaining hashes
retains the miss path and reduces writer p95 for long matches. Use the
PR 10 slot correction and existing block hash function. No changes to
writers, index storage, precision, salt, 64-token block size or the strict
final-token exclusion. Integer CPU metadata only.

## Candidates

Compare L (lazy hashing under the read lock) with two independent patches
on L. Preserve the existing short return and first-block gate exactly.
A miss returns during the first read without allocating the prompt vector,
reacquiring the lock or touching snapshot reference counts.

- T drops the read guard on a possible hit, hashes the full strict prefix
  outside the lock and reacquires once to compute the entire owner vector.
- B computes through 2, 8, 32, 128, 512 and subsequently four times as
  many blocks, capped at the complete strict prefix. Between batches
  it checks if any same-salt entry could extend past the boundary.
  A mismatch at that block excludes a longer contiguous match. Equality
  alone never establishes a match. Recheck every block up to the first
  mismatch under the final guard.

No entry, rank decision or vector survives an unlock. A miss can be
observed at the first read and a hit at the final read. Use test-only
callbacks after unlock to assert write access, evict the previous owner,
replace slots and change salts before the next read. Check strict
boundaries and verify that misses never reach the unlocked hashing path.
Require a passing serial token oracle, all Rust release tests and exact
concurrent rank vectors before interpreting timings.

## Replay and decision

Repeat all ten [m6-22 cases](../m6-22/protocol.md), including the
513-token four-reader miss. Add three cases using long-read dimensions.
Early always matches 64 tokens and deep always matches 32,704, each with
four readers. Loaded uses one equal-mix reader plus two competing CPU
workers as in m6-21. Keep the 512 initial and 2,048 sustained writes
continuous. All six arm orders twice per case, randomized in two rounds
with seed 23. Same deadlines and query patterns within a process.
156 fresh processes. No optional extensions, cloud services or GPU use.

Primary gain is sustained arrival-to-completion writer p95 in long-read.
Primary control is sustained reader rate in miss-4. Report ratios paired
within process, medians and second and eleventh ordered ratios of 12.
Above one favors the candidate (baseline/candidate for time and the
reverse for rate). Require both p95 endpoints above one in long-read,
and median paired reader rate at least 95% of L and writer p95 no more
than 110% of L for every applicable case. Report adverse results, flag
intervals that cross parity and distinguish near-resolution times.
A miss path unchanged in source can still measure differently. Do not
infer a serving speedup, or discard a failed gate because of noise.
