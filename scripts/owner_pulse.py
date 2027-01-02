"""BLK-015. Compare the third scalar to eager and lazy at 1,000 scheduled updates/s."""

from itertools import permutations
import json
from random import Random

from scripts.blk015 import ROOT, sha
from scripts.lazy_owners import verified_samples
from scripts.outside_owners import stats
from scripts.owner_campaign import execute
from scripts.owner_triple import PATCHES, build_input, prepare_pair
from scripts.scheduled_owners import inputs
from scripts.verify_blk015 import require

QUERIES = (
    "BLK-015 Apple M6 CPU query_owners third scalar mixed prefix lock pulse slower write arrivals occupancy",
    "BLK-015 writer p95 sparse depth long hits sustained scheduling noise failures",
)
# Readers, slots per rank, resident length, prompt length, write length, miss, depth label.
SHAPES = {
    "third-early": (1, 1, 1024, 193, 128, 0, 0),
    "third-diverge": (1, 1, 1024, 193, 128, 0, 1),
    "third-full": (1, 1, 1024, 193, 128, 0, 2),
    "third-four": (4, 23, 1024, 193, 128, 0, 2),
    "sparse-full": (1, 1, 1024, 513, 128, 0, 1),
    "sparse-mix": (1, 1, 1024, 513, 128, 0, None),
    "dense-mix": (1, 64, 1024, 513, 128, 0, None),
    "miss": (4, 64, 1024, 513, 128, 1, None),
    "long-one": (1, 23, 32768, 32769, 128, 0, None),
    "long-four": (4, 23, 32768, 32769, 128, 0, None),
    "long-early": (4, 23, 32768, 32769, 128, 0, 0),
    "long-deep": (4, 23, 32768, 32769, 128, 0, 4),
    "long-both": (4, 23, 32768, 32769, 32768, 0, None),
    "idle": (0, 23, 32768, 32769, 32768, 0, None),
}


def pulse(crate):
    prepare_pair(crate)
    path = crate / "src/scheduled.rs"
    s = path.read_text()
    for old, new in (("shape.len() == 3", "shape.len() == 4"),
                     ("'D' => evaluate!(crate::deferred::", "'E' => evaluate!(crate::slots::"),
                     ("'T' => evaluate!", "'T' | 'A' => evaluate!")):
        require(s.count(old) == 1, "unexpected Rust dispatch")
        s = s.replace(old, new)
    path.write_text(s)


def cases(codes="ELTA", *, shapes=SHAPES, shuffle=35):
    rng = Random(shuffle)
    orders = list(permutations(codes))
    rng.shuffle(orders)
    for seed, order in enumerate(orders):
        batch = []
        for name, (readers, *config, depth) in shapes.items():
            for pace in ("steady", "burst"):
                trace = inputs(f"1000-equal-{readers}", seed)
                if pace == "burst":
                    trace["gaps_us"] = ([7930] + [10] * 7) * 64
                if depth is not None:
                    trace["patterns"] = [str(depth) * 100] * readers
                trace["config"] = config
                batch.append((pace + "-" + name, 0, seed, "".join(order), trace,
                              [",".join(map(str, config))]))
        rng.shuffle(batch)
        yield from batch


def analyze(rows):
    return stats(rows, "ELTA", comparisons=("EL", "ET", "LT", "TA", "EA"), design=cases)


def verify_run(folder):
    raw, mode, summary = verified_samples(folder)
    source = json.loads((folder / "source.json").read_text())
    for name in PATCHES:
        data = (ROOT / "benchmarks/cpu-owners" / name).read_bytes()
        require(source["patches"][name] == sha(build_input(name, data)), "incorrect build input")
    require(mode == "pulse" and analyze(raw) == summary, "campaign summary mismatch")
    return summary


if __name__ == "__main__":
    execute(__doc__, QUERIES, PATCHES, pulse, cases, verify_run, analyze)
