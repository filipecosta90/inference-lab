"""BLK-015 exploratory CPU comparison across eviction frequencies and prompt families."""

import argparse
import gzip
from itertools import permutations
import json
from pathlib import Path
import random
from statistics import median

from scripts.blk015 import AUDITED, ROOT, run, sha, write_json
from scripts.validate_manifest import validate
from scripts.verify_blk015 import read_archive, require

QUERIES = (
    "BLK-015 Apple M6 CPU cold fills sparse eviction index low turnover regression",
    "BLK-015 Apple M6 CPU longest-first scan sparse eviction regression late divergence",
)
CASES = {f"nested-{n}": n for n in (0, 1, 4, 16, 64)}
CASES.update({"disjoint-64": 64, "branches-16": 16, "late-16": 16})
ARMS = ("scan", "eager", "ordered")


def schedule():
    orders = [list(order) for order in permutations(ARMS)]
    random.Random(211).shuffle(orders)
    return orders


def verify(row, case, arm, oracle=None):
    n = CASES[case]
    require((case, arm) == (row["case"], row["arm"]), "wrong case or arm")
    victims, survivors = row["victims"], row["survivors"]
    require(len(victims) == n and len(survivors) == 64
            and all(type(v) is int for v in victims + survivors)
            and sorted(victims + survivors) == list(range(64+n))
            and all(v < 64+i for i, v in enumerate(victims)), "bad snapshot identities")
    if arm == "check":
        require(0 < row["peak_logical_bytes"] <= 16 * 1024**3 and "samples_ns" not in row,
                "invalid logical charge or timed oracle")
        return
    require(victims == oracle["victims"] and survivors == oracle["survivors"], "oracle mismatch")
    batches = 16 if n == 0 or case.startswith("disjoint-") else 1
    require(len(row["samples_ns"]) == batches and all(type(t) is int and t > 0
            for t in row["samples_ns"]), "missing or invalid durations")


def collect(worker, output, cases, mode):
    def sample(case, arm, label, oracle=None):
        row = worker("turnover:" + case, arm)
        write_json(output / f"{case}-{label}.json", row)
        verify(row, case, arm, oracle)
        return row

    refs = {case: sample(case, "check", "check") for case in cases}
    print("All lifecycle checks passed", flush=True)
    if mode == "check":
        return
    require(mode == "explore", "unexpected stage")
    write_json(output / "schedule.json", schedule())
    for i, order in enumerate(schedule()):
        for case in cases:
            for arm in order:
                sample(case, arm, f"{i}-{arm}", refs[case])
        print(f"Finished block {i+1}", flush=True)


def analyze(raw):
    digests = json.loads(raw["checksums.json"])
    require(digests == {name: sha(value.encode()) for name, value in raw.items()
                        if name != "checksums.json"}, "raw checksum mismatch")
    data = {key: json.loads(value) for key, value in raw.items()}
    ctx = data.pop("context.json")
    require(ctx["mode"] == "explore" and ctx["cases"] == CASES and not ctx["dirty"]
            and ctx["upstream"] == AUDITED, "source or case mismatch")
    require(data.pop("schedule.json") == schedule(), "wrong order")
    for i, query in enumerate(QUERIES):
        name = f"memory-{i}.json"
        search = data.pop(name)
        require(search["query"] == query and digests[name] == ctx["memory_searches"][i],
                "wrong history")
    result = {}
    for case in CASES:
        ref = data.pop(f"{case}-check.json")
        verify(ref, case, "check")
        blocks = []
        for i, order in enumerate(schedule()):
            times = {}
            for arm in order:
                row = data.pop(f"{case}-{i}-{arm}.json")
                verify(row, case, arm, ref)
                times[arm] = median(row["samples_ns"]) / 1000
            blocks.append(times)
        result[case] = {
            "blocks_us": blocks,
            "median_us": {arm: median(b[arm] for b in blocks) for arm in ARMS},
            "ratio": {arm: median(b["scan"]/b[arm] for b in blocks) for arm in ARMS[1:]},
            "peak_logical_bytes": ref["peak_logical_bytes"],
        }
    require(list(data) == ["checksums.json"], "unexpected receipts")
    return result


def verify_run(folder):
    doc = json.loads((folder / "manifest.json").read_text())
    errors = validate(doc, folder)
    require(not errors, str(errors))
    raw = read_archive(folder / "raw.json.gz")
    ctx = json.loads(raw["context.json"])
    require(ctx["lab_commit"] == doc["lab_commit"] == doc["baseline_commit"] == doc["candidate_commit"]
            and doc["design"]["binary"] == ctx["binary_sha256"], "build mismatch")
    computed = analyze(raw)
    require(computed == json.loads((folder / "summary.json").read_text()), "summary differs")
    for name in ("context.json", "memory-0.json", "memory-1.json"):
        require((folder / name).read_text() == raw[name], "extracted context differs")
    checks = {case: json.loads(raw[f"{case}-check.json"]) for case in CASES}
    require(checks == json.loads((folder / "checks.json").read_text()), "extracted checks differ")
    return computed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upstream", type=Path, default=ROOT / ".cache/upstream")
    parser.add_argument("--mode", choices=["check", "explore"], default="check")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--verify", type=Path)
    args = parser.parse_args()
    if args.verify:
        verify_run(args.verify)
        print("Verified turnover receipts and summary")
        return
    if not args.output:
        parser.error("--output requires a new directory")
    run(args, args.output, cases=CASES, queries=QUERIES, series=collect)
    if args.mode == "explore":
        raw = {p.name: p.read_text() for p in sorted(args.output.iterdir())}
        result = analyze(raw)
        (args.output / "raw.json.gz").write_bytes(gzip.compress(json.dumps(raw).encode(), mtime=0))
        write_json(args.output / "summary.json", result)


if __name__ == "__main__":
    main()
