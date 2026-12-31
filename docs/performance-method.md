# Performance experiment design

The project uses [wafer-ai/gpu-perf-engineering-resources at 6cf8984](https://github.com/wafer-ai/gpu-perf-engineering-resources/tree/6cf8984ebf70b054bffa5fc418b5325bb0592897)
as its GPU research guide, as requested. The related
[CPU guide at 0d9c05f](https://github.com/fcostaoliveira/cpu-performance-engineering/tree/0d9c05f0230571961d77aa6283445774cc90ec65)
explicitly links to Wafer as its GPU counterpart. Both exact revisions are in
`sources.lock.json`. These are reading/evidence guides, not runtime dependencies.
We link to them; no third-party skill, library or benchmark is vendored.

Wafer's `CONTRIBUTING.md` requires hardware/software context, workload, precision,
baseline and correctness for numerical claims. The CPU guide adds explicit core
count, clocks/turbo/SMT, compiler flags and timing/statistics discipline. The lab
applies those principles with its own GPU experiment design below. Read the actual
linked specification or implementation before treating an indexed claim as evidence.

The reusable project skill is
[inference-lab-gpu-experiments](../skills/inference-lab-gpu-experiments/SKILL.md).
Agents can read it directly from `AGENTS.md` without a vendor-specific skill runtime.

## Route by experiment

Section names below refer to the **pinned Wafer README**, so agents can find the
relevant primary-source links without searching the entire web. Source selection
is not a claim that those sources were all reviewed or measured during bootstrap.
Version/hash the primary material actually used in each experiment's evidence.

| Experiment | Wafer sections to inspect | Experiment design consequence |
| --- | --- | --- |
| HOP-001 | Start here; Profiling and benchmarking; Current hardware / NVIDIA | Calibrate memory/launch behavior before using a roofline estimate; distinguish effective traffic and DRAM counters |
| HOP-002 | Matrix multiplication; CUTLASS, CuTe, and CUDA Tile; Tensor cores and low precision | Compare existing Hopper kernels at actual shapes/layouts and identical scale semantics; measure packing/autotuning separately and include amortization |
| HOP-003 | Tensor cores and low precision; Compilation and machine code; Correctness and verification | Read format definitions and emitted instructions; validate decoder semantics independently, then include conversion traffic in the GEMM comparison |
| HOP-004 | Programming model; Matrix multiplication; Mixture-of-experts serving | Measure routing skew, tiny/empty experts and tail tiles; distinguish compute from dispatch/combine and verify asynchronous synchronization |
| HOP-005 | Correctness and verification; Tensor cores and low precision | Cross-architecture arithmetic requires explicit tolerances and exceptional-value policy; use the same timed path for differential tests |
| HOP-006 | Profiling and benchmarking; Production systems | Correlate CPU stalls, NUMA placement and DMA in a timeline; add the CPU guide's memory hierarchy and inference sections |
| HOP-007 | Kernel boundaries and megakernels; Profiling and benchmarking | Separate graph construction, capture/instantiate, warm replay and eager execution; verify identical work and stable buffer lifetimes |
| HOP-008 | Parallelism, collectives, and topology; Mixture-of-experts serving | Inspect actual transport/topology and payload distribution; compare isolated collective latency and overlap on the critical path |
| HOP-009 | Inference engines; Correctness and verification | Repeat kernel and engine checks after backend dispatch/integration; preserve SM120 regressions, do not infer model gains from kernel wins |
| HOP-010 | Start here; Serving benchmarks; Scheduling and continuous batching | Freeze request distribution and arrivals; report TTFT/TPOT, latency distributions, throughput and SLO-constrained goodput under matched quality |

Especially useful entries for the initial port are the Hopper tuning guide, PTX
ISA, CUTLASS GEMM measurement methodology, Nsight Systems/Compute guides, Compute
Sanitizer, OCP format specifications and DeepGEMM. The existing pinned kernel
candidates remain in `sources.lock.json`; the guide does not replace those pins.

For original SM120 optimization, use the [Blackwell design](designs/blackwell.md):
BLK-001 draws on correctness/verification; BLK-002 on MoE serving, matrix
multiplication, compilation and profiling; BLK-003 on low precision and correctness;
BLK-004 on kernel boundaries, profiling and production systems. Read the Blackwell
tuning/compatibility guides, distinguish SM120 from SM100/SM103, and profile existing
graphs and kernel variants before proposing replacements.

## Design worksheet

Complete these fields in a run's design artifact before measurement. `design` in
the HOP-001 plan illustrates a characterization case. The current manifest validator
checks its existing evidence contract; it does **not** certify these design decisions.

| Field | What the reviewer must be able to assess |
| --- | --- |
| Scope and workload | Phase, shapes, layouts, sequence lengths, tokens per expert, routing skew, arrival process, cache/residency state and seed/input hashes |
| Mechanism and falsifier | Suspected limiting resource, change intended to affect it, and an observation that would reject the hypothesis |
| Model | FLOPs, bytes including scales/conversions/workspaces, launches, transfers and expected overlap; calibration source and limitations |
| Baseline and candidate | Immutable code/toolchain/library revisions, existing kernel considered, controlled difference and ablation |
| Precision | Storage, dequantization, scale layout, compute/accumulator types, reduction order, rounding/saturation and exceptional values |
| Correctness gate | Reference, adversarial/tail cases, tolerances fixed before tuning, observed errors and sanitizer coverage |
| Measurement | Timing interval, stream/synchronization placement, warmup, allocation/JIT/autotune treatment, independent process repetitions and all raw samples |
| Statistics | Sampling unit, paired ordering, summaries/uncertainty, minimum practical improvement and stopping rule within the approved budget |
| Profiling | Timeline question, selected kernel passes/metrics, exact filters and replay/cache controls; separately saved profiles |
| Claim and promotion | Characterization vs kernel vs model/serving claim, integration check required, correctness status and regressions |

For GEMM, `2*M*N*K` is a useful conventional work count when the operation matches
that definition. Keep scale/decode/nonlinear work explicit. A first estimate of
kernel time is the larger of work/compute-rate and traffic/bandwidth; calibrate the
rates for the architecture and datatype. This is a model, not a measured result or
a guaranteed bound when the rates came from a different workload. Do not sum costs
that a timeline shows overlap, or assume overlap merely because APIs are asynchronous.

For a microbenchmark, save per-process summaries as well as each timing sample.
Samples within one warmed process are correlated and should not be treated as
independent hardware experiments. For a candidate comparison, predeclare a practical
threshold and use matched/interleaved process trials; uncertainty spanning that
threshold is inconclusive, not a reliable win. Do not keep sampling indefinitely
until a favorable comparison appears. Report raw units and baseline values with ratios.

For serving, record load-generator behavior, failures, deadlines, request-length
distribution, seeds, concurrency/arrival rate, warmup and cache state. Include missed
SLOs in goodput accounting and avoid coordinated omission. CPU placement, NUMA and
load-generator saturation can invalidate a GPU throughput claim.

## HOP-001 readiness and limits

The current harness is a fixed 256 MiB copy plus three launch-related measurements.
It checks the copy against a deterministic full-buffer reference and preserves raw
samples. It has not been compiled or run on CUDA hardware.

Before interpreting it as an HBM characterization, use a timeline to check the timing
boundary and a separate counter pass to investigate physical memory traffic. A low
copy rate could reflect launch/scheduling, instruction throughput or the simple
copy kernel rather than HBM saturation. The source/destination footprint guard is
not proof that all physical accesses miss cache.

The prepared plan calls for ten fresh process repetitions, each with the harness's
20 warmup iterations and 30 samples per measurement family. This is a proposed
protocol, not evidence already collected. Save a separate JSONL file and environment
record per process; report run medians and between-run dispersion. A confidence
interval for a future speedup comparison must use independent paired runs, not treat
the 300 within-process samples as 300 independent trials.

Size sweeps around L2 and a matched `cudaMemcpyAsync` D2D comparison would help test
the bandwidth hypothesis, but are **not implemented** in the current harness. Freeze
those follow-up controls in a separate candidate plan before claiming saturation
or optimizing the copy kernel. Approval must cover the proposed repetitions and
profiling passes; missing memory/provisioning gates still block GPU execution.

## Durable adoption

Use the skill in planning and review; link the chosen guide revision and primary
sources in each experiment. Updating the guide is an explicit lock-file change;
existing results retain their original reference versions. Do not auto-run example
scripts, rent GPUs or download model weights merely because a linked source suggests
them. Keep the provider-neutral memory contract and current approval rules intact.
