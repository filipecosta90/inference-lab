"""BLK-015 CPU follow-up. Compare exact duplicate detection and L1 restore selection."""

import argparse
import gzip
import json
from pathlib import Path
from statistics import median

from scripts.blk015 import ARMS, AUDITED, ROOT, run, schedule, sha, summary, write_json
from scripts.validate_manifest import validate
from scripts.restore_policy import ENGINE, POLICIES
from scripts.verify_blk015 import read_archive, require

QUERIES = (
    "BLK-015 Apple M6 CPU longest_common_prefix shared restore duplicate cache probes early mismatch regression",
    "BLK-015 common prefix LCP short prompt failures salt image comparison latency CPU",
)
INITIAL = {f"{path}-{family}": 64 for path in ("save", "restore") for family in
         ("late", "early", "hit", "short", "template", "mixed", "lengths", "salts")}


CASES = {**INITIAL, **{f"{path}-{family}": 64 for path in ("save", "restore") for family in
                     ("first", "headhit", "offsets")}}


PRUNE_QUERIES = (
    "BLK-015 Apple M6 CPU restore pruning bounded snapshot length ties regression failures",
    "BLK-015 prefix restore early mismatch short shared prompt L1 exact and partial replay",
)
FAMILIES = ("shuffle", "nested", "ascending", "firstmax", "middle", "last", "near",
            "tie", "odd", "headhit", "late", "early", "first", "short", "salts", "mixed", "offsets")
INITIAL_PRUNE = {f"{policy}-{name}": 64 for policy in POLICIES for name in FAMILIES}
FAMILIES += ("branches", "sparse", "repeat")
REVISED_PRUNE = {f"{policy}-{name}": 64 for policy in POLICIES for name in FAMILIES}
FAMILIES += ("tenant", "tenants", "turns", "tenantmiss")
PRUNE_CASES = {f"{policy}-{name}": 64 for policy in POLICIES for name in FAMILIES}


WINNER_QUERIES = (
    "BLK-015 Apple M6 CPU prune only on new winner restore same tenant miss regressions",
    "BLK-015 exact tie strict replay L1 partial restore CPU lookup",
)
WINNER_CASES = {"winner-" + name: 8 if name == "small" else 64
                for name in (*FAMILIES, "rounds", "staggered", "small")}


def check(row, case, arm, oracle=None):
    require(row["case"] == case and row["arm"] == arm, "wrong case or arm")
    decision = row["decision"]
    require(len(decision) == 4 and type(decision[0]) is int and -1 <= decision[0] < WINNER_CASES.get(case, 64)
            and type(decision[1]) is int and 0 <= decision[1] < 32768
            and all(type(b) is bool for b in decision[2:]), "invalid decision")
    if case.startswith("save-"):
        hit = case in ("save-hit", "save-headhit")
        require(decision == [0 if case == "save-headhit" else 63 if hit else -1, 0, hit, False], "incorrect duplicate")
    require(type(row["batch"]) is int and row["batch"] > 0, "invalid batch")
    values = row["samples_ns"]
    if arm == "check":
        require(not values, "timed correctness check")
        return
    require(decision == oracle["decision"] and row["batch"] == oracle["batch"], "oracle mismatch")
    require(len(values) == 30 and all(type(v) is int and v > 0 for v in values), "missing samples")
    return median(values) / row["batch"]


def collect(worker, output, cases, mode):
    def sample(case, arm, label, oracle=None):
        row = worker(("probe:" if case in PRUNE_CASES or case in WINNER_CASES else "lookup:") + case, arm)
        write_json(output / f"{case}-{label}.json", row)
        check(row, case, arm, oracle)
        return row

    refs = {case: sample(case, "check", "check") for case in cases}
    if mode == "check":
        return
    orders = schedule(2 if mode == "pilot" else 10)
    write_json(output / "schedule.json", orders)
    for case in cases:
        for i, arms in enumerate(orders):
            for arm in arms:
                sample(case, arm, f"{i}-{arm}", refs[case])
        print(case, "complete", flush=True)


def analyze(raw, cases=CASES):
    digests = json.loads(raw["checksums.json"])
    require(digests == {name: sha(value.encode()) for name, value in raw.items()
                        if name != "checksums.json"}, "raw checksum mismatch")
    data = {key: json.loads(value) for key, value in raw.items()}
    ctx = data.pop("context.json")
    require(ctx["mode"] in ("pilot", "paired") and ctx["cases"] == cases and not ctx["dirty"]
            and ctx["upstream"] == AUDITED, "source or case mismatch")
    orders = schedule(2 if ctx["mode"] == "pilot" else 10)
    require(data.pop("schedule.json") == [list(pair) for pair in orders], "wrong order")
    queries = PRUNE_QUERIES if cases in (PRUNE_CASES, INITIAL_PRUNE, REVISED_PRUNE) else QUERIES
    if cases == WINNER_CASES:
        queries = WINNER_QUERIES
    for i, query in enumerate(queries):
        name = f"memory-{i}.json"
        require(data.pop(name)["query"] == query and digests[name] == ctx["memory_searches"][i],
                "wrong history")
    result = {}
    for case in cases:
        ref = data.pop(f"{case}-check.json")
        check(ref, case, "check")
        pairs = []
        for i, arms in enumerate(orders):
            pair = {}
            for arm in arms:
                key = f"{case}-{i}-{arm}.json"
                require(key in data, "missing receipt")
                pair[arm] = check(data.pop(key), case, arm, ref)
            pairs.append(pair)
        ratios = [p["baseline"]/p["candidate"] for p in pairs]
        values = dict(decision=ref["decision"], batch=ref["batch"], ratios=ratios,
                      median_ns={a: median(p[a] for p in pairs) for a in ARMS})
        if len(pairs) == 10:
            values.update(summary(pairs))
            ab = median(r for r, order in zip(ratios, orders) if order == ARMS)
            ba = median(r for r, order in zip(ratios, orders) if order != ARMS)
            values.update(order_ratio=ab/ba, drift_ratio=median(ratios[5:])/median(ratios[:5]))
        result[case] = values
    require(list(data) == ["checksums.json"], "unexpected receipts")
    return result


