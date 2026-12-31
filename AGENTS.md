# Research agent instructions

Read README.md, docs/experiments.md and docs/memory.md before research.

For GPU experiment design and review, use
[inference-lab-gpu-experiments](skills/inference-lab-gpu-experiments/SKILL.md).
It applies the pinned Wafer GPU performance guide and the CPU evidence workflow;
read `docs/performance-method.md` for the HOP source map and design worksheet.
Any agent runtime can read this project skill directly. It does not depend on Iris
or on a particular model, and does not authorize GPU provisioning.

- Search the configured shared memory backend through `python3 -m scripts.memory search`
  for the experiment ID, hypothesis, hardware and related failures
  before starting a new research experiment. Record the query and returned evidence
  references in the manifest. An unavailable service is a blocked gate, not an empty
  search. Scaffold, documentation and CPU tooling preparation may continue.
- Keep agent identity and memory provider separate. Any agent runtime uses the same
  versioned JSON contract. Iris is the initial shared-service adapter, not an engine
  dependency. Never silently fall back to an empty local store during an outage.
- Git is canonical. Memory entries must link immutable commits and artifact SHA-256
  checksums; never promote an unsupported memory claim into a result.
- Preserve the upstream Rust/CUDA engine. Look for an existing compatible kernel
  before writing a replacement. Pin every external source and model revision.
- Explicitly record quantization, scale layout, rounding, saturation, exceptional
  values, accumulation precision and tolerance for every conversion.
- Publish regressions and failed hypotheses. Correctness has priority over speed.
- Code, documentation and CPU-only tests may be prepared autonomously.
- GPU provisioning requires explicit human approval naming provider, European
  region, instance type/count, maximum duration and total expenditure. Before any
  provisioning, implement and validate cleanup and an independent expiry watchdog.
- Do not publish upstream PRs until correctness and performance evidence is reviewed.
- Keep keys outside Git and logs. Use distinct credentials for each agent. Verify
  residency, TLS and actual access scopes before sending project data to a service.
- Do not infer approval from a price estimate, a plan file, a passing validator or
  elapsed time. No infrastructure apply or paid-resource creation is wired into CI.

CPU checks: `python3 -m unittest discover -s tests -v` and
`python3 -m scripts.experiment_catalog`. See `experiments/README.md` for prior trials.
CUDA code must be labeled unvalidated until compiled and run on the target hardware.
