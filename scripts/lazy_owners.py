"""BLK-015. Compare eager and demand-driven rank ownership queries on the same slot fix."""

import argparse
import gzip
import json
from pathlib import Path
import shutil
from statistics import median
import subprocess
from tempfile import TemporaryDirectory

from scripts.blk015 import ARMS, ROOT, history, schedule, sha, write_json
from scripts.owner_index import TARGET, analyze, prepare
from scripts.verify_blk015 import require
from scripts.validate_manifest import validate

BASE = "d681761e2a134bed303a4d61bde2afd5bfbbafc1"
QUERIES = (
    "BLK-015 lazy hash blocks routing query_owners long prompts deep matches Apple M6 CPU shared miss failure",
    "BLK-015 CPU rank slot owner index lock contention concurrent writers regression slow misses",
)
CASES = {"empty": 4096, "miss": 1024, "salt": 1024, "short": 512, "one": 16,
         "one-deep": 16, "million": 1, "million-deep": 1, "shared": 16, "deep": 16,
         "mixed": 16, "hit": 16, "shallow": 16, "tenants": 16}
PACES = ("50", "100", "150", "jitter")
INTERVAL_QUERY = "BLK-015 Apple M6 CPU query_owners hash writer contention jitter intervals deep reader regression"
LOCKS = ("shared-0", "shared-1", "shared-4", "deep-1", "deep-4")


def decisions():
    answers = {k: [0]*16 for k in CASES}
    for k in ("short", "shared", "tenants", "shallow"):
        answers[k][:4] = [64]*4
    answers["one"][0] = 64
    answers["one-deep"][0] = 32704
    answers["million"][:2] = [64]*2
    answers["million-deep"][:2] = [1048512]*2
    answers["mixed"][:4] = [64, 512, 4096, 16384]
    answers["deep"][:4] = [32704]*4
    answers["hit"][:4] = [64, 64, 64, 32768]
    return answers


def build(repo, crate, *, transform=None):
    prepare(repo, crate)
    path = crate / TARGET
    source = subprocess.check_output(["git", "-C", repo, "show", f"{BASE}:{TARGET}"], text=True)

    def index(text):
        return text[text.index("const L1_HASH_BLK:"):text.index("impl PrefixSnapshot {")]

    require(index(source) == index(path.read_text()), "slot implementation changed")
    path.write_text(source)
    subprocess.run(["git", "apply", "--whitespace=error", "lazy.patch"], cwd=crate, check=True)
    modified = path.read_text()
    test = modified[modified.index("    #[test]\n    fn l1_owners_extend"):
                    modified.index("    #[test]\n    fn l1_owners_follow")]
    (crate / "src/lazy.rs").write_text(index(modified) + "#[cfg(test)]\nmod tests {\n" + test + "}\n")
    if transform is not None:
        transform(crate)
    cargo = shutil.which("cargo") or Path.home() / ".cargo/bin/cargo"
    for cmd in ("test", "build"):
        subprocess.run([cargo, cmd, "--release", "--features", "lookup", "--offline", "--locked"],
                       cwd=crate, check=True)
    return crate / "target/release/inference-lab-owners"


def lock_stats(raw, cases=LOCKS):
    require(set(raw) == set(cases), "missing contention controls")
    results = {}
    for case, rows in raw.items():
        readers = int(case[-1])
        pairs = []
        for row, order in zip(rows, schedule(10), strict=True):
            require(row["name"] == case, "wrong case")
            pair = {}
            for run, arm in zip(row["runs"], order, strict=True):
                counts, ns, elapsed = run["reads"], run["writes_ns"], run["elapsed_ns"]
                require(run["arm"] == ARMS.index(arm) and len(counts) == readers and len(ns) == 256
                        and all(type(v) is int and v > 0 for v in ns + counts)
                        and elapsed >= sum(ns), "invalid contention run")
                pair[arm] = dict(reads_per_s=sum(counts)*1e9/elapsed, p50_ns=median(ns),
                                 p95_ns=sorted(ns)[243], p99_ns=sorted(ns)[253])
                if ":" in case:
                    sleeps = run["sleeps_ns"]
                    require(len(sleeps) == 256 and all(type(t) is int and t > 0 for t in sleeps)
                            and sum(sleeps) + sum(ns) <= elapsed, "invalid sleep observations")
                    pair[arm]["sleep_ns"] = median(sleeps)
            pairs.append(pair)
        stats = {}
        for metric in pairs[0]["baseline"]:
            a, b = ([p[arm][metric] for p in pairs] for arm in ARMS)
            if not readers and metric == "reads_per_s":
                continue
            ratios = sorted((y/x if metric == "reads_per_s" else x/y) for x, y in zip(a, b))
            stats[metric] = dict(baseline=median(a), candidate=median(b), median_ratio=median(ratios),
                                 interval=[ratios[1], ratios[-2]])
        results[case] = stats
    return results


