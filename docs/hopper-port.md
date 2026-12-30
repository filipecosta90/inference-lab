# Hopper port: source inventory and implementation boundaries

This is a preparatory static review of upstream commit
[`d6837b65612825eb0b8615a3a13c9281be8810d4`](https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell/tree/d6837b65612825eb0b8615a3a13c9281be8810d4).
No CUDA build, kernel benchmark, model execution or live Iris search was performed.
It identifies work and reuse candidates; it does not establish a working SM90 backend.
Line numbers below refer only to this pinned revision. Files are relative to its root.

The follow-up [packed-expert design](designs/hopper-moe.md) traces the actual
small-batch arithmetic and dispatch, models conversion costs, and defines the
HOP-003/004 comparisons. Upstream already fuses unpacking and computation; preserve
that property on Hopper rather than treating full BF16 expansion as its baseline.

## Port boundaries

| Source | Observed dependency | Proposed change / validation |
| --- | --- | --- |
| `crates/ds-cuda/build.rs:70` | All eight CUDA units compile for `compute_120a,sm_120a`; global fast math; timestamp-based object reuse | Explicit backend/architecture selection; separate object paths/cache identities for target, compiler and flags; Hopper `sm_90a` for architecture-specific WGMMA, preserve SM120 build |
| `crates/ds-cuda/csrc/ds_norm_rope.cu:41` and `ds_p2p.cu:792` | Device filters admit 12.0/10.3 or only 12.0 | Runtime capability discovery and dispatch; reject unsupported feature combinations before allocation/launch; keep legacy API compatibility where possible |
| `crates/ds-config/src/lib.rs:28` | Hard-coded VRAM, CPU, host RAM and hot-expert defaults from Blackwell workstation | Derive capacity/topology from actual instance; keep model constants separate; no promise of all experts resident |
| `crates/ds-cuda/csrc/ds_common.cuh:4,38,116` | FP4 header, native E2M1 decode and encode helpers, scale conversion shared by many units | Isolate native FP4 helpers; provide explicitly tested software decode/encode for Hopper; check all callers, not just GEMM |
| `crates/ds-cuda/csrc/ds_quant_gemm.cu:16` | Unguarded `cvt.rn.f16x2.e2m1x2` inline assembly | Software nibble unpack and representable conversion baseline; compare throughput only after numerical tests |
| `crates/ds-cuda/csrc/ds_quant_gemm.cu:2880,3058,3770` | `DS_ENABLE_TCGEN05` selects SM103 tensor-memory kernels vs SM120 block-scaled MMA | A third backend is needed. Disabling tcgen05 selects Blackwell instructions, not a generic Hopper fallback |
| `crates/ds-cuda/csrc/ds_cublaslt.cu:27,1195,1823` | SM120 small-M block-scaled MMA and FP4/vector-scale cuBLASLt plans | Capability-specific plan construction and scale layouts; BF16 fallback first, then Hopper FP8 candidates; include target/type/layout in caches |
| `crates/ds-cuda/csrc/ds_attention.cu:3704,4513` | Block-scaled FP8 MMA and optional tcgen05; shared compressed FP4 KV helpers | Port score/attention paths and KV packing, preserve compressed row layouts or version them explicitly |
| `crates/ds-cuda/csrc/ds_pdl.cuh:12` | PDL helpers already guarded for architecture >= 900 | Reuse as candidate; test predecessor visibility, graph capture and all launch paths on Hopper |
| `crates/ds-engine/src/model/mod.rs:775,2757,3342` | Persistent Blackwell-swizzled weights, head buffers and specialized scratch | Backend-specific workspace planning without changing public engine behavior; disable unsupported shortcuts explicitly |
| `crates/ds-cuda/src/lib.rs:137,2805,2865` | Rust FFI/discovery and error paths assume Blackwell | Preserve FFI contracts while introducing typed capabilities; audit callers in prefill, decode, DSpark and multi-GPU scheduling |
| `crates/ds-cuda/csrc/ds_norm_rope.cu:89` and model host buffers | Mapped host memory and legacy Grace/ATS assumptions | Verify PCIe host pinning, NUMA, RAM capacity and transfer overlap; do not assume cache-coherent NVLink-C2C |

The upstream compiler script uses `--use_fast_math` and `-march=native`; record both
in baselines. Do not silently change numerical flags or host CPU ISA when comparing
backends. The Rust toolchain tracks `stable`; a run must record an exact compiler
version rather than treating that label as a pin.

## Reuse before replacement

