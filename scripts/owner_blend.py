"""BLK-015. Mix first-block misses and complete hits within each reader."""

from random import Random

from scripts.outside_owners import stats
from scripts.owner_bound import verify_run as replay
from scripts.owner_campaign import execute
from scripts.owner_probe import PATCHES, probe, replace_once
from scripts.owner_pulse import cases as paired

QUERIES = (
    "BLK-015 Apple M6 CPU query_owners guarded reuse one block mixed hit miss fractions 1 4 8 readers",
    "BLK-015 rank bound first-block probe sparse dense miss writer tail failures calibration",
)
# Readers, slots per rank, prompt length, layout, misses per 100 lookups.
WORKLOADS = {
    "balanced": (4, 23, 65, 0, 50),
    "single": (1, 23, 65, 0, 50),
    "eight": (8, 23, 65, 0, 50),
    "mostly-miss": (4, 23, 65, 0, 90),
    "mostly-hit": (4, 23, 65, 0, 10),
    "sparse": (4, 1, 65, 0, 50),
    "dense": (4, 64, 65, 0, 50),
    "last": (4, 23, 65, 4, 50),
    "three": (4, 23, 193, 0, 50),
    "miss": (4, 23, 65, 0, 100),
}
SHAPES = {name: (readers, slots, 1024, prompt, 128, layout, None)
          for name, (readers, slots, prompt, layout, _) in WORKLOADS.items()}


def blend(crate):
    probe(crate)
    path = crate / "src/scheduled.rs"
    replace_once(path, "'E' => evaluate!", "'E' | 'C' => evaluate!")
    # Only the first and last labels occur in the timed sequences.
    replace_once(path, "[64, 128, 192, 256, full]", "[0, 64, 128, 192, full]")


def cases(codes="ECGA"):
    for name, load, seed, order, trace, config in paired(codes, shapes=SHAPES, shuffle=41):
        pace, shape = name.split("-", 1)
        readers, _, _, _, misses = WORKLOADS[shape]
        trace["patterns"] = []
        for reader in range(readers):
            pattern = list("0" * misses + "4" * (100 - misses))
            Random(41000 + seed * 10 + reader).shuffle(pattern)
            trace["patterns"].append("".join(pattern))
        trace["gaps_us"] = ([1530] + [10] * 7) * 64 if pace == "burst" else [200] * 512
        yield name, load, seed, order, trace, config


def analyze(rows):
    return stats(rows, "ECGA", comparisons=("EG", "CA", "EC", "GA", "EA"), design=cases)


def verify_run(folder):
    return replay(folder, patches=PATCHES, label="blend", analysis=analyze)


if __name__ == "__main__":
    execute(__doc__, QUERIES, PATCHES, blend, cases, verify_run, analyze)
