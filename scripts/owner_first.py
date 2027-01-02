"""BLK-015. Reuse the first block hash directly on the one-block path."""

from scripts.owner_bound import PATCHES as ORIGINAL, bound, verify_run as replay
from scripts.outside_owners import stats
from scripts.owner_campaign import execute
from scripts.owner_pulse import cases as paired

QUERIES = (
    "BLK-015 Apple M6 CPU query_owners eager rank bound reuse first hash one strict block",
    "BLK-015 one block 65 tokens no allocation skip probe short prompt writer p95 regression failures",
)
PATCHES = (*ORIGINAL, "first.patch")
SHAPES = {
    "one-block": (4, 23, 1024, 65, 128, 0, 4),
    "tail": (4, 23, 1024, 128, 128, 0, 4),
    "miss": (4, 23, 1024, 65, 128, 1, 0),
    "shared": (4, 23, 1024, 193, 128, 0, 4),
}


def first(crate):
    bound(crate, single=True)


def cases(codes="ECSA"):
    for name, load, seed, order, trace, config in paired(codes, shapes=SHAPES, shuffle=39):
        burst = name.startswith("burst-")
        trace["gaps_us"] = ([1530] + [10] * 7) * 64 if burst else [200] * 512
        yield name, load, seed, order, trace, config


def analyze(rows):
    return stats(rows, "ECSA", comparisons=("ES", "EC", "SA", "CA", "EA"), design=cases)


def verify_run(folder):
    return replay(folder, patches=PATCHES, label="first", analysis=analyze)


if __name__ == "__main__":
    execute(__doc__, QUERIES, PATCHES, first, cases, verify_run, analyze)
