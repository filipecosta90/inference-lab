# BLK-015 | Independently scheduled writes with mixed prefix depths

The [sleep-based comparison](../m6-16/results.md) changed offered load
with service time. Test whether lazy hashing improves writer response
under a fixed external arrival schedule. Both arms use the PR 10 slot fix.
Only the candidate applies the same lazy.patch as m6-16. CPU only.

## Workload

Keep 92 resident 32,768-token snapshots across four ranks. Each differs
at the last token. A single FIFO writer registers then removes one
128-token entry on a fifth rank per arrival. Readers query 32,769-token
prompts with matching depths of 64, 512, 4,096, 16,384 and 32,704 tokens.
Use zero readers as a calibration and one or four continuous readers with
these counts per shuffled 100-query cycle, in ascending depth order.

| Mix | 64 | 512 | 4096 | 16384 | 32704 |
|---|---:|---:|---:|---:|---:|
| equal | 20 | 20 | 20 | 20 | 20 |
| short | 70 | 10 | 10 | 5 | 5 |
| long | 5 | 5 | 10 | 10 | 70 |
| deep control | 0 | 0 | 0 | 0 | 100 |

Use 512 absolute deadlines per arm. Sum gaps from a monotonic epoch
after 32 writer warmups, one reader cycle per thread and a barrier.

- Fixed 50, 100 or 150 µs gaps.
- Jitter with 256 uniform integer draws x in [25,175] µs, each paired
  with 200 − x, then shuffled. Mean 100 µs.
- Bursts of eight, repeating gaps of 730 µs then seven gaps of 10 µs.
  Mean 100 µs.

Spin until due, immediately catch up if late, never reschedule or drop
a write. This models synthetic arrivals with a dedicated runnable writer.
Jitter seed is 1700 + pair. Reader seed is 17000 + 10 × pair + thread,
both zero based. Use the same input sequences for both arms. Readers
run closed loop and may complete different numbers of queries.
Check every observed 16-rank vector including the transient rank
(absent or matching up to 128). Check present and absent states separately
before timing and require removal after timing. Run the prior token oracle
and Rust release tests before measurement. Reject an incorrect run.

## Decision and reporting

Ten fresh paired processes per case, five per arm order. Shuffle the 45
cases each round and balance arm order with separate seed-17 streams.
Record both inputs and every [start lag, service] pair in ns. Each reader
records five completed-query counts followed by its elapsed ns.
Response spans scheduled arrival to completion, including queueing.
Queued arrivals find the previous operation unfinished. Dispatch lag
subtracts that unavoidable FIFO wait from start lag. Drain measures time
from final deadline until completion. Sum per-reader rates.

Primary outcome is **jitter, equal mix, four readers, p95 response**.
Take nearest-rank percentiles per process and report medians across pairs.
Report median paired eager/lazy latency ratios and second and ninth order
statistics. Reverse ratios for reader throughput. Call the primary result
favorable if both bounds exceed one, adverse if both are below one,
otherwise inconclusive. Report p50, p99, throughput and other cells as
diagnostics, including regressions. No optional extensions, pooling with
earlier runs, production claims or GPU use.
