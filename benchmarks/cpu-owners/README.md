# BLK-015 | Rank ownership index

[Results](../../experiments/BLK-015/runs/m6-14/results.md) and [source extraction](../../scripts/owner_index.py).
Use Python 3.11+ from the lab root to check all manifest digests, the
two counterexamples, trace counts, timing orders and recalculated summaries.
Earlier failures are expected.

```sh
python3 -m scripts.owner_index --verify experiments/BLK-015/runs/m6-12
python3 -m scripts.owner_index --verify experiments/BLK-015/runs/m6-13
python3 -m scripts.owner_index --verify experiments/BLK-015/runs/m6-14
```

For a fresh run, use a clean lab checkout and the designated memory
backend. Cache the pinned engine and Rust dependencies first.

```sh
git clone --no-checkout https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell.git .cache/upstream
cargo fetch --locked --manifest-path benchmarks/cpu-owners/Cargo.toml
python3 -m scripts.owner_index --output .cache/owner-check
```

Use a new directory each time. If the engine checkout already exists, fetch
the revision in the manifest instead of cloning again. For measured trials,
check out each run's recorded lab commit and follow its reproduction commands.
The runner applies the candidate patch to an isolated copy, extracts both
index implementations and two Rust regressions, and builds offline in a
temporary crate. Neither the engine checkout nor its model files are modified.
