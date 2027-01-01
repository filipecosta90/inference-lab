"""BLK-015. First and sustained windows of eager, lazy and copy-on-write lookups."""

import argparse
import gzip
from itertools import permutations
import json
from pathlib import Path
from random import Random
from statistics import median
import subprocess
from tempfile import TemporaryDirectory

from scripts.blk015 import ROOT, history, sha, write_json
from scripts.lazy_owners import BASE, build, verified_samples
from scripts.owner_index import TARGET
from scripts.placement_owners import pressure
from scripts.scheduled_owners import WRITES, inputs, metrics
from scripts.verify_blk015 import require

QUERIES = (
    "BLK-015 Apple M6 CPU query_owners sustained burst startup first penalty writer contention lazy hashing",
    "BLK-015 prefix owner index shorter read lock immutable snapshot failures CPU regressions",
)
PATCHES = ("snapshot.patch", "sustained.patch")
SHAPES = ("burst-idle-0", "burst-equal-1", "burst-short-1", "burst-deep-1",
          "burst-equal-4", "jitter-equal-4")


def snapshot(crate):
    extract(crate, PATCHES, "snapshot")


def extract(crate, patches, name):
    for patch in patches:
        subprocess.run(["git", "apply", "--whitespace=error", patch], cwd=crate, check=True)
    s = (crate / TARGET).read_text()
    index = s[s.index("const L1_HASH_BLK:"):s.index("impl PrefixSnapshot {")]
    tests = s[s.index("    #[test]\n    fn l1_owners_keep_snapshot"):
              s.index("    #[test]\n    fn l1_owners_follow")]
    (crate / "src" / (name + ".rs")).write_text(index + "#[cfg(test)]\nmod tests {\n" + tests + "}\n")


def design():
    rng = Random(21)
    for rep in range(2):
        cases = []
        for shape, load in [(s, 0) for s in SHAPES] + [("burst-equal-1", 1), ("burst-equal-1", 2)]:
            orders = list(permutations("ELS"))
            rng.shuffle(orders)
            for i, order in enumerate(orders):
                cases.append((shape, load, 6*rep + i, "".join(order)))
        rng.shuffle(cases)
        yield from cases


def phases(work, run):
    writes = run["writes_ns"]
    require(len(writes) == WRITES * 5 and len(work["gaps_us"]) == WRITES, "wrong window length")
    patterns = work["patterns"].copy()
    require(len(run["reads"]) == len(patterns) and all(len(r) == 2 for r in run["reads"]),
            "missing reader phases")
    result = {}
    for i, (name, samples) in enumerate((("first", writes[:WRITES]), ("sustained", writes[WRITES:]))):
        reads = [r[i] for r in run["reads"]]
        gaps = work["gaps_us"] * (4 if i else 1)
        m = metrics(dict(gaps_us=gaps, patterns=patterns), dict(writes_ns=samples, reads=reads),
                    previous_ns=sum(writes[WRITES-1]) if i else 0)
        result[name] = {k: v for k, v in m.items() if k.startswith(
            ("response_", "service_p95", "reads_per_s", "queued_pct"))}
        if i == 0:
            for j, (pattern, counts) in enumerate(zip(patterns, reads, strict=True)):
                offset = sum(counts[:5]) % len(pattern)
                patterns[j] = pattern[offset:] + pattern[:offset]
    return result


def stats(rows):
    groups = {}
    for row, (shape, load, seed, order) in zip(rows, design(), strict=True):
        work = inputs(shape, seed)
        require((row["shape"], row["load"], row["seed"], row["order"], row["inputs"])
                == (shape, load, seed, order, work)
                and [r["arm"] for r in row["runs"]] == list(order), "wrong workload or order")
        arms = {r["arm"]: phases(work, r) for r in row["runs"]}
        groups.setdefault(f"{shape}+{load}", []).append(dict(seed=seed, order=order, **arms))
    return summarize(groups, "ELS", ("EL", "LS"))


def summarize(groups, codes, comparisons):
    output = {}
    for key, trials in groups.items():
        group = dict(trials=trials)
        for phase in ("first", "sustained"):
            group[phase] = {}
            for metric in trials[0][codes[0]][phase]:
                values = {a: [r[a][phase][metric] for r in trials] for a in codes}
                entry = {a: median(v) for a, v in values.items()}
                if metric in ("response_p95_us", "reads_per_s"):
                    for base, cand in comparisons:
                        ratios = sorted((b/a if metric == "reads_per_s" else a/b)
                                        for a, b in zip(values[base], values[cand], strict=True))
                        entry[base+cand] = dict(ratio=median(ratios), bounds=[ratios[1], ratios[-2]],
                                               wins=sum(x > 1 for x in ratios))
                group[phase][metric] = entry
        output[key] = group
    return output


def verify_run(folder):
    raw, mode, summary = verified_samples(folder)
    source = json.loads((folder / "source.json").read_text())
    for name in PATCHES:
        require(source["patches"][name] == sha((ROOT / "benchmarks/cpu-owners" / name).read_bytes()),
                "incorrect snapshot or harness patch")
    require(mode == "sustained" and stats(raw) == summary, "sustained summary mismatch")
    return summary


def execute(description, queries, patches, transform, cases, verify, analyze, *, cycles=5):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--upstream", type=Path, default=ROOT / ".cache/upstream")
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--output", type=Path)
    action.add_argument("--verify", type=Path)
    args = parser.parse_args()
    if args.verify:
        print("Verified", len(verify(args.verify)), "sustained cases")
        return
    if subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT):
        parser.error("clean lab checkout required")
    prior = history(queries)
    out = args.output
    out.mkdir(parents=True, exist_ok=False)
    for i, receipt in enumerate(prior):
        (out / f"memory-{i}.json").write_bytes(receipt)
    rows = []
    with TemporaryDirectory() as work:
        crate = Path(work) / "owners"
        exe = build(args.upstream, crate, transform=transform)
        observed = [json.loads(row) for row in subprocess.check_output([exe], cwd=crate).splitlines()]
        require(observed == json.loads((ROOT / "experiments/BLK-015/runs/m6-14/observations.json").read_text()),
                "owner oracle changed")
        write_json(out / "observations.json", observed)
        write_json(out / "source.json", dict(
            baseline=BASE, dirty=False, binary=sha(exe.read_bytes()),
            lab=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
            modules={p.name: sha(p.read_bytes()) for p in (crate / "src").glob("*.rs")},
            patches={name: sha((crate / name).read_bytes()) for name in patches}))
        for shape, load, seed, order, trace, config in cases():
            cmd = [exe, "scheduled:" + order, "abba", *config, ",".join(map(str, trace["gaps_us"] * cycles)),
                   *trace["patterns"]]
            with pressure(load):
                row = json.loads(subprocess.check_output(cmd, timeout=4, cwd=crate))
            rows.append(dict(row, inputs=trace, shape=shape, load=load, seed=seed))
            if len(rows) % 12 == 0:
                print(len(rows), "processes complete", flush=True)
    data = json.dumps(rows, separators=(",", ":")).encode()
    (out / "samples.json.gz").write_bytes(gzip.compress(data, mtime=0))
    write_json(out / "summary.json", analyze(rows))


def cases():
    for shape, load, seed, order in design():
        yield shape, load, seed, order, inputs(shape, seed), []


if __name__ == "__main__":
    execute(__doc__, QUERIES, PATCHES, snapshot, cases, verify_run, stats)
