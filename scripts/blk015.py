"""BLK-015 CPU trace verifier and paired runner. Default operation is untimed."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import random
import shutil
import statistics
import subprocess
import sys
import tempfile

from scripts.cpu_checks import AUDITED, ROOT, prepare

CASES = {"nested64": 64, "nested8": 8, "nested32": 32, "disjoint64": 64, "protected64": 64}
SHARED_CASES = {"shared-" + case: cap for case, cap in CASES.items()}
SHARED_CASES.update({"shared-" + case: 64 for case in ("early64", "late64", "mixed64", "tenants64", "short64", "siblings64")})
GUARDED_CASES = {case.replace("shared-", "guarded-"): n for case, n in SHARED_CASES.items()}
GUARDED_CASES.update({"guarded-" + case: 64 for case in ("uniform64", "uniformearly64", "two64")})
GUARDED_QUERIES = (
    "BLK-015 Apple M6 CPU guarded prefix eviction repeated equal length regression",
    "BLK-015 CPU late divergence mixed tenants short prompts guarded performance failures",
)
PAIR_COUNTS = {"pilot": 2, "stability": 6, "paired": 10}
SHARED_QUERIES = (
    "BLK-015 Apple M6 CPU prefix cache common token prefix reuse salt images late divergence regression",
    "BLK-015 stateless ordered longest-first CPU cold-fill regression",
)
ARMS = ("baseline", "candidate")
QUERIES = (
    "BLK-015 Incremental prefix eviction metadata prior findings failures",
    "CPU prefix cache shorter ancestors swap_remove identity eviction regression",
)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write_json(path, obj):
    with path.open("x") as stream:
        json.dump(obj, stream, indent=None if "victims" in obj else 2, allow_nan=False)
        stream.write("\n")


def history(queries=QUERIES):
    # Keep connection credentials out of the Cargo build and worker environments.
    found = []
    for query in queries:
        raw = subprocess.check_output(
            [sys.executable, "-m", "scripts.memory", "search", query], cwd=ROOT
        )
        envelope = json.loads(raw)
        if (envelope.get("query") != query or not envelope.get("provider")
                or envelope.get("provider") == "sqlite"
                or envelope.get("scope") != {"owner": "inference-lab", "namespace": "research"}
                or not isinstance(envelope.get("records"), list)):
            raise ValueError("Expected the designated shared project history")
        found.append(raw)
    return found


def schedule(pairs):
    if pairs not in PAIR_COUNTS.values():
        raise ValueError("Unsupported number of pairs")
    orders = [ARMS, ARMS[::-1]] * (pairs // 2)
    random.Random(17).shuffle(orders)
    return orders


def verify(row, case, arm, oracle=None):
    if (row["arm"], row["case"], row["mutations"]) != (arm, case, 1000):
        raise ValueError("Unexpected workload")
    capacity = (CASES | SHARED_CASES | GUARDED_CASES)[case]
    evictions = (1000 - capacity) // 2
    victims, survivors = row["victims"], row["survivors"]
    if (len(victims) != evictions or len(survivors) != capacity
            or any(type(i) is not int for i in victims + survivors)
            or sorted(victims + survivors) != list(range(evictions + capacity))
            or any(v >= capacity + i for i, v in enumerate(victims))):
        raise ValueError("Invalid snapshot identities or eviction order")
    if arm == "check":
        if "elapsed_ns" in row or not 0 < row["peak_logical_bytes"] <= 16 * 1024**3:
            raise ValueError("Invalid untimed check or capacity")
    elif (type(row["elapsed_ns"]) is not int or row["elapsed_ns"] <= 0
          or victims != oracle["victims"] or survivors != oracle["survivors"]):
        raise ValueError("Invalid duration or disagreement with the verified trace")


def summary(pairs):
    if len(pairs) != 10:
        raise ValueError("Incomplete series")
    ratios = sorted(p["baseline"] / p["candidate"] for p in pairs)
    return {"median_ratio": statistics.median(ratios), "interval": [ratios[1], ratios[-2]]}


def run_series(worker, output, cases, mode):
    if mode not in ("check", *PAIR_COUNTS):
        raise ValueError("Unknown BLK-015 mode")
    checked = {}
    for case in cases:
        row = worker(case, "check")
        write_json(output / f"{case}-check.json", row)
        verify(row, case, "check")
        checked[case] = row
        print(f"{case} verified {len(row['victims'])} evictions, "
              f"{len(row['survivors'])} survivors, peak logical bytes {row['peak_logical_bytes']}",
              flush=True)
    if mode == "check":
        return
    results = {}
    order = schedule(PAIR_COUNTS[mode])
    write_json(output / "schedule.json", order)
    for case in cases:
        samples = []
        for i, arms in enumerate(order):
            pair = {}
            for arm in arms:
                row = worker(case, arm)
                write_json(output / f"{case}-{i:02}-{arm}.json", row)
                verify(row, case, arm, checked[case])
                pair[arm] = row["elapsed_ns"]
            samples.append(pair)
        results[case] = {"pairs_ns": samples}
        if mode == "paired":
            results[case].update(summary(samples))
    write_json(output / "timings.json", results)


def run(args, output, *, cases=CASES, queries=QUERIES, series=run_series, setup=prepare):
    lookups = []
    dirty = bool(subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT))
    if args.mode != "check":
        lookups = history(queries)
        if dirty:
            raise ValueError("Timing requires a clean source tree")
    output.mkdir(parents=True, mode=0o700, exist_ok=False)
    for i, raw in enumerate(lookups):
        (output / f"memory-{i}.json").write_bytes(raw)
    cargo = shutil.which("cargo") or str(Path.home() / ".cargo/bin/cargo")
    rustc = shutil.which("rustc") or str(Path(cargo).with_name("rustc"))
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("IRIS_", "LAB_MEMORY_", "AGENT_MEMORY_"))}
    with tempfile.TemporaryDirectory(prefix="blk015-") as work:
        crate = Path(work) / "cpu"
        revision = setup(args.upstream, crate) or AUDITED
        target = Path(work) / "target"
        subprocess.run([cargo, "build", "--release", "--locked", "--offline",
                        "--target-dir", target, "--bin", "inference-lab-cpu"],
                       cwd=crate, env=env, check=True)
        executable = target / "release/inference-lab-cpu"
        write_json(output / "context.json", {
            "mode": args.mode, "upstream": revision,
            "lab_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
            "binary_sha256": sha(executable.read_bytes()), "platform": platform.platform(),
            "compiler": subprocess.check_output([rustc, "-Vv"], text=True, env=env, cwd=crate),
            "cargo": subprocess.check_output([cargo, "-V"], text=True, env=env, cwd=crate).strip(),
            "dirty": dirty,
            "recorded_at": datetime.now(timezone.utc).isoformat(),
            "cases": cases, "memory_searches": [sha(raw) for raw in lookups],
        })

        def worker(case, arm):
            return json.loads(subprocess.check_output([executable, case, arm], env=env, cwd=crate))

        series(worker, output, cases, args.mode)
    write_json(output / "checksums.json", {p.name: sha(p.read_bytes()) for p in sorted(output.iterdir())})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upstream", type=Path, default=ROOT / ".cache/upstream")
    parser.add_argument("--mode", choices=["check", *PAIR_COUNTS], default="check")
    parser.add_argument("--output", type=Path, help="New evidence directory, required for timing")
    parser.add_argument("--variant", choices=["eager", "shared", "guarded"], default="eager")
    args = parser.parse_args()
    settings = dict(cases=SHARED_CASES, queries=SHARED_QUERIES) if args.variant == "shared" else {}
    if args.variant == "guarded":
        settings = dict(cases=GUARDED_CASES, queries=GUARDED_QUERIES)
    if args.mode != "check" and not args.output:
        parser.error("Provide a new private --output directory for measured runs")
    try:
        if args.output:
            run(args, args.output, **settings)
        else:
            with tempfile.TemporaryDirectory() as work:
                run(args, Path(work) / "checks", **settings)
    except (OSError, KeyError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"BLK-015 stopped. {error}\n")


if __name__ == "__main__":
    main()
