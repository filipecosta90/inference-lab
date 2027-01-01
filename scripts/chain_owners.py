"""BLK-015. Limit hashing outside the lock with one immutable hash chain."""

import json

from scripts.blk015 import ROOT, sha
from scripts.lazy_owners import verified_samples
from scripts.outside_owners import cases, prepare, stats
from scripts.sustained_owners import execute
from scripts.verify_blk015 import require

QUERIES = (
    "BLK-015 Apple M6 CPU query_owners immutable hash chain outside lock lazy hashing miss throughput",
    "BLK-015 snapshot regression reference counting writer cost early divergence failures",
)
PATCHES = ("chain.patch", "hybrid.patch", "outside-harness.patch", "outside_tests.rs", "chain_tests.rs")


def guided(crate):
    prepare(crate, ("chain", "hybrid"), 'include!("../chain_tests.rs");\n')


def analyze(rows):
    return stats(rows, "LCH")


def verify_run(folder):
    raw, mode, summary = verified_samples(folder)
    source = json.loads((folder / "source.json").read_text())
    for name in PATCHES:
        require(source["patches"][name] == sha((ROOT / "benchmarks/cpu-owners" / name).read_bytes()),
                "incorrect implementation or harness patch")
    require(mode == "chain" and analyze(raw) == summary, "chain summary mismatch")
    return summary


if __name__ == "__main__":
    execute(__doc__, QUERIES, PATCHES, guided, lambda: cases("LCH"), verify_run, analyze)
