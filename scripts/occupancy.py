"""BLK-015. Compare L1 restore with upstream's 192-token ring and budgeted snapshots."""

import argparse
from fractions import Fraction
from functools import partial
import gzip
import json
from pathlib import Path
from statistics import median

from scripts.blk015 import ARMS, ROOT, run, schedule, sha, summary, write_json
from scripts.check_restore_patches import ENGINE, prepare_current
from scripts.native_restore import BASE, CANDIDATE, prepare_balanced, prepare_native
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


def replay_pressure(family, count):
    """Independently replay both eviction traces with exact rational worth."""
    slots, victims = [], []
    used = peak = 0

    def worth(slot):
        i, n, _, charge = slots[slot]
        # Only every fourth insertion is an unmodified prompt prefix.
        # The rest diverge halfway through with distinct inserted tokens.
        max_shared = n if i % 4 == 0 else n // 2
        ancestor = max((k for j, k, _, _ in slots
                        if j % 4 == 0 and k < n and k <= max_shared), default=0)
        return (i % 4 == 0, Fraction(n - ancestor, charge), i, slot)

    for i in range(count):
        n = (32752 - 16 * ((13 * i + 7) % 31) if family == "turnover"
             else 4096 + 448 * ((17 * i + 7) % 64))
        blocks = n // 128
        charge = 4_448_256 + 890 * n + 2_703_360 * blocks
        while len(slots) >= 64 or used + charge > LIMIT:
            pos = min(range(len(slots)), key=worth)
            used -= slots[pos][3]
            victims.append(slots[pos][0])
            slots[pos] = slots[-1]
            slots.pop()
        slots.append([i, n, blocks, charge])
        used += charge
        peak = max(peak, used)
    return slots, victims, peak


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
    if family in ("turnover", "mixed"):
        require((slots, row["victims"], row["peak"]) == replay_pressure(family, count),
                "pressure trace mismatch")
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


def order_for(stage, arms, balanced=False):
    order = "ax" if stage == "noise" else "ab"
    if arms != ARMS:
        order = order[::-1]
    return order + order[::-1] if balanced else order


def collect(worker, output, cases, mode, *, balanced=False):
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
                row = worker("occupancy:" + case, order_for(stage, arms, balanced))
                write_json(output / f"{stage}-{case}-{i}.json", row)
        print(stage, "complete", flush=True)


def analyze(raw, revision=ENGINE, *, balanced=False):
    hashes = json.loads(raw["checksums.json"])
    require(hashes == {k: sha(v.encode()) for k, v in raw.items() if k != "checksums.json"},
            "raw checksum mismatch")
    data = {k: json.loads(raw[k]) for k in hashes}
    ctx = data.pop("context.json")
    require(ctx["mode"] == "paired" and ctx["upstream"] == revision and ctx["cases"] == CASES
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
                require(row == dict(ref, samples=samples, order=order_for(stage, arms, balanced)),
                        "state or order mismatch")
                require(len(samples) == 2 and all(len(s) == 30 and all(type(t) is int and t > 0
                        for t in s) for s in samples), "invalid timings")
                if balanced:
                    # Each block gives each arm one first and one second position.
                    samples = [[(a + b) / 2 for a, b in zip(s[::2], s[1::2])] for s in samples]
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


def verify_run(folder):
    doc = json.loads((folder / "manifest.json").read_text())
    errors = validate(doc, folder)
    require(not errors, str(errors))
    required = {"protocol.md", "raw.json.gz", "summary.json", "context.json", "memory-0.json",
                "memory-1.json", "system.txt", "checks.json", "billing.json"}
    require(required == {a["path"] for a in doc["artifacts"]}, "missing artifacts")
    raw = read_archive(folder / "raw.json.gz")
    native = doc["upstream_commit"] == BASE
    revision = BASE if native else ENGINE
    results = analyze(raw, revision, balanced=doc["design"].get("order") == "balanced")
    ctx = json.loads(raw["context.json"])
    require(doc["upstream_commit"] == revision and doc["experiment_id"] == "BLK-015"
            and doc["baseline_commit"] == (BASE if native else ctx["lab_commit"])
            and doc["candidate_commit"] == (CANDIDATE if native else ctx["lab_commit"])
            and doc["lab_commit"] == ctx["lab_commit"] and doc["design"]["binary"] == ctx["binary_sha256"],
            "source mismatch")
    for name in ("context.json", "memory-0.json", "memory-1.json"):
        require(raw[name] == (folder / name).read_text(), "context mismatch")
    if not native:
        patch = folder.parent / "m6-08/winner.patch"
        require(sha(patch.read_bytes()) == doc["design"]["patch_sha256"], "patch mismatch")
    prior = json.loads(raw["memory-0.json"])
    require([r["id"] for r in prior["records"]] == doc["memory_search"]["evidence_ids"],
            "wrong history")
    related = json.loads(raw["memory-1.json"])
    require([r["id"] for r in related["records"]] == doc["memory_search"]["related_evidence_ids"],
            "wrong related history")
    require(doc["cost"] == json.loads((folder / "billing.json").read_text()), "cost mismatch")
    checks = {case: json.loads(raw[f"{case}.json"]) for case in CASES}
    require(checks == json.loads((folder / "checks.json").read_text()), "checks mismatch")
    require(results == json.loads((folder / "summary.json").read_text()), "summary mismatch")
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upstream", type=Path, default=ROOT / ".cache/upstream")
    parser.add_argument("--mode", choices=["check", "paired"], default="check")
    layout = parser.add_mutually_exclusive_group()
    layout.add_argument("--balanced", action="store_true", help="Native layout with ABBA or BAAB blocks")
    layout.add_argument("--native", action="store_true", help="Use the PR selector and full snapshot layout")
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--output", type=Path)
    action.add_argument("--verify", type=Path)
    args = parser.parse_args()
    if args.verify:
        for stage, cases in verify_run(args.verify).items():
            failures = [case for case, stats in cases.items() if not stats["passed"]]
            print(stage, len(cases), "verified, failed gates", failures)
        return
    setup = prepare_native if args.native else prepare_current
    if args.balanced:
        setup = prepare_balanced
    run(args, args.output, cases=CASES, queries=QUERIES,
        series=partial(collect, balanced=args.balanced), setup=setup)
    if args.mode == "paired":
        raw = {p.name: p.read_text() for p in sorted(args.output.iterdir())}
        result = analyze(raw, BASE if args.native or args.balanced else ENGINE, balanced=args.balanced)
        (args.output / "raw.json.gz").write_bytes(gzip.compress(json.dumps(raw).encode(), mtime=0))
        write_json(args.output / "summary.json", result)


if __name__ == "__main__":
    main()
