"""BLK-015. Vary final-pass prefix comparisons with a fixed first guide."""

from collections import defaultdict
import json
from random import Random

from scripts.blk015 import ROOT, sha
from scripts.lazy_owners import verified_samples
from scripts.owner_costs import PATCHES, distribution, measures, probe
from scripts.scheduled_owners import inputs
from scripts.sustained_owners import execute
from scripts.verify_blk015 import require

QUERIES = (
    "BLK-015 Apple M6 CPU query_owners repeated scans mixed residual chain final comparisons deep",
    "BLK-015 lock reacquisition reference counting lazy match depth failures",
)
ORDERS = ("0bdc", "bc0d", "cdb0", "d0cb")
SHAPES = ("64-1", "4096-1", "32704-1", "mixed-1", "mixed-4w")


def cases():
    rng = Random(26)
    for rep in range(3):
        orders = list(ORDERS)
        rng.shuffle(orders)
        for i, order in enumerate(orders):
            seed = 4*rep + i
            shapes = list(SHAPES)
            rng.shuffle(shapes)
            for shape in shapes:
                depth, kind = shape.split("-")
                writer = kind.endswith("w")
                work = inputs(f"burst-equal-{kind[0]}", seed)
                if depth != "mixed":
                    work["patterns"] = [dict(zip(("64", "4096", "32704"), "024"))[depth]*100]
                # Adjacent processes, balanced direction in every four-row block.
                for flag in ("fa" if (rep+i) % 2 else "af"):
                    yield shape + "-" + flag, 0, seed, order, work, [flag + ("w" if writer else "")]


def stats(rows):
    groups = defaultdict(dict)
    for row, (name, load, seed, order, work, _) in zip(rows, cases(), strict=True):
        require((row["shape"], row["load"], row["seed"], row["order"], row["inputs"])
                == (name, load, seed, order, work)
                and [r["arm"] for r in row["runs"]] == list(order), "wrong workload or order")
        shape, flag = name.rsplit("-", 1)
        trial = groups[shape].setdefault(seed, dict(order=order, first=flag))
        trial[flag] = {r["arm"]: measures(work, r, shape.endswith("w")) for r in row["runs"]}
    results = {}
    for shape, trials in groups.items():
        group = dict(trials=list(trials.values()))
        for metric in trials[0]["a"]["0"]["sustained"]:
            samples = defaultdict(list)
            for t in trials.values():
                for label in "fa":
                    v = {k: a["sustained"][metric] for k, a in t[label].items()}
                    for k, value in v.items():
                        samples[label+k].append(value)
                    samples[label+"_chain_lazy"].append(v["d"]-v["c"])
                    samples[label+"_chain_probe"].append(v["d"]-v["b"])
                for key in ("0", "b", "c", "d", "_chain_lazy", "_chain_probe"):
                    samples["delta"+key].append(samples["a"+key][-1]-samples["f"+key][-1])
            group[metric] = {k: distribution(v) for k, v in samples.items()}
        results[shape] = group
    return results


def verify_run(folder):
    raw, mode, summary = verified_samples(folder)
    source = json.loads((folder / "source.json").read_text())
    previous = json.loads((folder.parent / "m6-25/source.json").read_text())
    for name in PATCHES:
        require(source["patches"][name] == sha((ROOT / "benchmarks/cpu-owners" / name).read_bytes()),
                "incorrect implementation or harness")
    require(source["binary"] == previous["binary"], "different measured binary")
    require(mode == "prefix-cost" and stats(raw) == summary, "prefix cost summary mismatch")
    return summary


if __name__ == "__main__":
    execute(__doc__, QUERIES, PATCHES, probe, cases, verify_run, stats, cycles=2)
