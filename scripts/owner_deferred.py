"""BLK-015. Allocate the owner lookup vector only to extend past two local hashes."""

import json
from itertools import permutations
from random import Random

from scripts.blk015 import ROOT, sha
from scripts.lazy_owners import verified_samples
from scripts.outside_owners import prepare, stats
from scripts.owner_fixed import cases as previous
from scripts.scheduled_owners import inputs
from scripts.sustained_owners import execute
from scripts.verify_blk015 import require

QUERIES = (
    "BLK-015 Apple M6 CPU query_owners defer heap allocation third block scalar hashes Vec",
    "BLK-015 sparse early divergence fixed inline push full matches mixed writer regressions",
)
PATCHES = ("fixed.patch", "deferred.patch", "outside-harness.patch", "outside_tests.rs",
           "chain_tests.rs", "second_tests.rs", "fixed_tests.rs", "inline_tests.rs", "deferred_tests.rs")


def prepare_pair(crate):
    prepare(crate, ("fixed", "deferred"), 'include!("../chain_tests.rs");\n'
            'const LOCAL_SECOND: bool = true;\ninclude!("../second_tests.rs");\n'
            'include!("../fixed_tests.rs");\n')
    src = crate / "src"
    # Add a two-block divergence label only for the new boundary cases.
    scheduled = src / "scheduled.rs"
    text = scheduled.read_text()
    old = "d.min(prompt - 1)"
    require(text.count(old) == 1, "unexpected depth calculation")
    scheduled.write_text(text.replace(old, "if prompt <= 193 && d == 512 { 128 } "
                                      "else { d.min((prompt - 1) / 64 * 64) }"))
    counter, marker, _ = (crate / "inline_tests.rs").read_text().partition("#[test]")
    require(marker and "fn measured(" in counter, "missing allocation counter")
    (src / "allocation_tests.rs").write_text(counter + 'include!("../deferred_tests.rs");\n')
    with (src / "main.rs").open("a") as entry:
        entry.write('\n#[cfg(test)] mod allocation_tests;\n')
    base = (src / "fixed.rs").read_text()
    candidate = (src / "deferred.rs").read_text()
    prefix = "        let (blocks, _) ="
    suffix = "                    // Bound rescans"
    require(candidate[:candidate.index(prefix)] == base[:base.index(prefix)] and
            candidate[candidate.index(suffix):] == base[base.index(suffix):],
            "changes outside the local prefix and allocation")


def cases(codes="LFD"):
    yield from previous(codes)
    rng = Random(23)
    for rep in range(2):
        orders = list(permutations(codes))
        rng.shuffle(orders)
        for i, order in enumerate(orders):
            seed = 6 * rep + i
            batch = []
            for length, depth in ((192, 128), (193, 64), (193, 128), (193, 192)):
                config = [1, 1024, length, 128, 0]
                work = dict(inputs("burst-equal-1", seed), config=config,
                            patterns=[str(depth // 64 - 1) * 100])
                name = f"edge-{length}-{depth}"
                batch.append((name, 0, seed, "".join(order), work, [",".join(map(str, config))]))
            rng.shuffle(batch)
            yield from batch


def analyze(rows):
    return stats(rows, "LFD", comparisons=("LF", "LD", "FD"), design=cases)


def verify_run(folder):
    raw, mode, summary = verified_samples(folder)
    source = json.loads((folder / "source.json").read_text())
    for name in PATCHES:
        require(source["patches"][name] == sha((ROOT / "benchmarks/cpu-owners" / name).read_bytes()),
                "incorrect implementation or harness")
    require(mode == "deferred" and analyze(raw) == summary, "deferred summary mismatch")
    return summary


if __name__ == "__main__":
    execute(__doc__, QUERIES, PATCHES, prepare_pair, cases, verify_run, analyze)
