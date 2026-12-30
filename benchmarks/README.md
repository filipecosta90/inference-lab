# HOP-001 microbenchmark

Prepared CUDA source, **not compiled or GPU-tested yet**. This harness measures
effective read+write copy bandwidth and three separately named launch measurements.
It is a characterization baseline, not a claimed optimal HBM kernel. No model
weights or inference-engine build are needed. No provisioning occurs in this code.

Before execution: search the configured shared memory backend, commit clean source, finish the experiment manifest,
and obtain the explicit GPU approval described in `infra/README.md`. Arrange tested
resource cleanup independently of the benchmark process. Compile on an existing
CUDA development host before rental when available; the bootstrap host has no nvcc.

On approved Linux Hopper hardware:

```sh
mkdir -p build artifacts/HOP-001
nvcc -O3 -std=c++17 -arch=sm_90 benchmarks/hop001.cu -o build/hop001
git rev-parse HEAD > artifacts/HOP-001/lab-commit.txt
git status --porcelain > artifacts/HOP-001/source-status.txt
nvcc --version > artifacts/HOP-001/nvcc.txt
nvidia-smi -q > artifacts/HOP-001/nvidia-smi.txt
nvidia-smi topo -m > artifacts/HOP-001/topology.txt
uname -a > artifacts/HOP-001/kernel.txt
lscpu > artifacts/HOP-001/cpu.txt
free -b > artifacts/HOP-001/ram.txt
CUDA_VISIBLE_DEVICES=0 ./build/hop001 > artifacts/HOP-001/raw.jsonl
```

Check exit codes; a partial output file is not a successful result. Require an
empty source-status file. Capture exact host compiler/toolkit versions and compiler
output. All 30 raw copy and 30 launch samples are retained; do not remove outliers.
The 256 MiB source and destination exceed the device's L2 capacity (runtime guard).
Effective GB/s counts **both** reads and writes: `2 * buffer_bytes / seconds / 1e9`.
This is not a measurement of DRAM counters; cache effects, write policy and the
simple scalar copy kernel influence it. Use Nsight Compute DRAM metrics separately.

Host enqueue time includes driver submission and possible queue backpressure.
The stream batch metric includes gaps if the GPU catches up with the host.
Launch+sync latency includes synchronization. None is claimed to isolate physical
hardware launch latency. Full-buffer integer comparison checks copy correctness;
CUDA API/launch/synchronization errors fail execution.

Separate instrumented runs, subject to profiler permissions on the rented instance:

```sh
compute-sanitizer --tool memcheck ./build/hop001
nsys profile --trace=cuda,nvtx,osrt --output=artifacts/HOP-001/timeline ./build/hop001
ncu --set basic --target-processes all --kernel-name regex:copy_words --launch-skip 20 --launch-count 1 --export artifacts/HOP-001/copy ./build/hop001
```

Record profiler versions and failures. Do not mix profiled timings into the primary
samples. Hash every artifact using SHA-256, store the exact command and upload URI
in the run manifest, then verify checksums with `--artifact-root`. Write a summary
with median, dispersion and uncertainty from raw samples. Use additional process
repetitions and matched baseline/candidate order when studying a change.

HOP-002/003 microbenchmarks remain to be implemented after scale contracts and
kernel reuse decisions; see `docs/hopper-port.md` and `docs/roadmap.md`.
