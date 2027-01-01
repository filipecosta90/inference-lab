"""BLK-015. Factorial isolation of lock, scan and Arc costs in CPU owner queries."""

from collections import defaultdict
import json
from random import Random
from statistics import mean, median

from scripts.blk015 import ROOT, sha
from scripts.chain_owners import PATCHES as CHAIN_PATCHES, guided
from scripts.lazy_owners import verified_samples
from scripts.scheduled_owners import WRITES, inputs, metrics
from scripts.sustained_owners import execute
from scripts.verify_blk015 import require

QUERIES = (
    "BLK-015 Apple M6 CPU query_owners isolate lock reacquisition repeated scans reference counting Arc throughput",
    "BLK-015 reader regression lazy immutable hash chain misses writer lock instrumentation failures",
)
PATCHES = (*CHAIN_PATCHES, "cost.rs")
ARMS = "0123456789abcd"
SHAPES = ("early-1", "early-4", "early-4w", "front-1", "late-1", "late-4w",
          "mixed-1", "mixed-4", "mixed-4w")


def probe(crate):
    guided(crate)
    src = crate / "src"
    with (src / "chain.rs").open("a") as stream:
        stream.write('\ninclude!("../cost.rs");\n')
    p = src / "main.rs"
    s = p.read_text()
    require(s.count("scheduled::compare(shape, reverse, args);") == 1, "dispatch changed")
    p.write_text(s.replace("scheduled::compare(shape, reverse, args);",
                           "chain::costs::compare(shape, args);"))


def cases():
    # Even Williams square. Each arm occurs once per position and each
    # ordered pair occurs once as immediate neighbors across the 14 rows.
    rng = Random(25)
    labels = list(ARMS)
    rng.shuffle(labels)
    n = len(labels)
    offsets = [i//2 if i % 2 == 0 else -(i+1)//2 for i in range(n)]
    rows = list(range(n))
    rng.shuffle(rows)
    for seed, row in enumerate(rows):
        order = "".join(labels[(row+i) % n] for i in offsets)
        shapes = list(SHAPES)
        rng.shuffle(shapes)
        for shape in shapes:
            kind, readers = shape.split("-")
            count = int(readers[0])
            work = inputs(f"burst-equal-{count}", seed)
            if kind != "mixed":
                work["patterns"] = ["0"*100] * count
            flags = {"front": "f", "late": "l"}.get(kind, "a") + readers[1:]
            yield shape, 0, seed, order, work, [flags]


def measures(work, run, active):
    from scripts.scheduled_owners import reader_rate
    writes = run["writes_ns"]
    require(len(writes) == (2*WRITES if active else 0), "unexpected writer samples")
    patterns = work["patterns"].copy()
    require(len(run["reads"]) == len(patterns) and all(len(r) == 2 for r in run["reads"]),
            "missing reader phases")
    result = {}
    for i, label in enumerate(("first", "sustained")):
        reads = [r[i] for r in run["reads"]]
        rate = reader_rate(patterns, reads)
        values = dict(reader_ns=sum(r[5] for r in reads)/sum(sum(r[:5]) for r in reads),
                      reads_per_s=rate)
        if active:
            m = metrics(dict(work, patterns=patterns),
                        dict(writes_ns=writes[i*WRITES:(i+1)*WRITES], reads=reads),
                        previous_ns=sum(writes[WRITES-1]) if i else 0)
            values["writer_p95_us"] = m["response_p95_us"]
        result[label] = values
        for j, (pattern, counts) in enumerate(zip(patterns, reads, strict=True)):
            offset = sum(counts[:5]) % len(pattern)
            patterns[j] = pattern[offset:] + pattern[:offset]
    return result


def effects(v):
    """Marginal differences inside one process, positive means higher cost."""
    lock = lambda a, b: mean(v[i+b]-v[i+a] for i in range(4))
    toggle = lambda bit: mean(v[i+bit]-v[i] for i in range(12) if not i & bit)
    return dict(reacquire=lock(0, 4), move_hash=lock(4, 8), split=lock(0, 8),
                scan=toggle(2), arc=toggle(1),
                scan_split=mean(v[i+2]-v[i] for i in (8, 9)),
                arc_split=mean(v[i+1]-v[i] for i in (8, 10)),
                arc_scan_interaction=mean(v[i+3]-v[i+2]-v[i+1]+v[i] for i in (0, 4, 8)),
                actual_chain_vs_lazy=v[13]-v[12], all_on_vs_chain=v[11]-v[13])


def distribution(data):
    ordered = sorted(data)
    return dict(median=median(ordered), bounds=[ordered[1], ordered[-2]],
                positive=sum(x > 0 for x in ordered))


def stats(rows):
    groups = defaultdict(list)
    for row, (shape, load, seed, order, work, _) in zip(rows, cases(), strict=True):
        require((row["shape"], row["load"], row["seed"], row["order"], row["inputs"])
                == (shape, load, seed, order, work)
                and [r["arm"] for r in row["runs"]] == list(order), "wrong workload or order")
        arms = {r["arm"]: measures(work, r, shape.endswith("w")) for r in row["runs"]}
        groups[shape].append(dict(order=order, seed=seed, arms=arms))
    output = {}
    for shape, trials in groups.items():
        group = dict(trials=trials)
        for metric in trials[0]["arms"]["0"]["sustained"]:
            samples = [[t["arms"][arm]["sustained"][metric] for arm in ARMS] for t in trials]
            group[metric] = dict(medians=dict(zip(ARMS, map(median, zip(*samples)), strict=True)))
            if metric != "reads_per_s":
                contrasts = [effects(s) for s in samples]
                group[metric]["effects"] = {key: distribution(c[key] for c in contrasts)
                                            for key in contrasts[0]}
        output[shape] = group
    return output


def verify_run(folder):
    raw, mode, summary = verified_samples(folder)
    source = json.loads((folder / "source.json").read_text())
    for name in PATCHES:
        require(source["patches"][name] == sha((ROOT / "benchmarks/cpu-owners" / name).read_bytes()),
                "incorrect implementation or harness")
    require(mode == "costs" and stats(raw) == summary, "cost summary mismatch")
    return summary


if __name__ == "__main__":
    execute(__doc__, QUERIES, PATCHES, probe, cases, verify_run, stats, cycles=2)
