# Improve the original SM120 engine

Status: implementation plan and CPU preparation, not GPU results. **Optimizing
the existing SM120 engine is the primary Blackwell track**, alongside the Hopper
port. Regression checks establish a baseline; they are not the optimization goal.
Shared-history searches are blocked by missing configuration. No GPU is rented.

Use the [GPU skill](../../skills/inference-lab-gpu-experiments/SKILL.md), pinned
[Wafer guide][wafer], and [measurement method](../performance-method.md). Engine
references below use commit `d6837b65612825eb0b8615a3a13c9281be8810d4`.

## First candidate: routing-aware MoE dispatch (BLK-002)

The [current swap-AB selector][dispatch] requires native shapes, M>=2,
M<=256 by default, and `M*topk <= loaded_experts*8`. Its staged variant accepts
M>=1. These predicates use a global average, not the distribution of expert loads.
The same M/top-k/loaded-expert count can describe either nearly uniform routes
or concentrated traffic with many empty experts. The engine already has route
histogram/scatter kernels and multiple compute variants; reuse those first.

**Hypothesis:** choosing existing kernels using actual expert counts and padded
tile work improves complete MoE latency on skewed and boundary workloads.

Implementation plan:

1. Extract a standalone, weight-synthetic harness for the existing routed-MoE
   entrypoints, preserving layouts, intermediate precisions, SwiGLU and combine.
   Record the selected kernels in a separate trace. Do not copy upstream comment
   throughput figures into lab results.
2. Measure current default versus swap-AB disabled. Collect per-expert counts,
   active experts, maximum count and `sum(ceil(count/tile)*tile)` for tile sizes
   8, 64 and 128. These are work estimates, not latency predictions.
3. Fit a small dispatch cost table from measured cases on the actual SM120 SKU.
   Prefer one whole-batch choice initially. Include route analysis, workspace and
   launch costs. Avoid introducing a device-to-host histogram synchronization on
   the critical path: evaluate device selection/predicated kernels or existing
   host-known metadata, charging any additional scheduling cost.
4. Only if the whole-batch choice leaves a measurable opportunity, split heavy
   and light experts into two queues. Reuse kernels; include both launches and
   scatter/combine costs. Preserve token/slot mapping and original reduction policy.
5. Freeze the dispatch table and validate on held-out route distributions. Keep
   the current path as fallback when the new selector has no validated case.

Falsifiers: route skew does not predict a crossover, scheduling/synchronization
cost consumes the gain, or full MoE latency regresses despite a faster GEMM.
No universal throughput gain is assumed. Per-GPU dispatch tables must not leak
SM120 thresholds into Hopper or other Blackwell targets.

## Second candidate: prefill tiling and FP4 loads (BLK-002)

The [existing launch helpers][tiles] already select M128 or complementary
M128/M64 kernels, and PRMT or hardware `ldmatrix` FP4 paths. The dual mode launches
both variants: investigate whether savings from smaller active tiles exceed the
extra launch/empty-work overhead. The prequant path enters its large-M branch
at [global M>=3072][prefill]; actual expert counts still vary.

Start with existing switches, changing one at a time. The author already reports
that mode 1 lost to mode 2. Repeat that comparison only as a control under changed
conditions. The source initializes the swap-AB cap to 256 while the README says
64. Include 64 as a separate arm and trace which variant actually ran.

| Experiment arm | Baseline | Candidate | Question |
| --- | --- | --- | --- |
| Small-M selection | `DS_SM120_SWAP_AB_MAX_M=256` | `0` | Where does swap-AB actually win under uniform/skewed routes? |
| Dual tiles | `SAGE_MOE_DUAL_M64=1` | `0` | Does the extra M64 launch pay for reduced tile waste? |
| W2 FP4 loads | `SAGE_LDMATRIX_FP4=2` | `0` | Does hardware loading beat PRMT for the full pipeline? |
| W13 FP4 loads | `SAGE_LDMATRIX_FP4=2` | `1` | Does enabling hardware loading for W13 also help? |

Pin all four settings explicitly, including `SAGE_MOE_NVFP4_ACT=0`. The functions
cache environment settings in process-static state: use a **fresh process per
configuration**. Some comments disagree about defaults; function initialization
sets ldmatrix=2 and dual-M64=1 at this pin. Profile actual dispatch; an environment
change that does not change the exercised path is a no-op, not an experiment win.

Only after these ablations consider new tile sizes, stage counts or shared-memory
layouts. Track registers, spills, shared memory and active blocks as explanations
of timing; occupancy alone is not the objective. Initial work reuses existing
kernels and does not require inventing an SM120 GEMM.

