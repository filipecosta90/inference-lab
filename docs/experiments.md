# Experiment contract

Find the [experiment map](../experiments/README.md) and [shared trial protocol](experiment-protocol.md)
before creating a run. Edit the appropriate `experiments/ID/plan.json` and regenerate
the map with `python3 -m scripts.experiment_catalog --write`. CI checks the inventory,
source pins, required design fields and map consistency. With a clean checkout at
the locked upstream commit, `python3 -m scripts.experiment_catalog --upstream .cache/upstream`
also checks that cited lines exist and verifies the archived evidence checksums.
Line checks establish location only. Read the source before interpreting a claim.

Create a directory per experiment and a separate manifest per run. Plans may
contain unknowns; `status: completed` requires evidence, including for negative
results. A completed experiment is not necessarily a successful optimization.

Use the [GPU performance experiment skill](../skills/inference-lab-gpu-experiments/SKILL.md)
and [design worksheet](performance-method.md), based on the pinned Wafer GPU guide
and CPU measurement discipline. Record the chosen guide revision and primary sources
alongside the hypothesis. Treat source recommendations as hypotheses to test on our
hardware; the guide's inclusion of a kernel is not evidence that it is faster here.

Record: hypothesis and ID; baseline and candidate full Git SHAs; lab commit; model
revision; hardware SKU/count/topology and CPU/RAM; OS/kernel, driver, CUDA, compiler
and library versions; exact commands and inputs/seeds; raw samples and profiles;
correctness reference, tolerances and observed errors; improvement or regression;
GPU-hours, actual total cost/currency and billing evidence; conclusion and next step.
Store the memory search query and links/checksums of its result before execution.

Use the HOP-001 plan as the manifest starting point. Run
`python3 -m scripts.validate_manifest PATH`. For completed runs, additionally use
`--artifact-root LOCAL_ARTIFACT_DIRECTORY` to verify every artifact SHA-256.
Without that flag the validator checks metadata only. It cannot certify scientific
claims, human approval, remote artifact availability or provider bills.

For baseline characterization without an optimization, set baseline and candidate
to the same benchmark commit and label the result as characterization. Never use
the upstream engine commit as the candidate SHA for standalone lab benchmark code.
Record the upstream revision separately. Commit code before running, require clean
source trees, and then commit the result manifest referencing that earlier commit.

## Measurement procedure

1. Complete memory search through `python3 -m scripts.memory search`; record the
   provider, owner/namespace, query and retrieval mode from its JSON envelope.
   Read referenced prior results, including failures. A top-k search is not an
   exhaustive history; search multiple related queries and follow Git evidence.
2. Freeze hypothesis, shapes, seed, correctness thresholds, comparison method and
   budget before measuring. Resolve precision contracts before kernel tuning.
3. Record environment, clocks, power limits, MIG, ECC, competing processes and
   topology. Check capacity; an H200 is not a promise that one GPU holds the model.
4. Warm up allocation, JIT, autotuning and clock ramps separately from timing.
   Keep synchronization placement and byte/FLOP accounting explicit.
5. Save all raw samples, including outliers. Compare matched workloads using
   interleaved baseline/candidate trials. Report sample count, median, dispersion
   and uncertainty; do not claim a small noisy change as a reliable win.
6. Run correctness and sanitizer checks. GPU profiles are separate runs because
   instrumentation changes execution time. Archive ncu/nsys reports with commands.
7. Record actual GPU-hours and cost (including storage, network and billing minima).
   Destroy resources and verify absence in the provider API. Update the manifest
   and Git evidence, then write a concise portable memory referencing that commit.

## Numerical correctness

Separate storage fidelity, kernel arithmetic and model quality. Compare decoded
weights and activations against a CPU reference, then GEMM/reduction outputs,
layer outputs, logits and fixed-prompt end-to-end results. Cover tails, zero-sized
routes, large batches, signed zero, invalid scale bytes, subnormals, extreme scales,
NaN/Inf policy and cancellation. Document FP32 reduction order and BF16/FP16/FP8
rounding. Changing scale granularity is a numerical change, not just repacking.

The CPU scalar implementation upstream is a useful engine-compatibility reference;
it is not automatically an implementation of every standard's exceptional-value
semantics. The pinned source maps UE8M0 byte 255 to zero. Test and document that
choice explicitly rather than silently treating it as standard NaN propagation.

Throughput claims require correctness to pass and comparison against a pinned
baseline. A failed correctness check is a publishable negative result, never a
performance win. Upstream PRs need review of both correctness and performance
evidence before publication.
