# Hopper packed-expert design: HOP-003 / HOP-004 / HOP-005

Status: source-derived proposal and CPU tooling, not an implemented Hopper backend.
No GPU timing or numerical equivalence claim. The shared-memory search failed
because the service is unconfigured; this is preparation, not experiment execution.
The provider-neutral memory interface and approval gates remain unchanged.

## Decision

Keep expert weights in their existing packed format. First port the small-batch
streaming path with software E2M1 decode and the original arithmetic ordering.
Then compare it with a Hopper tile-decode/Tensor Core path for larger per-expert
batches. Use a bounded materialize-plus-BF16 GEMM as a separate reference baseline,
including conversion costs. Do not expand all experts to BF16 or port Blackwell
dispatch thresholds without measurement. Preserve Rust interfaces and routing.

This follows the [project GPU skill](../../skills/inference-lab-gpu-experiments/SKILL.md)
and the pinned [Wafer guide][wafer], particularly low precision, matrix multiplication,
profiling and correctness. Primary sources below were inspected alongside the engine.
All repository revisions are in [sources.lock.json](../../sources.lock.json).

## What the original code actually does

References below are to engine commit `d6837b65612825eb0b8615a3a13c9281be8810d4`.

| Source | Finding | Design consequence |
| --- | --- | --- |
| [Common primitives, lines 24–46][common] | Native E2M1 decode; scale byte 0 is 2^-127 and 255 becomes zero | Isolate native instructions and preserve the declared invalid-scale policy |
| [GEMM, line 1422][gemm] | Packed weights already unpack inside the compute kernel; BF16 activations become FP16, half2 dot partials become FP32 and receive the block scale | Fused decode is an existing design to retain, not a new improvement over current SM120 materialization |
| [Dispatch, line 10317][dispatch] | M=1 and M=6 have special paths; other small batches use tiled half2 kernels | Preserve a tiny-M option and test each arithmetic path independently |
| [Routed MoE, line 10391][moe] | M=1 fuses W1/W3 with SwiGLU, then W2 and a fixed-order combine; subsequent branches include SM120 paths before the M<=16 stream fallback | Do not assume disabling tcgen05 selects portable kernels, or that all small batches take the same path |
| [Expert offsets, line 790][offsets] | Three packed matrices per expert: W1/W3 [2304,5120], W2 [5120,2304], with per-32 scales | Reuse canonical offsets and loading; change temporary workspace behind the backend boundary |
| [CUDA build][build] | Fixed SM120a target and mtime-based object reuse | Backend/toolchain/flags/header identity must invalidate cached objects before comparing backends |

The `moe_act_bf16` pointer name is not a precision contract: branches reinterpret
scratch as FP16 or packed FP8. Inventory actual producers and consumers before
changing allocations. The CPU scalar reference uses a different accumulation
order and collapses negative zero; it is useful for engine semantics but cannot
certify bitwise equivalence to GPU half2 accumulation.

## Storage and traffic model

Reproduce the model with `python3 -m scripts.mxfp4_reference`.
For three matrices, hidden size H and intermediate size I:

- Elements = 3HI; packed bytes = 3HI(1/2 + 1/32); BF16 bytes = 6HI.
- At H=5120, I=2304: packed = 18,800,640 bytes/expert; BF16 = 70,778,880.
- 384 experts × 40 layers: about 268.95 GiB packed versus 1,012.5 GiB BF16.
- BF16 residency is 64/17, about 3.76 times the packed expert storage.

These are routed-expert weights only, excluding MTP layers, shared/dense weights,
KV, activation and runtime memory. Neither one H100 nor one H200 is a capacity plan
for full-model residency. Actual residency/offload/topology needs separate design.

For a fresh one-pass materialization, logical weight movement is packed read +
BF16 write + BF16 read: 160,358,400 bytes/expert, or 145/17 times a single packed
read. **8.53 is a logical byte ratio, not a speedup prediction.** Repeated tile
loads, cache hits, activation/scale traffic and reuse change actual DRAM traffic.
A persistent BF16 hot-expert cache avoids repeated conversion but costs residency;
evaluate it separately with a fixed memory budget and measured reuse distribution.

## Implementation sequence and independent comparisons

1. **Backend isolation (HOP-009 prerequisite).** Explicit SM90/SM120/SM103 dispatch,
   architecture-specific translation units, runtime capability errors and object
   cache fingerprint (target, nvcc version, flags, source and included headers).
   Use SM90a where Hopper architecture-specific instructions require it. Compile
   and inspect generated ISA; changing `-arch` alone does not remove inline PTX.
2. **Portable streaming reference (HOP-003 A).** Replace native nibble conversion
   with shifts/masks and exact unscaled E2M1 conversion. Retain the selected path's
   FP16 conversion, half2 FMA tree, per-32 scaling and reduction order initially.
   Reuse grouping, W1/W3/SwiGLU fusion and deterministic W2 combine. Treat other
   paths separately; the CPU oracle here does not emulate these reductions.