def selection_failures(results):
    """Apply the registered paired-ratio gates, including the primary for each policy."""
    failures = []
    for case, values in results.items():
        policy, family = case.split("-", 1)
        primary = family == ("repeat" if policy == "perfect" else "branches")
        low = values["interval"][0]
        if (low <= 1.05 if primary else low < 1 / 1.02):
            failures.append((case, "lower endpoint"))
        for key in ("order_ratio", "drift_ratio"):
            if not 0.90 <= values[key] <= 1.10:
                failures.append((case, key))
    return failures


def verify_run(folder):
    doc = json.loads((folder / "manifest.json").read_text())
    errors = validate(doc, folder)
    require(not errors, str(errors))
    require(doc["upstream_commit"] == AUDITED and doc["experiment_id"] == "BLK-015",
            "wrong source or experiment")
    files = {"protocol.md", "context.json", "system.txt", "memory-0.json",
             "memory-1.json", "billing.json", "checks.json"}
    design = doc["design"]
    if "stages" in design:
        winner = design["candidate"] == ["winner"]
        policies = ["winner"] if winner else list(POLICIES)
        require(design["candidate"] == policies and design["patch_target"] == ENGINE,
                "unexpected restore patch")
        stages = ("indexed", "final", "paired") if winner else (
            "pilot", "revised", "tenant", "filtered", "final", "paired")
        revisions = design["stages"]
        require(set(revisions) == set(stages), "wrong tuning history")
        files.update(policy + ".patch" for policy in policies)
        stage_cases = {stage: WINNER_CASES if winner else PRUNE_CASES for stage in stages}
        if not winner:
            stage_cases.update(pilot=INITIAL_PRUNE, revised=REVISED_PRUNE)
    else:
        stages = ("initial", "revised", "pilot", "paired")
        revisions = {s: design[s + "_commit"] for s in stages}
        stage_cases = {s: INITIAL if s == "initial" else CASES for s in stages}
    files.update(mode + suffix for mode in stages for suffix in (".json", ".json.gz"))
    require(files == {a["path"] for a in doc["artifacts"]}, "missing artifacts")
    require(json.loads((folder / "billing.json").read_text()) == doc["cost"], "billing mismatch")
    checks = json.loads((folder / "checks.json").read_text())
    require(set(checks) == set(stage_cases["paired"]), "wrong case inventory")
    for stage in stages:
        raw = read_archive(folder / f"{stage}.json.gz")
        ctx = json.loads(raw["context.json"])
        mode = "paired" if stage == "paired" else "pilot"
        require(ctx["mode"] == mode and ctx["lab_commit"] == revisions[stage],
                "source mismatch")
        if stage in stages[-2:]:
            require(ctx["binary_sha256"] == doc["design"]["binary"], "build mismatch")
        cases = stage_cases[stage]
        computed = analyze(raw, cases)
        require(computed == json.loads((folder / f"{stage}.json").read_text()), "summary differs")
        for case in cases:
            require(json.loads(raw[f"{case}-check.json"]) == checks[case], "oracle mismatch")
    require(ctx["lab_commit"] == doc["lab_commit"] == doc["baseline_commit"]
            == doc["candidate_commit"], "source mismatch")
    for name in ("context.json", "memory-0.json", "memory-1.json"):
        require((folder / name).read_text() == raw[name], "extracted context mismatch")
    prior = json.loads(raw["memory-0.json"])
    require([r["id"] for r in prior["records"]] == doc["memory_search"]["evidence_ids"],
            "history mismatch")
    return computed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upstream", type=Path, default=ROOT / ".cache/upstream")
    parser.add_argument("--mode", choices=["check", "pilot", "paired"], default="check")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--verify", type=Path)
    options = parser.add_mutually_exclusive_group()
    options.add_argument("--winner", action="store_true", help="Prune only after selecting a better match")
    options.add_argument("--prune", action="store_true", help="Compare L1 restore early-out policies")
    args = parser.parse_args()
    if args.verify:
        results = verify_run(args.verify)
        print("Verified", len(results), "lookup cases")
        if results.keys() in (PRUNE_CASES.keys(), WINNER_CASES.keys()):
            for case, reason in selection_failures(results):
                print("Failed performance gate", case, reason)
        return
    if not args.output:
        parser.error("--output requires a new directory")
    cases, queries = (PRUNE_CASES, PRUNE_QUERIES) if args.prune else (CASES, QUERIES)
    if args.winner:
        cases, queries = WINNER_CASES, WINNER_QUERIES
    run(args, args.output, cases=cases, queries=queries, series=collect)
    if args.mode != "check":
        raw = {p.name: p.read_text() for p in sorted(args.output.iterdir())}
        result = analyze(raw, cases)
        (args.output / "raw.json.gz").write_bytes(gzip.compress(json.dumps(raw).encode(), mtime=0))
        write_json(args.output / "summary.json", result)


if __name__ == "__main__":
    main()
