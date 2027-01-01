"""BLK-015. Keep the fixed push loop and specialize only the hash buffer."""

import json

from scripts.blk015 import ROOT, sha
from scripts.lazy_owners import verified_samples
from scripts.outside_owners import prepare, stats
from scripts.owner_inline import cases as prior_cases
from scripts.sustained_owners import execute
from scripts.verify_blk015 import require

QUERIES = (
    "BLK-015 Apple M6 CPU query_owners inline push buffer eight hashes Vec fallback",
    "BLK-015 shared mutable slice regression sparse full matches long mixed fixed writer failures",
)
SELECTED = {"01-512", "01-64", "01-mix", "01-group", "02-64", "64-mix", "short-4",
            "long-read", "loaded", "early", "deep", "edge-576-512", "edge-577-512", "edge-577-576"}
PATCHES = ("fixed.patch", "pushed.patch", "outside-harness.patch", "outside_tests.rs",
           "chain_tests.rs", "second_tests.rs", "fixed_tests.rs", "inline_tests.rs")


def prepare_pair(crate):
    prepare(crate, ("fixed", "pushed"), 'include!("../chain_tests.rs");\n'
            'const LOCAL_SECOND: bool = true;\ninclude!("../second_tests.rs");\n'
            'include!("../fixed_tests.rs");\n')
    src = crate / "src"
    # Round the expected depth for the last partial block of a 576-token prompt.
    scheduled = src / "scheduled.rs"
    text = scheduled.read_text()
    require(text.count("d.min(prompt - 1)") == 1, "unexpected depth calculation")
    scheduled.write_text(text.replace("d.min(prompt - 1)", "d.min((prompt - 1) / 64 * 64)"))
    with (src / "main.rs").open("a") as entry:
        entry.write('\n#[cfg(test)] use pushed as inline;\n')
        entry.write('\n#[cfg(test)]\nmod allocation_tests { include!("../inline_tests.rs"); }\n')
    base = (src / "fixed.rs").read_text()
    candidate = (src / "pushed.rs").read_text()
    start = candidate.index("        // Monomorphize")
    body = candidate.index("                prompt_blks.push(first_h);", start)
    end = candidate.index("\n            }};", body)
    suffix = candidate.index("\n    }\n}", end)
    original = "        let mut prompt_blks = Vec::with_capacity(blocks.len());\n"
    # The test-only unlock probe is injected at a fixed indentation by prepare().
    loop = "\n".join(line if "tests::unlocked(self)" in line else line[8:]
                     for line in candidate[body:end].splitlines())
    require(candidate[:start] + original + loop + candidate[suffix:] == base,
            "changes outside the buffer dispatch")


def cases(codes="LFP"):
    for case in prior_cases(codes):
        if case[0] in SELECTED:
            yield case


def analyze(rows):
    return stats(rows, "LFP", comparisons=("LF", "LP", "FP"), design=cases)


def verify_run(folder):
    raw, mode, summary = verified_samples(folder)
    source = json.loads((folder / "source.json").read_text())
    for name in PATCHES:
        require(source["patches"][name] == sha((ROOT / "benchmarks/cpu-owners" / name).read_bytes()),
                "incorrect implementation or harness")
    require(mode == "pushed" and analyze(raw) == summary, "push summary mismatch")
    return summary


if __name__ == "__main__":
    execute(__doc__, QUERIES, PATCHES, prepare_pair, cases, verify_run, analyze)
