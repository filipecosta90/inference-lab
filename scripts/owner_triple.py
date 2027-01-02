"""BLK-015. Finish exactly three strict blocks with a lazy third scalar under the guard."""

from itertools import permutations
import json
from random import Random

from scripts.blk015 import ROOT, sha
from scripts.lazy_owners import verified_samples
from scripts.outside_owners import prepare, stats
from scripts.owner_deferred import cases as previous
from scripts.scheduled_owners import inputs
from scripts.sustained_owners import execute
from scripts.verify_blk015 import require

QUERIES = (
    "BLK-015 Apple M6 CPU query_owners third scalar exactly three complete blocks under read lock",
    "BLK-015 deferred Vec 193 sparse third comparison early writer failures inline regression",
)
PATCHES = ("deferred.patch", "triple.patch", "outside-harness.patch", "outside_tests.rs",
           "chain_tests.rs", "second_tests.rs", "fixed_tests.rs", "inline_tests.rs",
           "triple_tests.rs", "triple_alloc.rs")


LIMIT_EDITS = {
    "fixed_tests.rs": (b"end > 192", b"end > LOCAL_LIMIT"),
    "second_tests.rs": (b"LOCAL_SECOND { 192 }", b"LOCAL_SECOND { LOCAL_LIMIT }"),
}


def build_input(name, data):
    """The build receipt hashes the adapted tests inside the temporary crate."""
    if name not in LIMIT_EDITS:
        return data
    old, new = LIMIT_EDITS[name]
    require(data.count(old) == 1, "unexpected unlock test")
    return data.replace(old, new)


def prepare_pair(crate):
    prepare(crate, ("deferred", "triple"), 'include!("../chain_tests.rs");\n'
            'const LOCAL_SECOND: bool = true;\ninclude!("../second_tests.rs");\n'
            'include!("../fixed_tests.rs");\ninclude!("../triple_tests.rs");\n')
    src = crate / "src"
    base = (src / "deferred.rs").read_text()
    candidate = (src / "triple.rs").read_text()
    start = candidate.index("        // Exactly three complete")
    end = candidate.index("        let mut hash = second_h;", start)
    require(candidate[:start] + candidate[end:] == base, "changes outside three-block branch")
    for name, limit in (("deferred", 192), ("triple", 256)):
        path = src / (name + ".rs")
        path.write_text(path.read_text().replace("mod tests {", "mod tests {\n"
                                                 f"const LOCAL_LIMIT: usize = {limit};"))
    for name in LIMIT_EDITS:
        path = crate / name
        path.write_bytes(build_input(name, path.read_bytes()))
    counter = (crate / "inline_tests.rs").read_text().split("#[test]")[0]
    (src / "allocation_tests.rs").write_text(counter + 'include!("../triple_alloc.rs");\n')
    with (src / "main.rs").open("a") as entry:
        entry.write('\n#[cfg(test)] mod allocation_tests;\n')
    path = src / "scheduled.rs"
    old = "let depths = DEPTHS.map(|d| if miss == 1 { 0 } else { d.min(prompt - 1) });"
    require(path.read_text().count(old) == 1, "unexpected depth calculation")
    path.write_text(path.read_text().replace(old, """
    let labels = if prompt <= 257 { [64, 128, 192, 256, 256] } else { DEPTHS };
    let depths = labels.map(|d| if miss == 1 { 0 } else { d.min((prompt - 1) / 64 * 64) });"""))


def cases(codes="LDT"):
    yield from previous(codes)
    rng = Random(23)
    for rep in range(2):
        orders = list(permutations(codes))
        rng.shuffle(orders)
        for i, order in enumerate(orders):
            seed = 6 * rep + i
            batch = []
            for length, slots, readers, depth in (
                (256, 1, 1, 128), (256, 1, 1, 192), (257, 1, 1, 192), (257, 1, 1, 256),
                (193, 1, 4, 192), (193, 23, 4, 128), (193, 23, 4, 192), (256, 64, 1, 192),
            ):
                config = [slots, 1024, length, 128, 0]
                work = dict(inputs(f"burst-equal-{readers}", seed), config=config,
                            patterns=[str(depth // 64 - 1) * 100] * readers)
                name = f"probe-{length}-{depth}-{slots}-{readers}"
                batch.append((name, 0, seed, "".join(order), work, [",".join(map(str, config))]))
            rng.shuffle(batch)
            yield from batch


def analyze(rows):
    return stats(rows, "LDT", comparisons=("LD", "LT", "DT"), design=cases)


def verify_run(folder):
    raw, mode, summary = verified_samples(folder)
    source = json.loads((folder / "source.json").read_text())
    for name in PATCHES:
        data = (ROOT / "benchmarks/cpu-owners" / name).read_bytes()
        require(source["patches"][name] == sha(build_input(name, data)),
                "incorrect implementation or harness")
    require(mode == "triple" and analyze(raw) == summary, "third scalar summary mismatch")
    return summary


if __name__ == "__main__":
    execute(__doc__, QUERIES, PATCHES, prepare_pair, cases, verify_run, analyze)
