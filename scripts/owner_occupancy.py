"""BLK-015. Cross owner table occupancy with fixed and mixed prefix depths."""

from itertools import permutations
import json
from random import Random
from statistics import median

from scripts.blk015 import ROOT, sha
from scripts.lazy_owners import verified_samples
from scripts.outside_owners import stats
from scripts.owner_second_block import PATCHES, prepare_pair
from scripts.scheduled_owners import inputs
from scripts.sustained_owners import execute
from scripts.verify_blk015 import require

QUERIES = (
    "BLK-015 Apple M6 CPU query_owners sparse regression cache occupancy match depth second block",
    "BLK-015 513 token lazy chain reader throughput failures repeated scans hash loop lock reacquisition",
)
SLOTS = (1, 2, 4, 8, 16, 32, 64)


def cases(codes="LZS"):
    rng = Random(23)
    for rep in range(2):
        orders = list(permutations(codes))
        rng.shuffle(orders)
        for i, order in enumerate(orders):
            seed = 6 * rep + i
            trace = inputs("burst-equal-1", seed)
            mixed, = trace["patterns"]
            # The harness clamps every nonzero depth label to 513 - 1.
            patterns = {"64": "0" * 100, "512": "1" * 100, "mix": mixed,
                        "two": mixed.translate(str.maketrans("234", "111")),
                        "group": "0" * 20 + "1" * 80}
            batch = []
            for slots in SLOTS:
                config = [slots, 1024, 513, 128, 0]
                for kind, pattern in patterns.items():
                    if kind in ("two", "group") and slots not in (1, 64):
                        continue
                    work = dict(trace, config=config, patterns=[pattern])
                    batch.append((f"{slots:02}-{kind}", 0, seed, "".join(order), work,
                                  [",".join(map(str, config))]))
            rng.shuffle(batch)
            yield from batch


def analyze(rows):
    return stats(rows, "LZS", comparisons=("LZ", "LS", "ZS"), design=cases)


def contrasts(summary, base="L", phase="sustained"):
    """Paired differences in ns per completed lookup for a single reader."""
    def gap(slots, kind, seed):
        trial = summary[f"{slots:02}-{kind}"]["trials"][seed]
        require(trial["seed"] == seed, "unpaired block")
        return 1e9 / trial["S"][phase]["reads_per_s"] - 1e9 / trial[base][phase]["reads_per_s"]

    def bounds(values):
        v = sorted(values)
        return median(v), v[1], v[-2]

    result = {}
    for slots in SLOTS:
        rows = []
        for seed in range(12):
            early, full, mix = (gap(slots, k, seed) for k in ("64", "512", "mix"))
            expected = 0.2 * early + 0.8 * full
            row = dict(early=early, full=full, mixed=mix, predicted=expected,
                       residual=mix - expected, depth=full - early)
            if slots in (1, 64):
                two = gap(slots, "two", seed)
                grouped = gap(slots, "group", seed)
                row.update(labels=mix - two, switching=two - grouped, grouped=grouped)
            rows.append(row)
        result[slots] = {key: bounds(r[key] for r in rows) for key in rows[0]}
    result["dense_minus_sparse"] = {
        k: bounds(gap(64, k, i) - gap(1, k, i) for i in range(12))
        for k in ("64", "512", "mix", "two", "group")
    }
    return result


def verify_run(folder):
    raw, mode, summary = verified_samples(folder)
    source = json.loads((folder / "source.json").read_text())
    previous = json.loads((folder.parent / "m6-28/source.json").read_text())
    require(source["modules"] == previous["modules"], "changed Rust modules")
    for name in PATCHES:
        require(source["patches"][name] == sha((ROOT / "benchmarks/cpu-owners" / name).read_bytes()),
                "incorrect implementation or harness")
    require(mode == "occupancy" and analyze(raw) == summary, "occupancy summary mismatch")
    return summary


if __name__ == "__main__":
    execute(__doc__, QUERIES, PATCHES, prepare_pair, cases, verify_run, analyze)