3. **Materialized baseline (HOP-003 B).** Decode only the active expert or bounded
   slice into BF16 and use the existing BF16 cuBLASLt wrapper after isolation.
   Declare an input-range contract; reject unsafe predecode instead of saturating.
   Measure conversion, GEMM and the full interval separately, charging allocations
   consistently. This is a new Hopper comparison baseline, not the current engine.
4. **Tile candidate (HOP-003 C).** Load packed weights/scales, decode a bounded tile
   into shared memory, consume it with a Hopper BF16 Tensor Core mainloop and FP32
   accumulation, then reuse the existing epilogue. Prefer a supported CUTLASS
   mainloop/collective over new synchronization code. Staging, scale application,
   barrier lifetimes and buffering are design work, not a tested implementation.
   Use the same input-range contract as B. Fall back explicitly when it is unsafe;
   scale-factored accumulation would be a separate numerical candidate.
5. **Dispatch and fusion (HOP-004).** Sweep actual tokens per expert before choosing
   streaming versus WGMMA. Include empty/skewed routes and padded tails. Tune tile,
   stage count and grouping independently. Only then evaluate W1/W3/SwiGLU and W2
   epilogue fusion relative to the already fused streaming path. Do not silently
   add atomics or change the deterministic combine order.

Compare B versus C to isolate materialization costs with matching conversion
semantics; compare A versus C as a distinct algorithm/precision comparison after
HOP-005. For each, the falsifier is no meaningful improvement in full expert
latency, or failed numerical checks. Unpack overhead, extra shared memory, low
occupancy or tiny groups can make C slower even if its GEMM phase is faster.

## Reuse review: useful, but not plug compatible

| Candidate | Inspected capability | Unresolved adapter work |
| --- | --- | --- |
| [Existing BF16 cuBLASLt wrapper][bf16] | BF16 inputs, FP32 accumulator, strided-add/fallback | Isolate Blackwell code; bind correct shape/layout, output and workspace semantics |
| [CUTLASS Hopper FP8 example 67][cutlass-example] | SM90 warp-specialized blockwise GEMM | Inputs are FP8, not packed E2M1. Its [mainloop][cutlass-mainloop] constrains scale promotion intervals, including a multiple-of-four MMA-atom condition; per-32 scales cannot be presumed compatible |
| [DeepGEMM SM90 implementation][deepgemm] | Hopper FP8 NT layout and grouping support | [README][deepgemm-readme] requires FP32 SM90 scales with TMA-aligned/transposed LHS layout; inspect scale partition and pre/post transforms before integration |

Do not merge four 32-element scale blocks into one 128-element block by relabeling
metadata. Requantization, activation FP8 conversion and scale promotion each need
separate error and timing accounting. INT4 kernels decode a different numerical
format. HOP-002 evaluates FP8 alternatives; HOP-003 need not depend on them to
bring up a correct packed expert path. No external kernel code is vendored here.

## Precision contract and CPU preparation

The [OCP MX specification][ocp] defines E2M1 magnitudes 0, .5, 1, 1.5, 2, 3, 4, 6
with a sign, and E8M0 power-of-two scales; scale 255 denotes NaN. Upstream instead
maps that byte to zero. The CPU oracle supports explicit `reject`, `upstream-zero`
and `ocp-nan` policies; default rejection prevents silently choosing compatibility.
Kernel compatibility tests must request the upstream policy. No data policy is
changed by this preparatory utility.

`scripts/mxfp4_reference.py` checks representation, not GPU arithmetic. Its decoded
values use binary64; its BF16 helper explicitly rounds via FP32. Tests cover every
nibble with all finite scales, all packed byte orders, invalid scales, signed zero,
round-to-nearest/even ties, subnormals and range counterexamples. GPU fast-math,
flush-to-zero, half2 reduction order and Tensor Core behavior remain unvalidated.

Two counterexamples prohibit declaring all BF16 conversion harmless:

- E2M1 value 2 and scale byte 254 produce 2^128, which overflows predecoded
  FP32/BF16. Multiplying an activation .25 before applying that scale produces
  the finite 2^126. Scale placement changes the admissible domain.
- Activation 65536 is finite in BF16 but overflows FP16. Replacing the original
  half2 path with BF16/FP32 changes arithmetic even without any FP8 quantization.

Unscaled E2M1 conversion must be bit-exact (including signed zero where required).
For all paths, predeclare exceptional-value policy; no unexplained NaN/Inf,
out-of-bounds access or route loss is acceptable. Add reference dots, cancellation,
scale extremes, repeated experts, tail/empty routes and intermediate layer checks.
**GEMM/layer/logit tolerances remain unresolved.** Freeze them from an explicit
application error budget before tuning or claiming a passing Hopper result; the
CPU format tests do not supply that budget. Native SM120 GPU differential evidence
will need authorized hardware or reviewed upstream artifacts as well as Hopper.
The main KV E4M3-scale/per-16 format is separate from these expert UE8M0/per-32 tests.

## Planned workload and measurement protocol

