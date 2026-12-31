"""BLK-015. Compare L1 restore with upstream's 192-token ring and budgeted snapshots."""

import argparse
import gzip
import json
from pathlib import Path
from statistics import median

from scripts.blk015 import ARMS, ROOT, run, schedule, sha, summary, write_json
from scripts.check_restore_patches import ENGINE, prepare_current
from scripts.validate_manifest import validate
from scripts.verify_blk015 import read_archive, require

QUERIES = (
    "BLK-015 Apple M6 CPU 192 ring restore consecutive pruning cache occupancy 16 GiB 23 slots",
    "BLK-015 first token short miss regressions same tenant replay order",
)
MISSES = tuple(f"{name}-{size}" for size in (23, 64) for name in ("first", "early", "tenant"))
PRIMARY = "middle-23"
CASES = {case: int(case.split("-")[1]) for case in (
    PRIMARY, "branches-23", "tail-23", "branches-8", "repeat-23", "ascending-23", "descending-23", "late-23",
    "turnover-40", "mixed-64", "sparse-64", "replay-23", *MISSES)}
STAGES = {"noise": MISSES, "paired": tuple(CASES)}
LIMIT = 16 * 1024**3


def check_state(row, case):
    count = CASES[case]
    family = case.split("-")[0]
    slots = row["rows"]
    require(row["case"] == case and row["order"] == "check" and row["samples"] == [[], []],
            "wrong oracle")
    require(0 < len(slots) <= 64 and
            sorted(row["victims"] + [s[0] for s in slots]) == list(range(count)), "missing slots")
    require(bool(row["victims"]) == (family in ("turnover", "mixed")), "unexpected eviction")
    require(sum(s[3] for s in slots) == row["used"] <= row["peak"] <= LIMIT, "over budget")
    best = [-1, 0, False, False]
    for slot, (i, n, blocks, charge) in enumerate(slots):
        sparse = family in ("sparse", "replay") or case in MISSES and count == 64
        require(0 < n <= 32768 and blocks == (min(32, n // 128) if sparse else n // 128),
                "bad window coverage")
        require(charge == 40 * (192 + 128 * blocks) * 528 + 6 * 32 * 512 * 4
                + (3 * (n // 2) + n) * 356, "incorrect logical charge")
        # Independent oracle for these text-only patterns, using the known divergence.
        if case in MISSES:
            continue
        shared = min(n, 32767)
        if family == "late":
            shared = n - 8
        elif family == "replay":
            shared = n - 96
        elif (family in ("branches", "middle", "tail", "repeat", "turnover", "mixed", "sparse")
              and i % 4 and not (family == "repeat" and i == count // 2)):
            shared = n // 2
        exact = shared == n
        length = shared if exact else shared & ~1
        replay = not exact and length > 128 * blocks and length < n - 64
        if replay:
            length = max(length - 128, 128 * blocks)
            replay = length > 128 * blocks
        if length > best[1] or (length == best[1] and exact and not best[2]):
            best = [slot, length, exact, replay]
    require(row["decision"] == best, "restore mismatch")
    batch = (8192 if count == 23 else 4096) if case in MISSES else (8 if count == 8 else 2)
    require(row["batch"] == batch, "wrong batch")


def order_for(stage, arms):
    order = "ax" if stage == "noise" else "ab"
    return order if arms == ARMS else order[::-1]


def collect(worker, output, cases, mode):
    for case in cases:
        row = worker("occupancy:" + case, "check")
        write_json(output / f"{case}.json", row)
        check_state(row, case)
        print(case, len(row["rows"]), "slots", row["used"], "bytes", row["decision"], flush=True)
    if mode == "check":
        return
    for stage, names in STAGES.items():
        for case in names:
            for i, arms in enumerate(schedule(10)):
                row = worker("occupancy:" + case, order_for(stage, arms))
                write_json(output / f"{stage}-{case}-{i}.json", row)
        print(stage, "complete", flush=True)


def analyze(raw):
    hashes = json.loads(raw["checksums.json"])
    require(hashes == {k: sha(v.encode()) for k, v in raw.items() if k != "checksums.json"},
            "raw checksum mismatch")
    data = {k: json.loads(raw[k]) for k in hashes}
    ctx = data.pop("context.json")
    require(ctx["mode"] == "paired" and ctx["upstream"] == ENGINE and ctx["cases"] == CASES
            and not ctx["dirty"], "unverified source")
    for i, query in enumerate(QUERIES):
        name = f"memory-{i}.json"
        require(data.pop(name)["query"] == query and hashes[name] == ctx["memory_searches"][i],
                "prior search mismatch")
    refs = {case: data.pop(f"{case}.json") for case in CASES}
    for case, ref in refs.items():
        check_state(ref, case)
    results = {}
    for stage, names in STAGES.items():
        results[stage] = {}
        for case in names:
            ref = refs[case]
            pairs = []
            for i, arms in enumerate(schedule(10)):
                key = f"{stage}-{case}-{i}.json"
                require(key in data, "missing pair")
                row = data.pop(key)
                samples = row["samples"]
                require(row == dict(ref, samples=samples, order=order_for(stage, arms)),
                        "state or order mismatch")
                require(len(samples) == 2 and all(len(s) == 30 and all(type(t) is int and t > 0
                        for t in s) for s in samples), "invalid timings")
                pairs.append({arm: median(s) / ref["batch"] for arm, s in zip(ARMS, samples)})
            ratios = [p["baseline"] / p["candidate"] for p in pairs]
            ab = median(r for r, arms in zip(ratios, schedule(10)) if arms == ARMS)
            ba = median(r for r, arms in zip(ratios, schedule(10)) if arms != ARMS)
            order, drift = ab / ba, median(ratios[5:]) / median(ratios[:5])
            stats = summary(pairs)
            low = stats["interval"][0]
            speed = low > 1.05 if case == PRIMARY else low >= 1 / 1.02
            results[stage][case] = dict(
                **stats, ratios=ratios, order_ratio=order, drift_ratio=drift,
                passed=speed and 0.90 <= order <= 1.10 and 0.90 <= drift <= 1.10,
                median_ns={a: median(p[a] for p in pairs) for a in ARMS},
                decision=ref["decision"], slots=len(ref["rows"]), used=ref["used"],
                evictions=len(ref["victims"]))
    require(not data, "extra receipts")
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upstream", type=Path, default=ROOT / ".cache/upstream")
    parser.add_argument("--mode", choices=["check", "paired"], default="check")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    run(args, args.output, cases=CASES, queries=QUERIES, series=collect, setup=prepare_current)
    if args.mode == "paired":
        raw = {p.name: p.read_text() for p in sorted(args.output.iterdir())}
        result = analyze(raw)
        (args.output / "raw.json.gz").write_bytes(gzip.compress(json.dumps(raw).encode(), mtime=0))
        write_json(args.output / "summary.json", result)


if __name__ == "__main__":
    main()
