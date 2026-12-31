# Prior work and trial protocol

The [experiment map](../experiments/README.md) connects every plan to the closest
public evidence at [d6837b6][tree]. We inspected the three commits leading to that
revision, its benchmark directory, README, scripts and implementation. Private runs
and unpublished attempts remain unknown. The project memory search failed before
retrieval. Repeat it with the plan query and related terms before execution.

## What changes the research order

1. Start with BLK-006 and BLK-007. Inject failures in actual Rust restore and page
   ownership logic using a controlled transfer stub. Include a successful operation
   after each failure. Require device confirmation for DMA lifetime claims. The
   suspected failures still need reproduction.
2. Run BLK-015 on CPU at the real snapshot cap. A negative result can eliminate
   index work without a GPU. Prepare BLK-001 reference captures and HOP-009 clean
   and incremental builds alongside it.
3. On SM120, profile BLK-005 across real cache tiers and BLK-004 within save
   finalization. Run BLK-010 only if full uploads dominate partial matches. For
   kernel work, prioritize BLK-002 and BLK-013 with the published defaults pinned.
4. On Hopper, collect HOP-001 calibration and HOP-005 primitive evidence before
   timing HOP-002 through HOP-004. Repeat differential checks through integration.
   HOP-010 depends on a working backend, a qualifying HOP-003 candidate and a
   verified multi-device capacity plan. A failed gate closes that comparison.
   Other trials remain independent unless they share an unvalidated path.

## What the author measured

The [hardware and provenance record][report] describes four RTX PRO 6000 Max-Q
cards on PCIe, power caps of 300/325/300/325 W, and a build based on 331c1de
with local Wave 34–35 changes. The archive is evidence of those runs. Binary
identity with the current pin is unknown. The [data-center section][transfer]
describes transfer proposals. Competitor rows and hardware projections do not
establish an SM90 result for this engine.

The [comparable archive][archive] contains eight JSON files and a report. Their
[checksums](../experiments/upstream.sha256) preserve the reviewed versions.
Use the official greedy client for its correctness and natural-stop cases, the
stochastic code and chat suites for load, and the wiki and sieve runs for
single-stream variability. Keep them separate. The [cold VokBench run][timeout]
at concurrency 4096 timed out in every lane. Preserve that failure when comparing
capacity limits. Never treat missing completions as successful zero-latency runs.

For BLK-001 the primary [cold and seeded long-context cells][long] use different
prompts. At concurrency 16 the nominal 32K case records 34,076 cold and 31,729
warm input tokens. Reproduce each cell separately. For causal cache comparisons,
replay the same saved requests and change only cache state. Both timed arms force
1,024 outputs. Exclude the 16-token seed request. Cross-check stream counts against
actual completion tokens. Keep the author’s commands as historical records.

### Author-reported negative trials