Use the model dimensions above with per-expert M in
`[0,1,2,3,4,6,8,16,17,32,64,128,256]`; an empty expert performs no GEMM. Exercise
both uniform and skewed routing at matched total tokens/top-k. Add synthetic shape
tails after the implementation defines supported alignments; reject unsupported
shapes. Seed 17, save input hashes, use separate bounded, zero, extreme and
cancellation fixtures. Real checkpoint scale distributions are not yet inspected.

For each fixed shape/residency case, propose ten independent paired process trials,
balanced randomized A/B order with a recorded schedule; 20 warmups and 30 timed
samples per process are a starting protocol. Establish clock/power stability in
an untimed pilot before freezing counts, following [CUTLASS methodology][measurement].
Freeze the benchmark implementation and exact commands before GPU execution.
No HOP-003 CUDA harness exists yet; the plan lists only implemented CPU commands.

Report baseline/candidate latency and paired process-median ratios, plus a 95%
bootstrap interval across the ten independent pairs. Proposed practical-win rule:
the lower bound of the baseline/candidate ratio exceeds 1.05 for a predeclared
primary case. No selective shape reporting: publish every case and regression;
each mechanism comparison has its own result. Inconclusive means inconclusive,
not permission to keep sampling until success. A dispatch policy needs validation
on held-out routing distributions before engine integration.

Measure CUDA-event intervals around conversion, GEMM and the complete expert
pipeline; include routing, scale repacking, combine and workspace initialization
in full-path comparisons. Keep hot-resident and transfer-inclusive results separate.
Use Nsight Systems to locate launch/transfer gaps first, then separate Nsight
Compute passes for DRAM traffic, Tensor Core use, registers/spills and shared-memory
stalls. Archive profiler versions, filters, replay settings and unsupported metrics.
Compute Sanitizer and generated ISA checks precede promotion. A kernel gain is
not an inference gain until HOP-009/010 reproduce it at matching quality.

## Ready now / blocked

Ready: this source-linked design, CPU format/byte tooling and a validated planned
[manifest](../../experiments/HOP-003/plan.json). Next code work is backend isolation
and a CUDA-only software primitive harness; neither is implemented in this change.
Execution needs shared-history search, frozen numerical tolerances, source/compiler
pins, harness and capacity plan. GPU provisioning additionally needs explicit
OVHcloud region/type/count/duration/total-cost approval, tested cleanup and an
independent expiry watchdog. No GPU was provisioned and no upstream PR was opened.

[wafer]: https://github.com/wafer-ai/gpu-perf-engineering-resources/tree/6cf8984ebf70b054bffa5fc418b5325bb0592897
[common]: https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell/blob/d6837b65612825eb0b8615a3a13c9281be8810d4/crates/ds-cuda/csrc/ds_common.cuh#L24
[gemm]: https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell/blob/d6837b65612825eb0b8615a3a13c9281be8810d4/crates/ds-cuda/csrc/ds_quant_gemm.cu#L1422
[dispatch]: https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell/blob/d6837b65612825eb0b8615a3a13c9281be8810d4/crates/ds-cuda/csrc/ds_quant_gemm.cu#L10317
[moe]: https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell/blob/d6837b65612825eb0b8615a3a13c9281be8810d4/crates/ds-cuda/csrc/ds_quant_gemm.cu#L10391
[offsets]: https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell/blob/d6837b65612825eb0b8615a3a13c9281be8810d4/crates/ds-engine/src/model/mod.rs#L790
[build]: https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell/blob/d6837b65612825eb0b8615a3a13c9281be8810d4/crates/ds-cuda/build.rs
[bf16]: https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell/blob/d6837b65612825eb0b8615a3a13c9281be8810d4/crates/ds-cuda/csrc/ds_cublaslt.cu#L2336
[cutlass-example]: https://github.com/NVIDIA/cutlass/blob/c01754ffdfe8dfb16b5e26b73ffea8028f687a55/examples/67_hopper_fp8_warp_specialized_gemm_with_blockwise_scaling/67_hopper_fp8_warp_specialized_gemm_with_blockwise_scaling.cu
[cutlass-mainloop]: https://github.com/NVIDIA/cutlass/blob/c01754ffdfe8dfb16b5e26b73ffea8028f687a55/include/cutlass/gemm/collective/sm90_mma_tma_gmma_ss_warpspecialized_fp8_blockwise_scaling.hpp#L123
[deepgemm]: https://github.com/deepseek-ai/DeepGEMM/blob/09e7d8e7edfb12b84042526bff814844b2c1dbbf/csrc/jit_kernels/impls/sm90_fp8_gemm_1d1d.hpp
[deepgemm-readme]: https://github.com/deepseek-ai/DeepGEMM/blob/09e7d8e7edfb12b84042526bff814844b2c1dbbf/README.md#interfaces
[ocp]: https://www.opencompute.org/documents/ocp-microscaling-formats-mx-v1-0-spec-final-pdf/
[measurement]: https://docs.nvidia.com/cutlass/latest/media/docs/cpp/gemm_performance_measurement_methodology_guidelines.html
