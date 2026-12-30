---
name: inference-lab-gpu-experiments
description: Design and review Inference Lab GPU inference experiments using the pinned Wafer performance guide, with bottleneck models, matched baselines, precision contracts and reproducible evidence.
---

# Inference Lab GPU experiments

Use this skill when planning, interpreting or reviewing the lab's GPU experiments.
Run project commands from the Inference Lab checkout. Read its `AGENTS.md` and
`docs/experiments.md`; this skill does not grant compute or publication approval.

Use the `research_guides` entries in `sources.lock.json`: Wafer's
`gpu-perf-engineering-resources` supplies the GPU reading path; the pinned CPU
performance guide supplies the host-side evidence discipline. Read the relevant
section of the pinned guide, then inspect the linked primary source before using
its mechanism or numerical claim. The guide is an index, not proof of a speedup.
Do not silently substitute the FAU course or another similarly named repository.

For source routing by HOP ID and the design worksheet, read
`docs/performance-method.md` in the project. Avoid loading the whole bibliography.
For port-specific constraints, read `docs/hopper-port.md`.

## Turn a proposed optimization into a falsifiable experiment

1. Search prior work through `python3 -m scripts.memory search QUERY`; inspect
   referenced Git evidence and failures. Missing shared history blocks experiment
   execution; preparing plans or CPU tooling remains permitted.
2. Specify the user-visible phase and measured boundary: prefill, decode, routing,
   transfer, one kernel or serving. Record shapes, layouts, token/expert distribution,
   lengths, batching, cache state and input generation. A different workload needs
   a separately labeled comparison.
3. Identify the suspected limiter and a disconfirming observation. Estimate work,
   storage/scale/workspace bytes, launch count and communication. Compare these with
   calibrated hardware behavior; use the timeline to decide which costs overlap.
   A roofline model directs measurement; it does not prove a bottleneck.
4. Inspect existing implementations before writing a kernel. Pin the baseline and
   candidate; specify one isolated mechanism or ablation per comparison. For Hopper,
   test supported CUTLASS/DeepGEMM/cuBLASLt paths before custom TMA/WGMMA work.
5. Freeze the precision contract and correctness checks before tuning. Include scale
   granularity, rounding, saturation, exceptional values, accumulation and reduction
   order. FP4 storage does not imply native Hopper FP4 computation. Charge conversion
   and workspace costs to the end-to-end comparison even when also timing compute alone.
6. Predeclare repetitions, warmup, sample statistic, practical win threshold and
   uncertainty method. Compare matched baseline/candidate trials. Preserve all raw
   samples; separate within-process samples from independent repetitions.
7. Profile the system timeline before selecting expensive kernel counter passes.
   Record profiler versions, filters, replay/cache behavior and unavailable counters.
   Keep instrumented results separate from primary timing. Inspect PTX/SASS when a
   claim depends on instruction selection, spills or the absence of unsupported ISA.
8. Test the same implementation and input domain that is timed. Record sanitizer
   coverage and limitations, reference errors and end-to-end behavior. A faster kernel
   with failed correctness cannot be promoted. A correct kernel gain still needs an
   integration measurement before claiming an inference improvement.

## Deliverable

Produce a reviewable design with hypothesis/falsifier, relevant pinned sources,
baseline/reuse choice, workload/precision contract, timing and profiling boundaries,
correctness thresholds, statistics and approval/cost requirements. Use the existing
manifest and the worksheet in `docs/performance-method.md`; do not invent results.

After execution, link raw measurements, environment, profiles, correctness and
billing evidence by checksum from an immutable Git result. Record improvements,
regressions and inconclusive results through the neutral memory interface. Uphold
the lab's upstream correctness/performance review gate before publishing an upstream PR.

## Interpretation traps

- Effective copy GB/s counts read plus write traffic; it is not a DRAM-counter result.
- Host enqueue time, GPU event spans and launch-plus-sync latency are different metrics.
- High occupancy is not an optimization objective by itself; measure latency hiding,
  resource use and actual throughput for the workload.
- Faster arithmetic can lose overall through packing, launch, transfer or routing costs.
- H100/H200 availability does not establish NVLink connectivity or full-model capacity.
- The Orca scheduling paper in Wafer's list is distinct from this lab's Orca agent orchestrator.