## Third candidate: optional NVFP4 activations (BLK-003)

`SAGE_MOE_NVFP4_ACT=1` changes W13 activation arithmetic; mode 2 extends the change
to W2. Mode 0 is the default. These arms also change dispatch eligibility, so they
are full algorithm/quality comparisons, not isolated instruction substitutions.
Freeze layer/logit/quality tolerances before GPU tuning. Weight conversion alone
cannot certify activation quantization or end-to-end accuracy.

The [cuBLASLt scale helper][scales] explicitly documents exact +4 exponent-shift
conversion for UE8M0 bytes 114..131, and claims model scales fall in 119..124.
The analogous [SM120 helper][nvfp4] performs the same mapping. We have not scanned
the checkpoint and do not treat that comment as evidence of its actual coverage.
This is a documented precondition to validate, not a demonstrated upstream bug.

Prepared CPU tooling:

```sh
python3 -m scripts.blackwell_scales --all-cases
python3 -m unittest tests.test_blackwell_scales -v
```

The independent scalar model classifies every byte: 18 exact finite scales,
114 underflow-to-zero cases, 123 clamped cases, and invalid byte 255 mapped to zero.
After undoing the shift with alpha=1/16, the exact range is 2^-13..2^4. The clamp
uses the largest exact power of two, not the largest finite E4M3 number.
`require_lossless_scales` rejects empty input, invalid scales and values outside
that range; it is a preparation utility, **not integrated into the engine**.
The [CUDA E4M3 definition][e4m3] supplies the representation semantics.

Next: collect a histogram for every actual expert weight-scale tensor, recording
tensor names, shapes, counts, checkpoint revision and shard checksums. Duplicate
each valid per-32 weight scale across its two per-16 blocks, test swizzle/indexing
and inverse layout, then test device output against CPU expectations. Scale layout
tests, checkpoint scanning and the GPU comparison harness are not implemented yet.
Reject unsupported scale domains or use a separately validated fallback; do not
silently promote clamping to a lossless conversion.

For library baselines, pinned CUTLASS has [SM120 dense NVFP4][cutlass120] and
[SM120 grouped NVFP4][cutlassgroup] examples. They use NVFP4 operand contracts;
match scales, alpha, activation quantization and conversion costs before comparing
them with the engine's MXFP4 weights. Files were inspected; no kernel was compiled.

## Cache transfers and other critical-path stalls

BLK-004 isolates cache export. BLK-005 through BLK-010 cover promotion and reuse.
Other graph-adjacent changes depend on trace evidence. The
[experiment map](../../experiments/README.md) also covers BLK-011 through BLK-016.

The follow-up [KV-cache review](kv-cache.md), independently checked with Astra 6.3,
identifies existing paging/prefix/tier/edited-suffix reuse, failure paths to
reproduce first, and cost-aware promotion plus pipelined export candidates.

The engine **already captures and replays whole-step CUDA graphs**, including
[decode graph caches][graphs]. Do not propose adding graphs as though absent.
Use Nsight Systems to identify remaining recapture/host waits, graph-adjacent work,
Engram gathers, expert staging and copy-engine serialization. Compare warm replay
with the current default; cold capture is a separately labeled latency metric.

Only select a change after a timeline identifies a gap: reuse graph-owned buffers,
move a proven allocation/sync out of the replay path, or overlap a specific expert
transfer with independent compute. Preserve pointer lifetimes and dependencies.
Test residency/hot-cache and transfer-inclusive cases separately. CPU placement,
PCIe versus coherent host memory and peer topology are measured properties, not
assumptions inferred from architecture names. If no removable stall exists, publish
that negative result and concentrate on BLK-002.

## Baseline and acceptance (BLK-001 supports all candidates)

Use pristine upstream and a clean candidate checkout on the **same SM120 GPU**,
with identical compiler/library versions, math flags, inputs and residency. Keep
both fixed until comparison completes. Save outputs at decode, W13/SwiGLU, W2,
combine, layer and logits boundaries. Isolate portable-backend changes from tuning.
Source build-cache fingerprints and device checks need fixing before multi-target
reuse; a passing build is not proof of correct dispatch.

For BLK-002, start at H=5120, I=2304, top-k=6 and loaded experts 64/384. Sweep global
M `[1,2,6,16,17,255,256,257,511,512,513,3071,3072,3073,4096]` and target expert-count
boundaries 7/8/9, 63/64/65 and 127/128/129. Generate feasible uniform and concentrated
routes with unique top-k expert IDs per token; save full routes and hashes. The
average predicate boundary changes with loaded experts, so record both global M
and the complete count histogram. Include zero-route experts and output tails.