These are [the author's comparisons][losses]. No lab run has verified them.
Keep the winning setting as control. Change a named workload condition before
spending time on a losing variant.

| Prior trial | Observed outcome | Consequence for our design |
| --- | --- | --- |
| MXFP4 draft output head | Fewer accepted tokens outweighed the faster draft | BLK-011 scores committed tokens. BLK-012 retains exact final scoring. BLK-003 concerns MoE activations. |
| Multi-GPU cold-expert lookahead and CPU split | Both reported throughput figures fell on the three-card spill workload | Keep off for BLK-016 and HOP-006. Test Engram independently of cold experts. |
| Static replication of 32 experts | Added traffic and lost KV space outweighed load balance | BLK-002 holds placement and resident bytes fixed. |
| Green Contexts for decode | Reserving compute resources increased wall time | BLK-013 keeps the full decode allocation. HOP-007 changes graph replay only. |
| Two-part attention and all-gather overlap | Diverse prompts regressed despite a favorable greedy case | BLK-009 and BLK-013 include diverse held-out branches. Keep this overlap off. |
| Hardware FP4 loads for both W13 and W2 | W2-only hardware loads won at the reported point | BLK-002 pins mode 2. Mode 1 is a historical negative control. |

Check [positive trials][wins] before kernel work. Prior work includes single-pass
expert reads, prefill overlap, a small-batch operand swap, raw Engram, certified
output selection, wider draft verification and direct disk I/O. BLK-002 explicitly
sets the [source cap of 256][cap] and treats the [documented 64][knobs] as a separate
control. BLK-011 and BLK-013 both start with adaptive upstream policies.

## Shared rules for the proposed designs

Each plan's `design.trial` fixes the comparison, primary endpoint, workload,
correctness gate, rejection criterion and evidence links. The [GPU skill][skill]
uses the [pinned Wafer guide][wafer]. Apply its profiling, low precision,
correctness, serving and KV-cache sections with the [measurement worksheet][method].
Existing plan grids give secondary cases. These designs require a separate run
manifest with exact build and execution commands, source and model pins, hardware,
software, seeds, raw samples, checksums and billing under the [experiment contract][contract].
Only HOP-001 has a lab CUDA harness, and its matched copy control is still pending.
Shared history, approved GPU cost and duration, cleanup and expiry checks remain
outstanding. No performance result or compute authorization follows from a plan.

### Controls and timing

- Use seed 17 for synthetic inputs. Save actual inputs or deterministic generators
  and hashes. Separate tuning traces from held-out evaluation by request family
  and seed. Freeze algorithm tables, target GPU count, topology, flags, power,
  clocks, NUMA, memory budgets and request schedule for each comparison.
- Use ten fresh process pairs per comparison with five AB and five BA in seeded
  random order. For microbenchmarks start with 20 untimed warmups and 30 samples
  per process. Check stability in a separate pilot before freezing counts.
  For serving use a complete fixed traffic trace per process, explicit cold or
  seeded state and independent cache directories. Charge required setup and
  transfers at the stated boundary. For HOP-007 count setup once per sequence.
  Replay a fixed trace per CPU trial and time all mutations. Correctness matrices
  require full coverage of declared cases, with no speed threshold.
- Use the process median for repeated latency samples and the complete trace
  endpoint for serving. Report every sample, failure and timeout. For each pair
  divide baseline by candidate latency or candidate by baseline throughput.
  Report the median of the ten ratios. For the interval use the second smallest
  and second largest ratios. For independent identically distributed pairs this
  covers the population median with probability at least
  `1 − 2 × (1 + 10) / 1024 = 97.8515625%`. Each tail misses only if at most one
  observation lands on its side of the median. Ties make this conservative.
- Limit inference to the fixed workload and hardware. Reset state between arms.
  In a separate pilot check order effects, drift, carryover and serial dependence.
  Balanced order requires the same ratio distribution in either order. If these
  assumptions are implausible, redesign before confirmation. If they fail during
  confirmation, publish the samples without a win claim.
- Freeze the primary workload and enumerate protected controls before sampling.
  Require a lower endpoint strictly above 1.05 for the primary and at least
  1/1.02 for latency or 0.98 for throughput on **every** protected control.
  Protect the specified control cases and end-to-end decode latency for integrated
  changes. An unavailable required control leaves the claim incomplete. Exclude
  empty, unsupported and fallback-only correctness cases from speed ratios.
  A failed request or nonpositive endpoint invalidates a win. Preserve failures
  and incomplete runs. Report uncertain intervals as inconclusive without optional
  stopping. These intervals apply per case. Selection across candidates or plans
  remains exploratory until separately confirmed with a frozen choice on fresh
  held-out data. These thresholds are lab design choices.
- Capture Nsight Systems timelines and separate Nsight Compute passes for the
  suspected limiter. Include copy counts and bytes, launch gaps, rank waits,
  cache state and spills where relevant. Use perf for CPU time and page faults.
  Record replay settings, counter access and sanitizer coverage. Exclude profiled
  samples from primary timings. Save both favorable and negative findings.

### Numerical and state gates

Before tuning, list each conversion with its input and output types, scale
layout and direction, rounding, saturation, exceptional values, accumulator,
reduction order and independent oracle. Test upstream UE8M0 byte 255 mapping to
zero separately from standard E8M0 NaN semantics. Reject unrepresentable
intermediates even if each component decodes successfully.

Require exact token and slot ownership, byte-preserving transport and explicitly
lossless conversions. Freeze per-stage absolute and relative tolerances, rounding,
exception policy, reduction order and model quality budgets on independent
calibration data before timing changed arithmetic. No automatic tolerance applies.
HOP-005 checks window FP8 separately from main and index FP4, including subnormals,
signed zero, invalid scales, cancellation, and fast-math behavior. Compare primitive,
dot, layer, teacher-forced logits and fixed greedy continuations in order. Never use
stochastic token equality as a distribution test. Keep any unmatched precision as a
separate experimental arm. BLK-003 needs a checkpoint-wide scale scan and quality
budget even when CPU scale tests pass. See [Hopper arithmetic][hopper] and
[cache-state invariants][cache].

[tree]: https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell/tree/d6837b65612825eb0b8615a3a13c9281be8810d4
[report]: https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell/blob/d6837b65612825eb0b8615a3a13c9281be8810d4/bench/comparable/2026-12-30/REPORT.md#L7
[transfer]: https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell/blob/d6837b65612825eb0b8615a3a13c9281be8810d4/README.md#L181
[archive]: https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell/tree/d6837b65612825eb0b8615a3a13c9281be8810d4/bench/comparable/2026-12-30
[timeout]: https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell/blob/d6837b65612825eb0b8615a3a13c9281be8810d4/bench/comparable/2026-12-30/REPORT.md#L46
[long]: https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell/blob/d6837b65612825eb0b8615a3a13c9281be8810d4/bench/comparable/2026-12-30/REPORT.md#L120
[losses]: https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell/blob/d6837b65612825eb0b8615a3a13c9281be8810d4/README.md#L215
[wins]: https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell/blob/d6837b65612825eb0b8615a3a13c9281be8810d4/README.md#L192
[cap]: https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell/blob/d6837b65612825eb0b8615a3a13c9281be8810d4/crates/ds-cuda/csrc/ds_quant_gemm.cu#L8295
[knobs]: https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell/blob/d6837b65612825eb0b8615a3a13c9281be8810d4/README.md#L337
[skill]: ../skills/inference-lab-gpu-experiments/SKILL.md
[wafer]: https://github.com/wafer-ai/gpu-perf-engineering-resources/tree/6cf8984ebf70b054bffa5fc418b5325bb0592897
[method]: performance-method.md
[contract]: experiments.md
[hopper]: designs/hopper-moe.md
[cache]: designs/kv-cache.md
