# HOP-001 | One EU H100 calibration pilot

Design only. The [CUDA source](../../benchmarks/hop001.cu) remains
unvalidated. No resources are approved. Run one placement per approval.
The pilot characterizes one host for later Hopper experiments. CPU cache
metadata timings cannot predict the GPU result.

## Candidate placements

Public documentation checked 2027-01-02. Capture the selected account's
regional offer, timestamp, quota, all-in quote and image digest before
approval. Availability and end-to-end EU residency are unverified.

| Provider | Only permitted candidate for this design | Hardware check |
|---|---|---|
| OVHcloud | [GRA11](https://docs.ovhcloud.com/en/guides/public-cloud/compute/deploy-a-gpu-instance), [Gravelines, France](https://www.ovhcloud.com/en/public-cloud/regions-availability/) | [h100-380](https://www.ovhcloud.com/fr/public-cloud/prices/), one 80 GB H100. Verify the exact board. The [product page](https://www.ovhcloud.com/en/public-cloud/gpu/h100/) and price table differ on memory type. |
| Nebius | [eu-north1, Finland](https://docs.nebius.com/overview/regions) | [gpu-h100-sxm, 1gpu-16vcpu-200gb](https://docs.nebius.com/compute/virtual-machines/types), one 80 GB H100. |

Prefer the original OVHcloud target if all gates pass. Treat Nebius as
a separately approved alternative. No failover. Never pool timings across
board variants, hosts or providers. Reject an unexpected placement, shared
partition, incompatible driver, missing quota or GPU count other than one.

## Before requesting spend

* Verify EU-only placement for compute, disks, snapshots, backups, logs,
  telemetry, credentials, state, watchdog and artifacts including replicas
  and transfers. Block unverified services and cross-region defaults. Use
  synthetic buffers only. No weights or user prompts. Restrict egress,
  encrypt storage, use TLS and scoped, expiring credentials.
* Meet the [cleanup and cost gates](../../infra/README.md) with a pinned
  provider adapter for the chosen cloud. Test the independent deletion
  watchdog under failure before rental. Require separate human approval
  of project, provider, region, exact SKU, one device, expiry and total
  currency cap. Include minimum billing, disk, IP, tax, transfer and
  retained artifacts. A proposed 60-minute ceiling includes 15 minutes
  reserved for cleanup. Reject it if verified billing or deletion margins
  do not fit. Stop early at the projected spend boundary. Reconcile all
  tagged resources and the bill after teardown.
* Complete the [planned controls](plan.json) before rental. Order all
  initialization on the measurement stream or synchronize explicitly.
  Compare the existing integer copy kernel against same-stream
  cudaMemcpyAsync D2D. Poison every destination with the complement of
  expected words before each validation outside timing, synchronize,
  and compare every word after each arm. Include a skipped-copy negative
  test. Separate validation traffic from the cache priming protocol.
  Require zero mismatches and passing Compute Sanitizer memcheck.

## Measurements after approval

Freeze baseline, candidate and toolchain digests. Record board identity,
SM90 capability, topology, CPU, clocks, power limits, MIG, L2, driver
and toolkit. Follow the [pinned Wafer method](../../docs/performance-method.md).
Use the 256 MiB primary buffer, seed 17, uint32 bit-exact copies and
combined source and destination sizes of 0.5×, 1×, 2× and 8× L2.
No model arithmetic or precision conversion. Balance arm order across
ten processes with 20 warmups and 30 samples per family. Preserve raw
samples and report paired process medians and dispersion. Separate
event copy time, host submission, 1,000-launch event span and single
launch plus synchronization. Report effective GB/s as 2 × buffer bytes
divided by elapsed seconds and 1e9.

Use [Nsight Systems](https://docs.nvidia.com/nsight-systems/UserGuide/)
first to identify submission gaps. Collect kernel DRAM traffic separately
with [Nsight Compute](https://docs.nvidia.com/nsight-compute/ProfilingGuide/).
Record replay and cache flush modes. Keep instrumented results separate.
Withhold HBM saturation claims when counters are unavailable, cache reuse
dominates or issue limits or gaps explain timing. Do not compare copy
engine counters to kernel counters as if they were interchangeable.
