"""BLK-015. Stateful admission with cross-batch KV reuse and eviction."""

import argparse
import gzip
from itertools import permutations
import json
from pathlib import Path
from random import Random
import shutil
from statistics import median
import subprocess
from tempfile import TemporaryDirectory

from scripts.admission import BATCH, REVISION, build, distribution, metrics
from scripts.blk015 import ROOT, history, sha, write_json
from scripts.validate_manifest import validate
from scripts.verify_blk015 import require

QUERIES = (
    "BLK-015 Apple M6 CPU scheduler admission warm KV allocator release blocks successive batches cache churn",
    "BLK-015 multi-rank guarded hash rank bound cache turnover eviction misses regression failures",
)
SRC = ROOT / "benchmarks/cpu-warm"
# Length, rotating window stride, capacity multiplier.
CASES = {
    "stable": (65, 0, 1), "half": (65, 8, 1), "replace": (65, 16, 1),
    "roomy": (65, 8, 4), "roomy-replace": (65, 16, 4),
    "boundary": (128, 8, 1), "three": (193, 8, 1), "eight": (513, 8, 1),
    "long": (8192, 8, 1), "long-tail": (8193, 8, 1),
}


def replace(text, old, new):
    require(text.count(old) == 1, "unexpected scheduler harness")
    return text.replace(old, new)


def extend(crate):
    """Reuse the m6-42 generator. Only move allocator ownership and the release boundary."""
    src = crate / "src"
    path = src / "main.rs"
    text = path.read_text()
    start = text.index("    let mut allocator = PagedKvAllocator::new")
    end = text.index("    let mut reserved", start)
    allocation = text[start:end]
    text = text[:start] + text[end:]
    text = replace(text, "    let dp = fixture.world;", allocation + """
    with_pool::<I,KV,CHECK>(index, fixture, trace, &mut allocator).0
}

fn with_pool<I:Runner,const KV:bool,const CHECK:bool>(
    index: &I, fixture: &Fixture, trace: &mut Vec<Step>, allocator: &mut PagedKvAllocator
) -> (u64,u64) {
    let dp = fixture.world;""")
    text = replace(text, "&mut allocator, &mut pool", "allocator, &mut pool")
    text = replace(text, "return 0;", "return (0,0);")
    text = replace(text, "    if CHECK && KV {", "    let reclaim = Instant::now();\n    if KV {")
    text = replace(text, "    elapsed\n}", "    (elapsed,reclaim.elapsed().as_nanos() as u64)\n}")
    text = text[:text.index("fn timed<I: Runner")] + "mod churn;\nfn main(){churn::run()}\n"
    path.write_text(text)
    # Diagnostic methods do not change the allocator or its hot paths.
    for name in ("kv_cache", "kv_block"):
        path = src / (name + ".rs")
        path.write_text(path.read_text().replace("#[cfg(test)]", ""))
    with (src / "kv_cache.rs").open("a") as out:
        out.write("""
impl PagedKvAllocator {
    pub fn lru(&self)->Vec<usize> { self.free_list.iter_ids().collect() }
    pub fn indexed(&self)->usize { self.prefix_index.len() }
}
""")
    path = src / "fixtures.rs"
    path.write_text(replace(path.read_text(), "fn tokens(", "pub fn tokens("))
    shutil.copyfile(SRC / "churn.rs", src / "churn.rs")
    return [SRC / "churn.rs"]


def design(scheduled=False):
    rng = Random(430 if scheduled else 43)
    orders = list(permutations("EGXA" if scheduled else "EGCD"))
    rng.shuffle(orders)
    for i, arms in enumerate(orders):
        seed = 4300 + i
        order = "".join(arms)
        if scheduled:
            names = ["half", "three"]
            rng.shuffle(names)
            trials = [(seed, order, p, names) for p in (200, 1000)]
        else:
            names = list(CASES)
            rng.shuffle(names)
            trials = [(seed, order, 0, names), (seed, order.translate(str.maketrans("CD", "XA")), 0, names)]
        rng.shuffle(trials)
        yield from trials


def window(name, cases=CASES):
    return (8, 16) if cases[name][0] >= 8192 else (16, 80)


