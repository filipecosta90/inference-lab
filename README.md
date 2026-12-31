# Inference Lab

An open-source laboratory for autonomous LLM inference performance research.
Experiments must be reproducible, numerically correct, and useful to upstream
projects. Negative results are first-class research outputs.

The first project extends the native Rust/CUDA
[DeepSeek V4.1 Flash engine](https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell)
from NVIDIA Blackwell SM120 to Hopper SM90. We preserve the engine and its Rust
interfaces; we do not build a replacement inference stack. Hopper has no native
Blackwell FP4 Tensor Core path. Every precision conversion needs an explicit
contract and validation.

## Status

Fresh scaffold created and published on 2026-12-30 at
[filipecosta90/inference-lab](https://github.com/filipecosta90/inference-lab).
The previously described bundle and bootstrap
commit were unavailable; this repository does **not** claim to contain their
17 files or their reported ten passing tests.

- Upstream, model, and kernel-candidate revisions are pinned in [sources.lock.json](sources.lock.json).
- The initial 29-test bootstrap suite passed locally; [raw validation logs and checksums](docs/validation/2026-12-30/report.json)
  reference the exact tested source commit. An initial source audit and a HOP-001 CUDA benchmark are included.
- CUDA compilation and Hopper execution have **not** been validated.
- A [packed-expert Hopper design](docs/designs/hopper-moe.md) traces the original
  dispatch and precision paths, evaluates reuse candidates and supplies CPU format
  checks plus a storage/traffic model. It does not claim a GPU speedup.
- The [original SM120 optimization plan](docs/designs/blackwell.md) targets
  routing-aware MoE dispatch, existing tile/load variants, optional NVFP4 arithmetic
  and remaining pipeline stalls. Its scale-conversion guard is CPU-tested; GPU
  optimization and measurements are pending.
- The [KV-cache review](docs/designs/kv-cache.md) confirms existing compressed,
  paged and shared-prefix caching; it prioritizes failure-path checks, tier
  promotion costs and export/restore overlap, with an independent Astra 6.3 review.
- [BLK-015 CPU measurements](experiments/BLK-015/results.md) measured an 8.54×
  median speed ratio for guarded ancestor selection on the 64-snapshot nested
  trace. The [local Rust patch](experiments/BLK-015/runs/m6-05/prefix-policy.patch)
  includes a regression test. Full-engine and server tests are pending.
- [Committed project history](docs/memory.md) supports explicit offline searches.
  Redis Iris remains unprovisioned. No GPU has been rented or benchmarked.
  CPU metadata timings do not establish an inference speedup.

## Start locally

Python 3.11+ is sufficient; CPU tooling has no third-party dependencies.

```sh
python3 -m unittest discover -s tests -v
python3 -m scripts.experiment_catalog
python3 -m scripts.mxfp4_reference
python3 -m scripts.verify_sources
```

The last command checks remote immutable revisions and the small model configuration;
it downloads no weights. Read [the Hopper audit](docs/hopper-port.md),
[experiment rules](docs/experiments.md), [memory setup](docs/memory.md),
and [infrastructure gates](infra/README.md) before starting research.

With Rust and the pinned engine checkout, run `python3 -m scripts.cpu_checks`
for [host-side KV failure injection and eviction checks](benchmarks/cpu/README.md).
The harness builds in a temporary directory, uses simulated transfers and needs
neither a GPU nor checkpoint weights.
It also checks the pinned scalar MXFP4 dot products against independent fixtures.
Run `python3 -m scripts.blk015` for the five untimed prefix eviction traces
after the initial Cargo dependency fetch.

GPU experiment design uses the pinned
[Wafer GPU performance guide](https://github.com/wafer-ai/gpu-perf-engineering-resources/tree/6cf8984ebf70b054bffa5fc418b5325bb0592897),
the GPU counterpart linked by our CPU performance repository. Use the
[project experiment skill](skills/inference-lab-gpu-experiments/SKILL.md) and
[HOP source map/design worksheet](docs/performance-method.md) when planning or
reviewing experiments. These guide the native Rust/CUDA work; they are not new
inference-engine dependencies.

## Agent memory

Codex, Claude Code, Mistral Vibe and future runtimes use the same JSON CLI:
`python3 -m scripts.memory search QUERY` and `python3 -m scripts.memory record FILE`.
Versioned evidence records, shared owner/namespace scoping and author attribution
are independent of providers. Git searches checksummed local history, SQLite
supports local adapter tests and Iris is the initial service adapter. There is no automatic fallback.
See [the memory contract and setup](docs/memory.md) for portability and limitations.
The expanded CPU suite covers all three adapters, cross-agent access, scope isolation,
portable replay and failure handling. Iris transport tests use a mock service.

## Research queue

The [26-experiment map](experiments/README.md) connects 16 original Blackwell
and 10 Hopper designs to the author's benchmarks, negative results and code.
Each ID links to a manifest with the proposed comparison, primary workload,
measurement boundary and correctness checks. Start with the
[prior trials and decision rules](docs/experiment-protocol.md). All 23 Astra 6.3
reviewers [agreed on the revised plans](docs/plan-review.md). The BLK-015 CPU follow-ups are
linked above. GPU validation remains pending.

| ID | Experiment | State |
| --- | --- | --- |
| HOP-001 | HBM bandwidth and kernel launch latency | CUDA source prepared; GPU validation pending |
| HOP-002 | FP8 GEMM: cuBLASLt vs CUTLASS | Planned |
| HOP-003 | Fused MXFP4 unpacking and computation | Source-linked design and CPU format/byte tooling prepared |
| HOP-004 | SM90 TMA/WGMMA MoE kernels | Planned |
| HOP-005 | Numerical correctness: SM90 vs SM120 | Planned |
| HOP-006 | Engram and CPU/GPU data transfers | Planned |
| HOP-007 | CUDA Graphs and launch overhead | Planned |
| HOP-008 | NVLink collectives | Planned; topology must be verified |
| HOP-009 | Hopper backend integration | Planned |
| HOP-010 | Full-model inference benchmarks | Planned; H200 capacity plan required |

See [the roadmap](docs/roadmap.md) for acceptance gates. Operational memory uses an
agent- and provider-neutral contract, initially backed by Redis Iris. A local SQLite
adapter supports explicit development/testing; Git commits and checksummed artifacts
remain the scientific record.

Blackwell work also aims to improve the existing SM120 engine. The first
[performance experiment plan](experiments/BLK-002/plan.json) compares its existing
MoE dispatch/tile/load variants before adding a routing-aware selector. SM100/SM103
support is a separate secondary track, not a substitute for SM120 optimization.

## Stack and scope

OVHcloud European hourly GPU instances; H100 for initial kernels and H200 hardware
for full-model validation. The suggested €2.80/hour H100 price is an **unverified
planning estimate**, not a quote or spending authorization. Orchestration uses
Orca with Codex, Claude Code and Mistral Vibe. Profiling uses Nsight Compute,
Nsight Systems, perf and eBPF. Infrastructure will use OpenTofu and artifacts will
use OVHcloud Object Storage after access, region and cost review.

Longer term: Blackwell, AMD ROCm, Apple Silicon/MLX, Mistral models, and controlled
measurements of whether Iris reduces duplicate research, tokens and agent costs.

## License

Apache-2.0 for original laboratory code and documentation; see [LICENSE](LICENSE).
Referenced engines, models and kernel libraries retain their own licenses.
No model weights or third-party kernel code are vendored here.
