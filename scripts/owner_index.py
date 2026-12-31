"""BLK-015. Extract and check the rank-local L1 ownership index without CUDA."""

import argparse
import json
from pathlib import Path
import shutil
from statistics import median
import subprocess
from tempfile import TemporaryDirectory

from scripts.blk015 import ARMS, ROOT, history, schedule, sha, summary, write_json

ENGINE = "cdcab95dee10a9967e44dd9f575060e669bbf741"
TARGET = "crates/ds-engine/src/model/prefix_cache.rs"
QUERIES = (
    "BLK-015 DP routing owner eviction flat slot Apple M6 CPU sparse rank miss regression",
    "BLK-015 first block misses short prompt regression CPU prefix owner index failures rank",
)


CASES = {"empty": 4096, "drained": 4096, "sparse": 4096, "small-miss": 4096, "miss": 512, "salt": 512,
         "wide-miss": 128, "short": 256, "shared": 8, "deep": 8, "update": 512, "middle-update": 512, "long-update": 8}


def analyze(raw):
    if set(raw) != set(CASES):
        raise ValueError("Unexpected cases")
    results = {}
    for case, batch in CASES.items():
        pairs = []
        expectation = [0] * 16
        if case in ("short", "shared", "deep"):
            expectation[:4] = [32704 if case == "deep" else 64] * 4
        if case.endswith("update"):
            expectation[3] = 32704 if case == "long-update" else 448
        for row, order in zip(raw[case], schedule(10), strict=True):
            if (row["case"] != case or row["reverse"] != (order != ARMS) or row["batch"] != batch
                    or row["decision"] != expectation):
                raise ValueError("Order, batch or decision mismatch")
            pair = {}
            for arm, times in zip(ARMS, row["ns"], strict=True):
                if len(times) != 30 or not all(type(t) is int and t > 0 for t in times):
                    raise ValueError("Invalid timing")
                pair[arm] = median((a + b) / (2 * batch) for a, b in zip(times[::2], times[1::2]))
            pairs.append(pair)
        results[case] = dict(**summary(pairs), pairs_ns=pairs,
                             median_ns={a: median(p[a] for p in pairs) for a in ARMS})
    return results


def prepare(repo, crate):
    shutil.copytree(ROOT / "benchmarks/cpu-owners", crate, ignore=shutil.ignore_patterns("target"))
    path = crate / TARGET
    path.parent.mkdir(parents=True)
    original = subprocess.check_output(["git", "-C", repo, "show", f"{ENGINE}:{TARGET}"], text=True)
    path.write_text(original)
    subprocess.run(["git", "apply", "--whitespace=error", "flat.patch"], cwd=crate, check=True)
    changed = path.read_text()
    if changed.count("idx.register(") != 2 or changed.count("idx.unregister(self.ep_rank, victim_idx, self.prefix_cache.len())") != 1:
        raise ValueError("Check snapshot insertion and eviction sites")
    for name, source in [("baseline", original), ("slots", changed)]:
        code = source[source.index("const L1_HASH_BLK:"):source.index("impl PrefixSnapshot {")]
        if name == "slots":
            tests = source[source.index("    #[test]\n    fn l1_owners_follow"):
                           source.index("    /// Build a deterministic synthetic bounce")]
            code += "#[cfg(test)]\nmod tests {\n" + tests + "}\n"
        (crate / "src" / f"{name}.rs").write_text(code)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upstream", type=Path, default=ROOT / ".cache/upstream")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--paired", action="store_true")
    args = parser.parse_args()
    dirty = bool(subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT))
    if args.paired and dirty:
        parser.error("Clean source required for timings")
    prior = history(QUERIES)
    args.output.mkdir(parents=True, exist_ok=False)
    for i, raw in enumerate(prior):
        (args.output / f"memory-{i}.json").write_bytes(raw)
    cargo = shutil.which("cargo") or Path.home() / ".cargo/bin/cargo"
    with TemporaryDirectory() as work:
        crate = Path(work) / "owners"
        prepare(args.upstream, crate)
        flags = ["--release", "--offline", "--locked"]
        subprocess.run([cargo, "test", *flags], cwd=crate, check=True)
        subprocess.run([cargo, "build", *flags], cwd=crate, check=True)
        exe = crate / "target/release/inference-lab-owners"
        raw = subprocess.check_output([exe], cwd=crate)
        print(raw.decode())
        write_json(args.output / "observations.json", [json.loads(row) for row in raw.splitlines()])
        write_json(args.output / "source.json", dict(
            upstream=ENGINE, lab=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
            dirty=dirty,
            binary=sha(exe.read_bytes()),
            modules={name: sha((crate / "src" / name).read_bytes())
                     for name in ("main.rs", "baseline.rs", "slots.rs", "timing.rs")}))

        if args.paired:
            readings = {}
            for case in CASES:
                readings[case] = [json.loads(subprocess.check_output(
                    [exe, case, "abba" if order == ARMS else "baab"], cwd=crate))
                    for order in schedule(10)]
            write_json(args.output / "samples.json", readings)
            write_json(args.output / "summary.json", analyze(readings))


if __name__ == "__main__":
    main()
