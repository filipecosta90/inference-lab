"""BLK-015. Skip later slots once a rank has the maximum strict match."""

from scripts.outside_owners import stats
from scripts.owner_before import PATCHES as ORIGINAL, replay, specialize
from scripts.owner_campaign import execute
from scripts.owner_pulse import cases as paired
from scripts.verify_blk015 import require

QUERIES = (
    "BLK-015 Apple M6 CPU query_owners skip rank maximum 192 tokens redundant entries",
    "BLK-015 third scalar mixed occupancy cold first last insertion order full miss regression writer failures",
)
PATCHES = ("rankskip.patch", *ORIGINAL[1:])
# Layout 0 has shared residents, 1 forces misses, 2..4 put one hot entry
# first, middle or last among cold entries. 5 and 6 use 128-token peers.
SHAPES = {
    name: (readers, slots, 1024, 193, 128, layout, depth)
    for name, readers, slots, layout, depth in (
        ("shared", 4, 23, 0, 2), ("first", 4, 23, 2, 2),
        ("middle", 4, 23, 3, 2), ("last", 4, 23, 4, 2),
        ("near-first", 4, 23, 5, 2), ("near-last", 4, 23, 6, 2),
        ("mix", 4, 23, 3, None), ("mix-shared", 4, 23, 0, None),
        ("early", 4, 23, 0, 0), ("diverge", 4, 23, 0, 1),
        ("miss", 4, 23, 1, 0), ("single", 1, 1, 0, 2),
        ("sparse", 4, 1, 0, 2), ("dense", 4, 64, 0, 2),
    )
}


def layouts(crate):
    path = crate / "src/scheduled.rs"
    old = "let s = branch(resident, resident - 1, 100 + (rank * slots + slot) as u32);"
    require(path.read_text().count(old) == 1, "unexpected resident construction")
    path.write_text(path.read_text().replace(old, """
                        let hot = match miss {
                            0 | 1 => slot,
                            2 | 5 => 0,
                            3 => slots / 2,
                            4 | 6 => slots - 1,
                            _ => unreachable!(),
                        };
                        let pos = if slot == hot { resident - 1 }
                            else if miss >= 5 { 128 } else { 0 };
                        let s = branch(resident, pos, 100 + (rank * slots + slot) as u32);"""))


def rank(crate):
    specialize(crate, ("triple", "rankskip"))
    layouts(crate)


def cases(codes="ETRA"):
    yield from paired(codes, shapes=SHAPES, shuffle=37)


def analyze(rows):
    return stats(rows, "ETRA", comparisons=("ET", "ER", "TR", "RA", "EA"), design=cases)


def verify_run(folder):
    return replay(folder, PATCHES, "rank", analyze)


if __name__ == "__main__":
    execute(__doc__, QUERIES, PATCHES, rank, cases, verify_run, analyze)
