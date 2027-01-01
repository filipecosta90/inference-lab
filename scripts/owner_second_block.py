"""BLK-015. Check block two under the read guard before extending the hash chain."""

import json

from scripts.blk015 import ROOT, sha
from scripts.lazy_owners import verified_samples
from scripts.outside_owners import cases, prepare, stats
from scripts.sustained_owners import execute
from scripts.verify_blk015 import require

QUERIES = (
    "BLK-015 Apple M6 CPU query_owners second block before unlocking paired slice early reader regression",
    "BLK-015 lazy hybrid chain lock reacquisition 64 token match partial blocks misses failures",
)
PATCHES = ("zipped.patch", "second.patch", "outside-harness.patch", "outside_tests.rs",
           "chain_tests.rs", "second_tests.rs")


def prepare_pair(crate):
    prepare(crate, ("zipped", "second"), 'include!("../chain_tests.rs");\n')
    src = crate / "src"
    base = (src / "zipped.rs").read_text()
    candidate = (src / "second.rs").read_text()
    start = candidate.index("        // Check the second complete strict block")
    end = candidate.index("        let mut gaps = 0;", start)
    require(candidate[:start] + candidate[end:] == base, "unexpected changes outside block two")
    for name in ("zipped", "second"):
        path = src / (name + ".rs")
        marker = 'include!("../chain_tests.rs");'
        tests = f'const LOCAL_SECOND: bool = {str(name == "second").lower()};\ninclude!("../second_tests.rs");'
        path.write_text(path.read_text().replace(marker, marker + "\n" + tests))


def analyze(rows):
    return stats(rows, "LZS", comparisons=("LZ", "LS", "ZS"))


def verify_run(folder):
    raw, mode, summary = verified_samples(folder)
    source = json.loads((folder / "source.json").read_text())
    for name in PATCHES:
        require(source["patches"][name] == sha((ROOT / "benchmarks/cpu-owners" / name).read_bytes()),
                "incorrect implementation or harness")
    require(mode == "second-block" and analyze(raw) == summary, "second block summary mismatch")
    return summary


if __name__ == "__main__":
    execute(__doc__, QUERIES, PATCHES, prepare_pair, lambda: cases("LZS"), verify_run, analyze)
