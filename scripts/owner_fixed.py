"""BLK-015. Compare explicit first-two-block checks with the generic second-block scan."""

import json

from scripts.blk015 import ROOT, sha
from scripts.lazy_owners import verified_samples
from scripts.outside_owners import cases as controls, prepare, stats
from scripts.owner_occupancy import cases as sweep
from scripts.sustained_owners import execute
from scripts.verify_blk015 import require

QUERIES = (
    "BLK-015 Apple M6 CPU query_owners specialize first two block comparisons sparse full matches",
    "BLK-015 512 token mixed occupancy second block paired slice lazy early writer regression",
)
PATCHES = ("second.patch", "fixed.patch", "outside-harness.patch", "outside_tests.rs",
           "chain_tests.rs", "second_tests.rs", "fixed_tests.rs")


def prepare_pair(crate):
    prepare(crate, ("second", "fixed"), 'include!("../chain_tests.rs");\n'
            'const LOCAL_SECOND: bool = true;\ninclude!("../second_tests.rs");\n'
            'include!("../fixed_tests.rs");\n')
    src = crate / "src"
    base = (src / "second.rs").read_text()
    candidate = (src / "fixed.rs").read_text()
    start = candidate.index("                // Block one matched.")
    end = candidate.index("                while m < common", start)
    require(candidate[:start] + "                let mut m = 1;\n" + candidate[end:] == base,
            "changes outside the fixed comparison")


def cases(codes="LSF"):
    yield from sweep(codes)
    # The sweep already includes sparse and short-1 as 01-mix and 64-mix.
    for case in controls(codes):
        if case[0] not in ("sparse", "short-1"):
            yield case


def analyze(rows):
    return stats(rows, "LSF", comparisons=("LS", "LF", "SF"), design=cases)


def verify_run(folder):
    raw, mode, summary = verified_samples(folder)
    source = json.loads((folder / "source.json").read_text())
    for name in PATCHES:
        require(source["patches"][name] == sha((ROOT / "benchmarks/cpu-owners" / name).read_bytes()),
                "incorrect implementation or harness")
    require(mode == "fixed" and analyze(raw) == summary, "fixed comparison summary mismatch")
    return summary


if __name__ == "__main__":
    execute(__doc__, QUERIES, PATCHES, prepare_pair, cases, verify_run, analyze)