def check_context(row, cases=CASES):
    name = row["case"]
    length, stride, scale = cases[name]
    warmup, n = window(name, cases)
    strict = (length - 1) // 16
    capacity = BATCH * ((length+15)//16 + 2) * scale
    require(row["capacity"] == capacity, "wrong pool size")
    for mode in ("warm", "reset"):
        stats = row[mode]
        if mode == "reset" and "C" not in row["runs"]:
            require(not stats, "unexpected reset")
            continue
        require(len(stats) == warmup+n, "missing batch history")
        for idx, (prior, shared, evicted, misses, indexed) in enumerate(stats):
            require(all(type(x) is int and x >= 0 for x in (prior, shared, evicted, misses, indexed))
                    and shared == 12 * strict and prior + shared <= BATCH * strict
                    and misses <= 20 and indexed <= capacity, "invalid KV counters")
            if mode == "reset" or idx == 0:
                require((prior, evicted, misses, indexed) == (0, 0, 20, 20 * (length//16)),
                        "invalid empty-pool state")
            elif idx >= warmup:
                require(prior > 0, "missing warm reuse")
                if stride == 0 or scale == 4:
                    require((prior, evicted, misses) == (20*strict, 0, 0), "resident set not retained")
                elif length == 65:
                    require(prior == (20-stride)*strict and evicted > 0 and misses == stride,
                            "unexpected churn")


def measure(row, samples, cases=CASES):
    if row["period"]:
        count, nanos, elapsed, writes, release, hits, misses = samples
        result = metrics(row, [count, nanos, elapsed, writes])
        # Both scheduled traces replace eight distinct documents per batch.
        # The ring wraps exactly after the measured window. Each new document
        # misses once, then matching stops for the remainder of that request.
        length, stride, scale = cases[row["case"]]
        require(row["case"] in ("half", "three") and stride == 8 and scale == 1
                and window(row["case"], cases)[1] * stride % 64 == 0, "unexpected writer workload")
        pages = (length - 1) // 16
        require(all(type(x) is int and x >= 0 for x in (release, hits, misses))
                and nanos + release <= elapsed and hits == count * (BATCH - stride) * pages
                and misses == count * stride, "invalid concurrent samples")
        result["cycle_ns"] = (nanos + release) / (count*BATCH)
        return result
    warmup, n = window(row["case"], cases)
    require(len(samples) == warmup+n and all(type(t) is int and t > 0 for pair in samples for t in pair)
            and all(len(pair) == 2 for pair in samples), "bad batch timings")
    times = samples[warmup:]
    return dict(ns=median(a for a, _ in times)/BATCH,
                cycle_ns=median(a+b for a, b in times)/BATCH,
                release_ns=median(b for _, b in times)/BATCH)


def analyze(data):
    groups, history_by_case, counters = {}, {}, {}
    for scheduled in (False, True):
        for trial, (seed, order, period, names) in zip(data["scheduled" if scheduled else "fixed"],
                                                       design(scheduled), strict=True):
            for row, name in zip(trial, names, strict=True):
                require((row["case"], row["seed"], row["period"], "".join(row["runs"]))
                        == (name, seed, period, order), "changed workload")
                check_context(row)
                require(history_by_case.setdefault((name, seed), row["warm"]) == row["warm"],
                        "nonreproducible allocator history")
                if "C" in order:
                    skip = window(name)[0]
                    counters.setdefault(name, []).extend(row["warm"][skip:])
                mode = str(1000000//period) if period else "fixed" if "C" in order else "control"
                groups.setdefault(mode+"/"+name, []).append({
                    k: measure(row, v) for k, v in row["runs"].items()})
    summary = {}
    for name, trials in groups.items():
        pairs = ("GE", "DC", "EC", "GD") if name.startswith("fixed/") else ("GE", "AX", "XE", "AG")
        summary[name] = {m: dict(
            arms={a: median(t[a][m] for t in trials) for a in sorted(trials[0])},
            ratios={x+y: distribution([t[x][m]/t[y][m] for t in trials]) for x, y in pairs}
        ) for m in trials[0]["E"]}
    return dict(results=summary, counters={
        k: dict(batches=len(v), totals=[sum(col) for col in zip(*v, strict=True)]) for k, v in counters.items()
    })


def verify(folder):
    def read(name):
        return json.loads((folder / name).read_bytes())
    doc = read("manifest.json")
    require(not validate(doc, folder), "manifest or checksum error")
    receipt = read("source.json")
    require(receipt["lab"] == doc["lab_commit"] == doc["candidate_commit"]
            and receipt["upstream"] == doc["upstream_commit"] == doc["baseline_commit"] == REVISION
            and receipt["binary"] == doc["design"]["binary"], "source mismatch")
    for path, digest in receipt["inputs"].items():
        require(sha((ROOT / path).read_bytes()) == digest, "changed benchmark input")
    for i, query in enumerate(QUERIES):
        prior = read(f"memory-{i}.json")
        require(prior["query"] == query and prior["history_commit"] == receipt["lab"]
                and [item["id"] for item in prior["records"]] ==
                doc["memory_search"]["related_evidence_ids" if i else "evidence_ids"], "history mismatch")
    result = analyze(json.loads(gzip.decompress((folder / "samples.json.gz").read_bytes())))
    require(result == read("summary.json") and result["counters"] == read("counters.json"),
            "summary differs from raw data")
    print("Verified", len(result["results"]), "groups and", len(result["counters"]), "allocator histories")


def run(repo, out):
    if subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT):
        raise ValueError("clean lab checkout required")
    prior = history(QUERIES)
    out.mkdir(parents=True, exist_ok=False)
    for i, data in enumerate(prior):
        (out / f"memory-{i}.json").write_bytes(data)
    with TemporaryDirectory() as work:
        exe, receipt = build(repo, Path(work) / "owners", extension=extend)
        receipt["lab"] = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
        write_json(out / "source.json", receipt)
        rows = {"fixed": [], "scheduled": []}
        for phase in rows:
            for i, (seed, order, period, names) in enumerate(design(phase == "scheduled")):
                args = [",".join(map(str, (name, *CASES[name]))) for name in names]
                raw = subprocess.check_output([exe, str(seed), order, str(period), *args], timeout=180)
                trial = [json.loads(line) for line in raw.splitlines()]
                for row in trial:
                    check_context(row)
                rows[phase].append(trial)
                if (i+1) % 4 == 0:
                    print(phase, i+1, "/ 48", flush=True)
    (out / "samples.json.gz").write_bytes(gzip.compress(
        json.dumps(rows, separators=(",", ":")).encode(), mtime=0))
    summary = analyze(rows)
    write_json(out / "summary.json", summary)
    write_json(out / "counters.json", summary["counters"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upstream", type=Path, default=ROOT / ".cache/upstream")
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--output", type=Path)
    action.add_argument("--verify", type=Path)
    args = parser.parse_args()
    if args.verify:
        verify(args.verify)
    else:
        run(args.upstream, args.output)
