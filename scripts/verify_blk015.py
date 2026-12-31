"""Recompute the original BLK-015 paired comparison from checksummed process outputs."""

import argparse
import gzip
import json
from pathlib import Path
from statistics import median

from scripts.blk015 import (
    ARMS, AUDITED, CASES, GUARDED_CASES, GUARDED_QUERIES, PAIR_COUNTS,
    SHARED_CASES, SHARED_QUERIES, schedule, sha, summary, verify,
)
from scripts.validate_manifest import validate


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def archive(folder, target):
    raw = {p.name: p.read_text() for p in sorted(folder.iterdir())}
    check_run(raw)
    target.write_bytes(gzip.compress(json.dumps(raw).encode(), mtime=0))


def read_archive(path):
    return json.loads(gzip.decompress(path.read_bytes()))


def check_run(raw, cases=CASES):
    digests = json.loads(raw["checksums.json"])
    require(digests == {name: sha(text.encode()) for name, text in raw.items()
                        if name != "checksums.json"}, "raw checksum mismatch")
    data = {name: json.loads(value) for name, value in raw.items()}
    ctx = data["context.json"]
    require(ctx["upstream"] == AUDITED and not ctx["dirty"], "unverified source")
    require(ctx["mode"] in PAIR_COUNTS and ctx["cases"] == cases, "unexpected run")
    count = PAIR_COUNTS[ctx["mode"]]
    expected = {"context.json", "memory-0.json", "memory-1.json", "checksums.json",
                "timings.json", "schedule.json"}
    expected.update(f"{case}-check.json" for case in cases)
    expected.update(f"{case}-{i:02}-{arm}.json" for case in cases
                    for i in range(count) for arm in ARMS)
    require(set(data) == expected, "missing or extra process evidence")
    require(set(data["timings.json"]) == set(cases), "wrong timing cases")
    orders = schedule(count)
    require(data["schedule.json"] == [list(pair) for pair in orders], "wrong order")
    require(ctx["memory_searches"] == [digests[f"memory-{i}.json"] for i in range(2)],
            "search evidence mismatch")
    result = {}
    for case in cases:
        ref = data[f"{case}-check.json"]
        verify(ref, case, "check")
        # Independently replay the slot permutations using insertion IDs.
        slots = list(range(cases[case]))
        for i, victim in enumerate(ref["victims"], cases[case]):
            slots[slots.index(victim)] = slots[-1]
            slots[-1] = i
        require(slots == ref["survivors"], "swap removal order mismatch")
        pairs = []
        for i, arms in enumerate(orders):
            pair = {}
            for arm in arms:
                row = data[f"{case}-{i:02}-{arm}.json"]
                verify(row, case, arm, ref)
                pair[arm] = row["elapsed_ns"]
            pairs.append(pair)
        saved = data["timings.json"][case]
        require(pairs == saved["pairs_ns"], "paired times do not match raw measurements")
        if count == 10:
            stats = summary(pairs)
            require(saved == dict(pairs_ns=pairs, **stats), "bad saved statistics")
            ratios = [r["baseline"] / r["candidate"] for r in pairs]
            ab = [r for order, r in zip(orders, ratios) if order == ARMS]
            ba = [r for order, r in zip(orders, ratios) if order != ARMS]
            order_ratio = median(ab) / median(ba)
            drift = median(ratios[5:]) / median(ratios[:5])
            lower = stats["interval"][0]
            primary = case in ("nested64", "shared-nested64", "guarded-nested64")
            threshold = 1.05 if primary else 1 / 1.02
            result[case] = dict(
                **stats, ratios=ratios, order_ratio=order_ratio, drift_ratio=drift,
                stable=all(0.9 <= v <= 1.1 for v in (order_ratio, drift)),
                passed=lower > threshold if primary else lower >= threshold,
                median_us_per_mutation={arm: median(p[arm] for p in pairs) / 1e6 for arm in ARMS},
                peak_logical_bytes=ref["peak_logical_bytes"], evictions=len(ref["victims"]),
            )
    return result


