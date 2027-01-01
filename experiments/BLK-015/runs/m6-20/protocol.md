# BLK-015 | Is the first arm slower even against itself?

In [m6-19](../m6-19/results.md) all 13 plain losses under two competing
tasks ran lazy first. Test for a first-position penalty with the same
code on both sides. Then check if lazy still loses after reversing order
inside the same process.

Use m6-17's exact single-reader equal mixture, 92 snapshots, 512 writes
in 64 bursts, all ten query sequences, same warmups and correctness
checks. Retain the index modules byte for byte and change only the outer
Rust driver to run four arms per process. Each arm gets a fresh index,
reader thread, warmup and schedule. No guard or CPU probes. Use the same
m6-19 load workers throughout each process with zero or two competitors.
Run EEEE, LLLL, ELLE and LEEL for each seed and load, where E is eager and
L is lazy. Shuffle 80 cases twice with one seed-20 stream. No extensions.

Primary diagnostics are first/second p95 write response for EEEE and
LLLL with two competitors, and the number of first arms at least 1.5×
slower than the second. Report the same at zero load and first/last
ratios. Report all four position medians and second and nineteenth
ordered first/second ratios per 20 processes. Evidence of a consistent
first-position penalty requires both endpoints above one. A severe
loss against identical code shows a timing comparison can reverse
independently of the algorithm even if these bounds include one.

For mirrored pairs report lazy losses in positions 1–2 and 3–4, then
the paired eager/lazy ratio of each algorithm's two average p95s in
each process. Keep both orders separate. Averaging positions balances
linear drift but cannot remove a nonlinear startup effect. This is a
synthetic CPU diagnostic and cannot establish the exact placement of
any earlier run. No GPU use.
