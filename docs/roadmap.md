# Research roadmap

## P0 bootstrap

- [x] Create a fresh local scaffold (user clarified that no repository/bundle exists).
- [x] Publish public Apache-2.0 repository and verify remote contents.
- [x] Run the initial 29-test bootstrap suite; retain its immutable validation evidence.
- [x] Introduce an agent/provider-neutral memory contract and Iris/SQLite adapters
  with cross-agent retrieval, isolation, replay and failure-path tests.
- [ ] Provision Redis Iris, verify European residency and access scopes, issue three
  independent credentials and live-test cross-agent shared memory.
- [x] Resolve upstream, checkpoint and kernel-candidate revisions.
- [x] Prepare source-level Hopper dependency inventory and reuse candidates.
- [x] Pin the Wafer GPU guide and CPU companion; map their guidance to HOP-001..010
  and provide a reusable, agent-independent experiment skill.
- [ ] Compile and validate microbenchmarks before requesting GPU rental.

## Experiment sequence and acceptance

| ID | Hypothesis / comparison | Evidence needed before integration |
| --- | --- | --- |
| HOP-001 | Large copies are bandwidth-bound; launch costs matter for small kernels | Raw event timings above L2 size, correct full copy, separately labeled host submission and synchronized latency |
| HOP-002 | Existing Hopper GEMM can provide a useful FP8 baseline | cuBLASLt vs CUTLASS on actual per-expert shapes; scale granularity held constant or conversion error separately measured |
| HOP-003 | On-the-fly E2M1 decode avoids BF16 expansion traffic | Unpack-only and fused compute vs predecode baseline; exhaustive nibble tests, extreme scales, end-to-end conversion cost |
| HOP-004 | TMA/WGMMA improve sufficiently large grouped MoE batches | Existing DeepGEMM/CUTLASS comparison, routing skew, empty experts, asynchronous synchronization correctness |
| HOP-005 | The SM90 path satisfies a declared numerical contract | SM120 and CPU golden artifacts at pinned revisions; layer/logit error and repeatability; tolerances approved before measurement |
| HOP-006 | Explicit transfer overlap helps Engram on PCIe Hopper | Pinned/pageable memory, NUMA placement, H2D/D2H and host capacity; no assumption of Grace coherence |
| HOP-007 | Graph replay reduces small-kernel scheduling overhead | Eager vs capture/replay at fixed work; stable pointer ownership, no hidden host/device sync, graph correctness |
| HOP-008 | Available NVLink improves collectives | Verified physical topology, transport selection, sizes/counts, correctness at non-power-of-two GPU counts |
| HOP-009 | A capability-dispatched backend preserves existing behavior | SM90 integration plus SM120 regression suite; explicit unsupported-path errors, build artifact separation |
| HOP-010 | Kernel gains survive full-model execution | H200 host/GPU capacity plan, fixed prompts/seeds, TTFT/TPOT/throughput/latency distributions, quality and total cost |

HOP-005 correctness work starts alongside HOP-002/003, not after optimization.
HOP-008 requires suitable multi-GPU hardware; a rented H100 does not imply NVLink.
HOP-010 must budget weights, Engram host tables, KV cache, runtime buffers and
conversion workspaces before selecting instance count.

## Shared memory evaluation

Later, compare matched research tasks with and without retrieval. Track duplicate
experiments avoided, retrieval latency, token usage, wall time and actual model/
infrastructure cost. Hold agent/model versions and task difficulty constant; record
incorrect retrieval and negative results as well as savings. Git evidence remains
the reference regardless of which arm uses Iris.
