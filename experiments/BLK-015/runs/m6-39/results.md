# BLK-015 | Direct first-hash scan

**The one-block path passed the primary test.** At 65 tokens with
four readers and 23 shared slots per rank, burst throughput improved
36.3% [33.6%, 37.7%] against the eager query. The repeat gained 36.5%.
Writer p95 fell from 3.875 to 0.833 µs. At 128 tokens throughput rose
36.1%, and at 193 the combined candidate gained 38.2%.

**Miss latency still fails the adoption test.** Burst and steady miss
reads gained 18.9% and 20.9%. Paired E/S writer p95 ratios of 0.9051
and 0.9004 correspond to approximately 10.5% and 11.1% higher p95.
Both fall below the required 1/1.10. Steady miss arm medians were
0.750 and 0.833 µs. The absolute difference is small, but the paired
ranges exclude parity and the repeat reproduced both failures.

Identical eager arms showed unstable writer p95 on burst-shared (0.855),
steady-shared (1.144) and burst-tail (1.110). The repeat also missed
the steady-shared writer cap. All reader controls were in band.
This screen uses 5,000 scheduled pairs/s instead of 1,000 in the
[previous study](../m6-38/results.md). Compare only within each run.
The estimated gains include both patches and cannot isolate code
layout or the cost of the removed first-match probe.

Retest with matching arrival rates across sparse and heterogeneous
slots. Check the miss latency on a second CPU before considering a PR.

## Sustained measurements

Each condition has 24 fresh processes covering all permutations of
four labels. Tables show median paired ratios, with the second and
23rd ordered values in brackets. Arm medians can give a different
ratio. Writer p95 includes queueing from scheduled arrival. The first
512 updates are separate from the following 2,048 in the [summary](summary.json).
See the [protocol](protocol.md) for workload and decision rules.

| Case | Thousand reads/s, E / C / S / A | S/E | A/C | C/E | A/S |
|---|---:|---:|---:|---:|---:|
| burst-miss | 13387.889 / 13390.840 / 15901.912 / 15860.773 | 1.189 [1.174, 1.200] | 1.184 [1.165, 1.203] | 1.000 [0.994, 1.006] | 0.997 [0.979, 1.015] |
| burst-one-block | 11904.541 / 11889.159 / 16256.689 / 16260.781 | 1.363 [1.336, 1.377] | 1.365 [1.356, 1.380] | 1.000 [0.986, 1.009] | 1.002 [0.993, 1.008] |
| burst-shared | 9241.593 / 9253.945 / 12753.197 / 12775.701 | 1.382 [1.351, 1.401] | 1.379 [1.370, 1.411] | 1.000 [0.993, 1.014] | 1.003 [0.992, 1.022] |
| burst-tail | 11912.958 / 11882.182 / 16218.116 / 16243.033 | 1.361 [1.340, 1.382] | 1.363 [1.352, 1.378] | 0.999 [0.984, 1.015] | 1.001 [0.991, 1.012] |
| steady-miss | 13498.576 / 13495.193 / 16327.845 / 16302.787 | 1.209 [1.194, 1.230] | 1.208 [1.198, 1.239] | 0.999 [0.994, 1.008] | 0.998 [0.989, 1.014] |
| steady-one-block | 12182.051 / 12184.077 / 16662.123 / 16673.372 | 1.367 [1.351, 1.380] | 1.367 [1.353, 1.389] | 1.000 [0.982, 1.008] | 1.002 [0.990, 1.013] |
| steady-shared | 9262.350 / 9259.464 / 12930.972 / 12882.575 | 1.394 [1.370, 1.407] | 1.391 [1.369, 1.412] | 1.000 [0.995, 1.006] | 0.999 [0.983, 1.020] |
| steady-tail | 12163.237 / 12173.736 / 16627.044 / 16631.987 | 1.363 [1.350, 1.387] | 1.368 [1.349, 1.393] | 1.000 [0.984, 1.013] | 1.000 [0.993, 1.011] |

| Case | Writer p95 µs, E / C / S / A | E/S | C/A | E/C | S/A |
|---|---:|---:|---:|---:|---:|
| burst-miss | 0.791 / 0.750 / 0.834 / 0.833 | 0.905 [0.857, 0.951] | 0.900 [0.857, 0.951] | 1.000 [0.947, 1.056] | 1.001 [1.000, 1.052] |
| burst-one-block | 3.875 / 4.083 / 0.833 / 0.833 | 4.451 [4.202, 8.286] | 4.975 [4.048, 7.253] | 0.995 [0.667, 1.447] | 1.000 [0.952, 1.106] |
| burst-shared | 8.896 / 9.584 / 8.375 / 7.813 | 1.131 [0.817, 1.953] | 1.061 [0.701, 2.053] | 0.855 [0.631, 2.441] | 1.001 [0.442, 1.724] |
| burst-tail | 4.604 / 4.083 / 0.834 / 0.833 | 5.430 [4.143, 9.553] | 4.899 [4.191, 8.854] | 1.110 [0.601, 1.704] | 1.000 [0.953, 1.050] |
| steady-miss | 0.750 / 0.750 / 0.833 / 0.833 | 0.900 [0.857, 0.951] | 0.900 [0.850, 0.951] | 1.000 [0.947, 1.056] | 1.000 [0.951, 1.052] |
| steady-one-block | 4.583 / 5.292 / 0.833 / 0.833 | 5.427 [4.451, 11.405] | 6.228 [4.303, 11.204] | 1.000 [0.420, 2.450] | 1.000 [0.951, 1.001] |
| steady-shared | 10.459 / 8.291 / 10.042 / 9.583 | 1.051 [0.426, 1.795] | 0.897 [0.509, 1.457] | 1.144 [0.640, 1.658] | 1.033 [0.676, 1.386] |
| steady-tail | 4.938 / 5.042 / 0.833 / 0.833 | 6.068 [4.301, 10.954] | 6.052 [4.577, 10.004] | 0.924 [0.542, 1.883] | 1.000 [0.950, 1.053] |

## Verification

192 processes, 1,966,080 scheduled insert/remove pairs and 5,340,165,564
concurrent lookups with full 16-rank checks. The corrected
implementations matched the exact serial oracle on 79,737 queries
each. See the [release tests and environment](system.txt). Synthetic
Apple M6 CPU metadata only. No inference, GPU hours or cloud spend.

[Manifest](manifest.json) · [Raw samples](samples.json.gz) · [Build hashes](source.json)

```sh
python3 -m scripts.owner_first --verify experiments/BLK-015/runs/m6-39
```