Prepare ten independent matched process pairs per fixed case, balanced randomized
order, 20 initial warmups and 30 timing samples per process. An untimed stability
pilot must settle warmup before freezing the protocol. Save all samples and use
paired process medians, not 300 correlated samples as independent trials. Proposed
promotion: 95% bootstrap lower bound for baseline/candidate latency ratio >1.05 on
a preregistered primary workload, with no >2% regression on protected cases; noisy
or underpowered cases remain inconclusive. Freeze primary/protected cases and error
budgets before tuning; they are not settled by this preparatory design.

Time quantization, routing, W13/SwiGLU, W2 and combine individually and together;
charge conversion/scheduling costs to the full path. Profile separate runs, archive
ISA and sanitizer results, and compare engine TTFT/TPOT at matched quality before
claiming inference improvement. BLK-003 additionally requires its quality budget.
Bitwise checks apply only where the arithmetic/reduction contract requires them;
do not accept upstream bit-exact comments without device comparisons.

The [BLK-002 plan](../../experiments/BLK-002/plan.json) includes the ablation settings.
Baseline/candidate implementation commits and exact CUDA harness commands remain
unset because no performance harness or optimization is implemented in this change.
No paid compute or upstream PR is authorized by this plan. Shared history, explicit
provider/region/type/count/duration/spend approval, cleanup and expiry remain gates.

## Other Blackwell devices: separate secondary track

[NVIDIA's device table][gpus] distinguishes SM120 (e.g. RTX PRO 6000 Blackwell),
SM100 (B200/GB200) and SM103 (B300/GB300). The pinned engine builds SM120a;
initial discovery also admits SM103, while the P2P path filters SM120. Do not infer
working SM103 support from that discovery check. SM100 needs an explicit port.
Architecture-specific `a` code has restricted compatibility, as documented in the
[compatibility guide][compatibility]; a single “Blackwell” build flag is insufficient.

The pinned [CUTLASS SM100 NVFP4 example][cutlass100] is a source-confirmed reuse
candidate for that secondary track. [NVIDIA's tuning guide][tuning] documents
different resources for SM100/SM120; retune against the actual device. We are not
changing the H100-first compute plan or selecting a Blackwell rental provider.

[wafer]: https://github.com/wafer-ai/gpu-perf-engineering-resources/tree/6cf8984ebf70b054bffa5fc418b5325bb0592897
[dispatch]: https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell/blob/d6837b65612825eb0b8615a3a13c9281be8810d4/crates/ds-cuda/csrc/ds_quant_gemm.cu#L8293
[tiles]: https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell/blob/d6837b65612825eb0b8615a3a13c9281be8810d4/crates/ds-cuda/csrc/ds_quant_gemm.cu#L8197
[prefill]: https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell/blob/d6837b65612825eb0b8615a3a13c9281be8810d4/crates/ds-cuda/csrc/ds_quant_gemm.cu#L10900
[scales]: https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell/blob/d6837b65612825eb0b8615a3a13c9281be8810d4/crates/ds-cuda/csrc/ds_cublaslt.cu#L651
[nvfp4]: https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell/blob/d6837b65612825eb0b8615a3a13c9281be8810d4/crates/ds-cuda/csrc/ds_quant_gemm.cu#L4475
[graphs]: https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell/blob/d6837b65612825eb0b8615a3a13c9281be8810d4/crates/ds-engine/src/model/decode.rs#L858
[e4m3]: https://docs.nvidia.com/cuda/cuda-math-api/cuda_math_api/struct____nv__fp8__e4m3.html
[cutlass120]: https://github.com/NVIDIA/cutlass/blob/c01754ffdfe8dfb16b5e26b73ffea8028f687a55/examples/79_blackwell_geforce_gemm/79a_blackwell_geforce_nvfp4_bf16_gemm.cu
[cutlassgroup]: https://github.com/NVIDIA/cutlass/blob/c01754ffdfe8dfb16b5e26b73ffea8028f687a55/examples/79_blackwell_geforce_gemm/79d_blackwell_geforce_nvfp4_grouped_gemm.cu
[cutlass100]: https://github.com/NVIDIA/cutlass/blob/c01754ffdfe8dfb16b5e26b73ffea8028f687a55/examples/72_blackwell_narrow_precision_gemm/72a_blackwell_nvfp4_bf16_gemm.cu
[gpus]: https://developer.nvidia.com/cuda/gpus
[compatibility]: https://docs.nvidia.com/cuda/blackwell-compatibility-guide/index.html
[tuning]: https://docs.nvidia.com/cuda/blackwell-tuning-guide/index.html
