"""BLK-015. Compare indexed and paired-slice hash extension on the same live chain."""

import json

from scripts.blk015 import ROOT, sha
from scripts.lazy_owners import verified_samples
from scripts.outside_owners import cases, prepare, stats
from scripts.sustained_owners import execute
from scripts.verify_blk015 import require

QUERIES = (
    "BLK-015 Apple M6 CPU query_owners chain mixed depth residual indexed hash loop traversal",
    "BLK-015 lazy reader regressions costs repeated scans Arc handoffs",
)
PATCHES = ("chain.patch", "zipped.patch", "outside-harness.patch", "outside_tests.rs", "chain_tests.rs")


def prepare_pair(crate):
    prepare(crate, ("chain", "zipped"), 'include!("../chain_tests.rs");\n')
    # Only the extension loop may change between the two extracted modules.
    def without_loop(name):
        text = (crate / "src" / name).read_text()
        return text[:text.index("// Bound rescans")], text[text.index("drop(guide);"):]
    require(without_loop("chain.rs") == without_loop("zipped.rs"), "unexpected chain changes")


def analyze(rows):
    return stats(rows, "LCZ", comparisons=("LC", "LZ", "CZ"))


def verify_run(folder):
    raw, mode, summary = verified_samples(folder)
    source = json.loads((folder / "source.json").read_text())
    for name in PATCHES:
        require(source["patches"][name] == sha((ROOT / "benchmarks/cpu-owners" / name).read_bytes()),
                "incorrect implementation or harness")
    require(mode == "hash-loop" and analyze(raw) == summary, "hash loop summary mismatch")
    return summary


if __name__ == "__main__":
    execute(__doc__, QUERIES, PATCHES, prepare_pair, lambda: cases("LCZ"), verify_run, analyze)