def stats(raw):
    if set(raw) == {"intervals"}:
        cases = [p + ":" + k for p in PACES for k in LOCKS]
        return dict(intervals=lock_stats(raw["intervals"], cases))
    require(set(raw) == {"locks", "queries"}, "unexpected data")
    return dict(queries=analyze(raw["queries"], CASES, decisions()), locks=lock_stats(raw["locks"]))


def verified_samples(folder, *, patch_name="lazy.patch"):
    def read(name):
        return json.loads((folder / name).read_text())

    doc = read("manifest.json")
    errors = validate(doc, folder)
    require(not errors, str(errors))
    required = {"system.txt", "protocol.md", "billing.json", "memory-0.json", "memory-1.json",
                "source.json", "observations.json", "samples.json.gz", "summary.json"}
    require(required == {a["path"] for a in doc["artifacts"]}, "missing evidence")
    context = read("source.json")
    require(doc["experiment_id"] == "BLK-015" and not context["dirty"]
            and doc["baseline_commit"] == doc["upstream_commit"] == context["baseline"] == BASE
            and doc["lab_commit"] == doc["candidate_commit"] == context["lab"]
            and context["binary"] == doc["design"]["binary"], "source mismatch")
    patch = ROOT / "benchmarks/cpu-owners" / patch_name
    require(sha(patch.read_bytes()) == doc["design"]["patch_sha256"], "wrong patch")
    require(doc["cost"] == read("billing.json"), "billing mismatch")
    require(read("observations.json") == json.loads(
        (folder.parent / "m6-14/observations.json").read_text()), "wrong oracle trace")
    for i, prefix in enumerate(("", "related_")):
        prior = read(f"memory-{i}.json")
        require(prior["query"] == doc["memory_search"][prefix + "query"]
                and prior["history_commit"] == context["lab"]
                and [r["id"] for r in prior["records"]] == doc["memory_search"][prefix + "evidence_ids"],
                "history mismatch")
    raw = json.loads(gzip.decompress((folder / "samples.json.gz").read_bytes()))
    return raw, doc["design"]["mode"], read("summary.json")


def verify_run(folder):
    raw, recorded_mode, summary = verified_samples(folder)
    mode = "intervals" if "intervals" in raw else "paired"
    require(recorded_mode == mode, "wrong measurement mode")
    results = stats(raw)
    require(results == summary, "timing summary mismatch")
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upstream", type=Path, default=ROOT / ".cache/upstream")
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--output", type=Path)
    action.add_argument("--verify", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--paired", action="store_true")
    mode.add_argument("--intervals", action="store_true")
    args = parser.parse_args()
    if args.verify:
        data = verify_run(args.verify)
        print("Verified", {k: len(v) for k, v in data.items()})
        return
    dirty = bool(subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT))
    if (args.paired or args.intervals) and dirty:
        parser.error("clean lab checkout required")
    prior = history((INTERVAL_QUERY, QUERIES[1]) if args.intervals else QUERIES)
    out = args.output
    out.mkdir(parents=True, exist_ok=False)
    for i, receipt in enumerate(prior):
        (out / f"memory-{i}.json").write_bytes(receipt)
    with TemporaryDirectory() as work:
        crate = Path(work) / "owners"
        exe = build(args.upstream, crate)
        observations = [json.loads(row) for row in subprocess.check_output([exe], cwd=crate).splitlines()]
        require(observations == json.loads((ROOT / "experiments/BLK-015/runs/m6-14/observations.json").read_text()),
                "owner trace changed")
        write_json(out / "observations.json", observations)
        write_json(out / "source.json", dict(
            baseline=BASE, lab=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
            dirty=dirty, binary=sha(exe.read_bytes()),
            modules={p.name: sha(p.read_bytes()) for p in sorted((crate / "src").glob("*.rs"))}))

        def invoke(case, order):
            return json.loads(subprocess.check_output([exe, case, "abba" if order == ARMS else "baab"], cwd=crate))

        if not args.paired and not args.intervals:
            print("Passed token oracle, slot regression tests and branch extension checks")
            return
        readings = {}
        groups = [("queries", CASES, ""), ("locks", LOCKS, "lock-")]
        if args.intervals:
            groups = [("intervals", [p + ":" + k for k in LOCKS for p in PACES], "lock-")]
        for label, cases, prefix in groups:
            readings[label] = {}
            for case in cases:
                readings[label][case] = [invoke(prefix + case, order) for order in schedule(10)]
                print(case, "complete", flush=True)
        (out / "samples.json.gz").write_bytes(gzip.compress(json.dumps(readings).encode(), mtime=0))
        write_json(out / "summary.json", stats(readings))


if __name__ == "__main__":
    main()
