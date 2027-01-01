"""BLK-015. Stress ownership snapshots with misses, occupancy and larger writes."""

from itertools import permutations
import json
from random import Random

from scripts.blk015 import ROOT, sha
from scripts.lazy_owners import verified_samples
from scripts.scheduled_owners import inputs
from scripts.sustained_owners import PATCHES as BASE_PATCHES
from scripts.sustained_owners import execute, extract, phases, snapshot, summarize
from scripts.verify_blk015 import require

QUERIES = (
    "BLK-015 Apple M6 CPU immutable snapshot writer long registrations short prompts misses lazy regressions",
    "BLK-015 owner index writer cost memory occupancy 64 slots tenants failures",
)
PATCHES = (*BASE_PATCHES, "guarded-snapshot.patch", "stress.patch")
# Readers, slots per rank, resident tokens, prompt tokens, inserted tokens, first-token miss
CASES = {
    "idle-short": (0, 64, 1024, 513, 128, 0),
    "idle-long": (0, 23, 32768, 32769, 32768, 0),
    "sparse": (1, 1, 1024, 513, 128, 0),
    "short-1": (1, 64, 1024, 513, 128, 0),
    "short-4": (4, 64, 1024, 513, 128, 0),
    "miss-1": (1, 64, 1024, 513, 128, 1),
    "miss-4": (4, 64, 1024, 513, 128, 1),
    "long-miss": (4, 23, 32768, 32769, 128, 1),
    "long-read": (4, 23, 32768, 32769, 128, 0),
    "long-both": (4, 23, 32768, 32769, 32768, 0),
}


def guarded(crate):
    snapshot(crate)
    extract(crate, PATCHES[2:], "guarded")


def cases():
    rng = Random(22)
    for rep in range(2):
        batch = []
        for name, (readers, *config) in CASES.items():
            orders = list(permutations("LSG"))
            rng.shuffle(orders)
            for i, order in enumerate(orders):
                seed = 6 * rep + i
                shape = f"burst-equal-{readers}" if readers else "burst-idle-0"
                work = dict(inputs(shape, seed), config=config)
                batch.append((name, 0, seed, "".join(order), work, [",".join(map(str, config))]))
        rng.shuffle(batch)
        yield from batch


def stats(rows):
    groups = {}
    for row, (name, load, seed, order, work, _) in zip(rows, cases(), strict=True):
        require((row["shape"], row["load"], row["seed"], row["order"], row["inputs"])
                == (name, load, seed, order, work)
                and [r["arm"] for r in row["runs"]] == list(order), "wrong workload or order")
        arms = {r["arm"]: phases(work, r) for r in row["runs"]}
        groups.setdefault(name, []).append(dict(seed=seed, order=order, **arms))
    return summarize(groups, "LSG", ("LS", "LG"))


def verify_run(folder):
    raw, mode, summary = verified_samples(folder)
    source = json.loads((folder / "source.json").read_text())
    for name in PATCHES:
        require(source["patches"][name] == sha((ROOT / "benchmarks/cpu-owners" / name).read_bytes()),
                "incorrect implementation or harness patch")
    require(mode == "stress" and stats(raw) == summary, "stress summary mismatch")
    return summary


if __name__ == "__main__":
    execute(__doc__, QUERIES, PATCHES, guarded, cases, verify_run, stats)
