# BLK-015 | Balance execution order within processes

The [native trial](../m6-10/summary.json) failed calibration. In the 23-slot
second-token miss, the same code measured at least 1.07× when B ran first,
and at most 0.92× when A ran first. The same-tenant case moved in the
opposite direction. A fixed order per process confounds implementation
cost with first and second positions.

Run a separate trial. Keep the candidate, native snapshot layout, 18
fixtures, primary, six A/A calibrations, oracle and all thresholds from
[the original protocol](../m6-09/protocol.md) and [the native trial](../m6-10/protocol.md).
Change only the order within each process and how opposing orders are
combined. Each process runs ten warmup blocks followed by 15 measured
blocks. Each block contains ABBA or BAAB, so each selector runs once
first and once second. Use seed 17 to assign five processes per block
order. For each arm take the mean of its two times in each block, then
the median across blocks. Use the same ten paired ratios, second and
ninth order statistics and order and drift gates. Save all raw times.
Do not pool trials. No extensions. Retain the failed calibration regardless
of outcome. If the balanced comparison also fails, keep the PR in draft.