1. **Existing upstream BF16 paths**: `ds_cublaslt_bf16_gemm_f32_strided_add`
   (`ds_cublaslt.cu:2336`) uses BF16 inputs and FP32 accumulation with a fallback
   kernel. This is a useful baseline candidate after isolating the surrounding
   Blackwell-only compilation units. It is not evidence that the whole file builds
   for Hopper today. Existing scalar MXFP4 code in
   `crates/ds-engine/src/model/cpu_mxfp4.rs` provides a reference for engine semantics.
2. **CUTLASS** at
   [`c01754f`](https://github.com/NVIDIA/cutlass/tree/c01754ffdfe8dfb16b5e26b73ffea8028f687a55):
   examples `54_hopper_fp8_warp_specialized_gemm`,
   `67_hopper_fp8_warp_specialized_gemm_with_blockwise_scaling`, and
   `68_hopper_fp8_warp_specialized_grouped_gemm_with_blockwise_scaling` exist at this
   pin. Evaluate dense, blockwise and grouped paths before writing WGMMA code.
   The mixed INT4/FP8 examples are not FP4 E2M1 drop-in replacements.
3. **DeepGEMM** at
   [`09e7d8e`](https://github.com/deepseek-ai/DeepGEMM/tree/09e7d8e7edfb12b84042526bff814844b2c1dbbf):
   `deep_gemm/include/deep_gemm/impls/sm90_fp8_gemm_1d1d.cuh` and
   `sm90_fp8_gemm_1d2d.cuh` provide Hopper implementations. Its pinned README
   describes SM90 NT layout, FP32 scales with TMA-aligned/transposed LHS scales,
   and MoE grouping along M with common N/K. Check actual scale granularity,
   packing, alignment, JIT dependencies and Rust integration cost for our shapes.
4. **cuBLASLt**: use BF16 as a simple correctness baseline and an ordinary Hopper
   FP8 configuration for HOP-002. Do not reuse Blackwell FP4 or vector-scale
   descriptors on Hopper. Verify the selected toolkit's support matrix and record
   algorithm IDs/workspace, autotuning and all scale conversions in each run.

These are source-confirmed candidates, not measured winners. The exact candidate
commits are in `sources.lock.json`; retain their licenses if code is later vendored.
Hopper-specific tensor instructions require appropriate architecture targets;
see the pinned CUTLASS README's architecture-accelerated-feature discussion and
[NVIDIA's Hopper guide](https://docs.nvidia.com/cuda/hopper-tuning-guide/index.html).

## Precision contracts to settle first

The pinned model `config.json` declares dynamic FP8, `weight_block_size: [32,32]`,
UE8M0 scales, and FP4 experts. Inspect actual tensor shapes/scales in the index and
shards before choosing kernel layouts; a label of FP8 alone is insufficient.
Only configuration metadata was fetched, not weight shards.

| Path | Storage / decode | Candidate compute and required validation |
| --- | --- | --- |
| Expert weights | Packed E2M1, low nibble = even K, scale groups of 32 in engine paths | Decode to BF16/FP16 or FP8 tiles. Document scale application and overflow; compare all 16 nibbles and all 256 scale bytes, then dot products |
| FP8 dense weights | E4M3 and UE8M0 scales; swizzled views in engine | Match the original block partition. Coarsening scale blocks to fit a library is requantization and needs an independent error budget |
| Compressed KV | `ds_common.cuh`: main KV uses E2M1 + E4M3 scales per 16; index KV uses E2M1 + UE8M0 per 32 | Port both encoding and decoding. The formats are different; preserve row offsets and capture/replay lifetime |
| GEMM/reductions | BF16/FP16/FP8 inputs and FP32 accumulation paths | Record actual intermediate precision and reduction order; tensor-core arithmetic is not automatically bit-identical across architectures |
| LM head / speculative paths | Optional quantized coarse pass plus refinement | Prove token/acceptance behavior and bounds on Hopper or disable explicitly until validated |

E2M1 values without scales are exactly representable in BF16/FP16; a scaled value
is **not** guaranteed to fit FP16/BF16. FP8 conversion can saturate or underflow.
The upstream scale decoder maps `0xff` to zero and `0x00` to `2^-127`; CPU integer
lookup also collapses negative zero. Preserve/document engine compatibility and
separately check desired exceptional-value policy. Global fast math may flush
subnormal intermediates, so exhaustive CPU representation tests alone are not GPU
proof. Define rounding, scale granularity, saturation and invalid-input treatment
before implementing a converter.

## Integration order

Add capability/build selection; isolate native FP4 primitives; reuse BF16 reference
GEMMs; bring up attention/KV and one routed expert; integrate Hopper FP8 candidates;
then optimize grouped MoE and multi-GPU communication. Maintain SM120 regressions
throughout. Use HOP-001/002/003 microbenchmarks before model-scale work, and run
HOP-005 differential checks at each layer of integration. A successful CUDA compile
alone is insufficient to mark any stage supported.
