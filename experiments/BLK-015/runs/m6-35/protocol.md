# BLK-015 | Third scalar at a slower write rate with an identical-code control

[The three-block study](../m6-34/results.md) measured better reader
throughput at the cost of higher writer tails versus the deferred
chain. Check T against E, the merged eager slot algorithm, and L, lazy
hashing. Run the exact T match arm twice as T and A with fresh indices.
The pinned extraction checks E against the slot fix. The query method
matches [merged PR 10](https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell/commit/63fcf98ce0e67d8d2bec9b572d9cd36f3e3f3609).
No claim about today's upstream head.

Use one binary and all 24 permutations of E/L/T/A once per condition.
For each order shuffle 14 shapes at two rates of arrival within a
burst, seed 35. Steady gaps are 1,000 µs. Bursts use 7,930 followed
by seven gaps of 10 µs. Both schedule 1,000 updates/s. No production
arrival rate is assumed. The [shape table](../../../../scripts/owner_pulse.py)
fixes occupancy, prompt and resident lengths, reader counts and
registrations. Use the same trace seed and arm order across shapes
within a block. 672 processes, 2,560 deadlines per arm. Compare the
last 2,048 separately from the first 512. Allow resume of interrupted
work with unchanged receipts and binary. Do not select or repeat outliers.

Primary endpoint is sustained paired E/T writer p95 for steady-long-four.
Require the second ordered ratio above one with T/E median reader rate
at least 95%. Check burst-long-four separately. Require T median reads
at least 95% and writer p95 no more than 110% of E and L for general
use in each applicable case. Report all failures. Flag unstable controls
when the median ratio of identical-code arms is outside 0.95–1.05
for reads or 0.90–1.10 for p95. Report second and 23rd ordered ratios
of 24. A is a calibration arm and does not replace T for any decision.

Require all 25 Rust tests and exact serial and concurrent 16-rank checks.
Record all lags, service times, reader sequences and per-trial wall
times. Apple M6 CPU, integer routing metadata only. No GPU or model.