def verify_run(folder):
    manifest = json.loads((folder / "manifest.json").read_text())
    errors = validate(manifest, folder)
    require(not errors, str(errors))
    variant = manifest["design"].get("variant", "eager")
    cases = {"eager": CASES, "shared": SHARED_CASES, "guarded": GUARDED_CASES}[variant]
    pilot_files = (["stability.json.gz"] if variant == "guarded" else
                   ["pilot0.json.gz", "pilot1.json.gz", "pilot2.json.gz"])
    expected = {"memory-0.json", "memory-1.json", "context.json", "paired.json.gz",
                "summary.json", "protocol.md", "billing.json", "checks.json", "system.txt",
                *pilot_files}
    if variant == "shared":
        expected.update({"tune0.json.gz", "tune1.json.gz", "tune2.json.gz"})
    if variant == "eager":
        expected.add("prior.json")
    else:
        expected.update({"prefix-policy.patch", "rust-release.txt", "patch-release.txt"})
    require({a["path"] for a in manifest["artifacts"]} == expected
            and len(manifest["artifacts"]) == len(expected), "artifact list mismatch")
    require(manifest["upstream_commit"] == AUDITED and manifest["experiment_id"] == "BLK-015",
            "wrong experiment or pin")
    require(json.loads((folder / "billing.json").read_text()) == manifest["cost"],
            "cost differs from billing evidence")
    runs = [read_archive(folder / name) for name in [*pilot_files, "paired.json.gz"]]
    contexts = [json.loads(run["context.json"]) for run in runs]
    tuning = []
    if variant == "shared":
        tuning_cases = {k: v for k, v in SHARED_CASES.items()
                        if k not in ("shared-short64", "shared-siblings64")}
        tuning = [read_archive(folder / f"tune{i}.json.gz") for i in range(3)]
        for run in tuning:
            check_run(run, tuning_cases)
            ctx = json.loads(run["context.json"])
            require(ctx["mode"] == "pilot" and ctx["lab_commit"] == manifest["design"]["tuning_commit"],
                    "incorrect tuning run")
            for case in tuning_cases:
                name = f"{case}-check.json"
                require(run[name] == runs[-1][name], "tuning oracle differs")
    if variant != "eager":
        queries = GUARDED_QUERIES if variant == "guarded" else SHARED_QUERIES
        require(all(c["lab_commit"] == manifest["design"]["pilot_commit"] for c in contexts[:-1]),
                "incorrect pilot source")
        for run in tuning + runs:
            for i, query in enumerate(queries):
                require(json.loads(run[f"memory-{i}.json"])["query"] == query, "unexpected query")
    stages = ["stability"] if variant == "guarded" else ["pilot"] * 3
    require([c["mode"] for c in contexts] == stages + ["paired"], "missing stage")
    require(len({c["binary_sha256"] for c in contexts}) == 1, "binary changed")
    require(contexts[-1]["binary_sha256"] == manifest["design"]["binary"], "wrong executable")
    require(contexts[-1]["lab_commit"] == manifest["lab_commit"], "source changed")
    require(manifest["baseline_commit"] == manifest["candidate_commit"] == manifest["lab_commit"],
            "expected one source for both arms")
    search = json.loads(runs[-1]["memory-0.json"])
    memory = manifest["memory_search"]
    require(search["query"] == memory["query"] and search["provider"] == memory["provider"]
            and search["scope"] == memory["scope"] and search["history_commit"] == memory["history_commit"]
            and [r["id"] for r in search["records"]] == memory["evidence_ids"],
            "prior history differs from manifest")
    checks = json.loads((folder / "checks.json").read_text())
    for case in cases:
        key = f"{case}-check.json"
        require(json.loads(runs[-1][key]) == checks[key], "extracted check differs")
    for key in ["context.json", "memory-0.json", "memory-1.json"]:
        require((folder / key).read_text() == runs[-1][key], "extracted context differs")
    for run in runs[:-1]:
        check_run(run, cases)
        for case in cases:
            key = f"{case}-check.json"
            require(run[key] == runs[-1][key], "pilot and confirmation traces differ")
    results = check_run(runs[-1], cases)
    require(results == json.loads((folder / "summary.json").read_text()), "summary differs")
    if manifest["performance"]["outcome"] == "improvement":
        require(all(r["stable"] and r["passed"] for r in results.values()), "claim fails gates")
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    for case, row in verify_run(parser.parse_args().folder).items():
        print(case, round(row["median_ratio"], 3), row["interval"], "stable", row["stable"])
