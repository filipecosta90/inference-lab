"""BLK-015. Store up to eight strict prompt block hashes inline."""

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
    "BLK-015 Apple M6 CPU query_owners inline buffer eight block hashes heap allocation short prompts",
    "BLK-015 fixed first two comparisons sparse 512 token mixed occupancy early reader writer failures",
)
PATCHES = ("fixed.patch", "inline.patch", "outside-harness.patch", "outside_tests.rs",
           "chain_tests.rs", "second_tests.rs", "fixed_tests.rs", "inline_tests.rs")


def prepare_pair(crate):
    prepare(crate, ("fixed", "inline"), 'include!("../chain_tests.rs");\n'
            'const LOCAL_SECOND: bool = true;\ninclude!("../second_tests.rs");\n'
            'include!("../fixed_tests.rs");\n')
    src = crate / "src"
    # Round the expected depth for the last partial block of a 576-token prompt.
    scheduled = src / "scheduled.rs"
    text = scheduled.read_text()
    require(text.count("d.min(prompt - 1)") == 1, "unexpected depth calculation")
    scheduled.write_text(text.replace("d.min(prompt - 1)", "d.min((prompt - 1) / 64 * 64)"))
    with (src / "main.rs").open("a") as entry:
        entry.write('\n#[cfg(test)]\nmod allocation_tests { include!("../inline_tests.rs"); }\n')
    base = (src / "fixed.rs").read_text()
    candidate = (src / "inline.rs").read_text()
    start = candidate.index("        // Only filled hashes")
    end = candidate.index("        let mut hash = first_h;", start)
    old = base[base.index("        let mut prompt_blks = Vec::with_capacity(blocks.len());"):
               base.index("        let mut hash = first_h;")]
    normalized = (candidate[:start] + old + candidate[end:]).replace("filled.min(", "prompt_blks.len().min(")
    normalized = normalized.replace("m == filled", "m == prompt_blks.len()")
    for indent in (12, 28):
        normalized = normalized.replace("prompt_blks[filled] = hash;\n" + " " * indent + "filled += 1;",
                                        "prompt_blks.push(hash);")
    require(normalized == base, "changes outside hash storage")


def cases(codes="LFI"):
    yield from previous(codes)
    rng = Random(23)
    for rep in range(2):
        orders = list(permutations(codes))
        rng.shuffle(orders)
        for i, order in enumerate(orders):
            seed = 6 * rep + i
            batch = []
            # Label 1 holds the match at 512. Label 2 matches all nine blocks.
            for length, label in ((576, 1), (577, 1), (577, 2)):
                config = [1, 1024, length, 128, 0]
                work = dict(inputs("burst-equal-1", seed), config=config, patterns=[str(label) * 100])
                name = f"edge-{length}-{512 if label == 1 else 576}"
                batch.append((name, 0, seed, "".join(order), work, [",".join(map(str, config))]))
            rng.shuffle(batch)
            yield from batch


def analyze(rows):
    return stats(rows, "LFI", comparisons=("LF", "LI", "FI"), design=cases)


def verify_run(folder):
    raw, mode, summary = verified_samples(folder)
    source = json.loads((folder / "source.json").read_text())
    for name in PATCHES:
        require(source["patches"][name] == sha((ROOT / "benchmarks/cpu-owners" / name).read_bytes()),
                "incorrect implementation or harness")
    require(mode == "inline" and analyze(raw) == summary, "inline summary mismatch")
    return summary


if __name__ == "__main__":
    execute(__doc__, QUERIES, PATCHES, prepare_pair, cases, verify_run, analyze)
