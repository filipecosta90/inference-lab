"""BLK-015. Compute exactly three block hashes before acquiring the guard."""

import json

from scripts.blk015 import ROOT, sha
from scripts.lazy_owners import verified_samples
from scripts.outside_owners import prepare, stats
from scripts.owner_campaign import execute
from scripts.owner_pulse import cases as paired
from scripts.owner_triple import LIMIT_EDITS, PATCHES as ORIGINAL, build_input
from scripts.verify_blk015 import require

QUERIES = (
    "BLK-015 Apple M6 CPU query_owners precompute three hashes before read lock writer p95",
    "BLK-015 third scalar miss early divergence four readers burst regression failures",
)
PATCHES = ("blockpre.patch", *ORIGINAL[1:])
# Readers, slots per rank, resident length, prompt length, write length, miss, depth label.
SHAPES = {
    **{f"{depth}-{kind}": (readers, slots, 1024, 193, 128, int(level < 0), max(0, level))
       for depth, level in (("miss", -1), ("early", 0), ("diverge", 1), ("third", 2))
       for kind, readers, slots in (("one", 1, 1), ("four", 4, 23), ("sparse", 4, 1))},
    "tail": (4, 23, 1024, 256, 128, 0, 2),
    "next": (4, 23, 1024, 257, 128, 0, 3),
}


def specialize(crate, names):
    prepare(crate, names, 'const LOCAL_LIMIT: usize = 256;\ninclude!("../chain_tests.rs");\n'
            'const LOCAL_SECOND: bool = true;\ninclude!("../second_tests.rs");\n'
            'include!("../fixed_tests.rs");\ninclude!("../triple_tests.rs");\n')
    src = crate / "src"
    for name in LIMIT_EDITS:
        path = crate / name
        path.write_bytes(build_input(name, path.read_bytes()))
    counter = (crate / "inline_tests.rs").read_text().split("#[test]")[0]
    test = (crate / "triple_alloc.rs").read_text()
    for name in names:
        counter += f"mod {name} {{ use super::*;\n" + test.replace("crate::triple::", f"crate::{name}::") + "}\n"
    (src / "allocation_tests.rs").write_text(counter)
    with (src / "main.rs").open("a") as entry:
        entry.write('\n#[cfg(test)] mod allocation_tests;\n')
    path = src / "scheduled.rs"
    old = "let depths = DEPTHS.map(|d| if miss == 1 { 0 } else { d.min(prompt - 1) });"
    code = names[1][0].upper()
    s = path.read_text()
    for a, b in ((old, """
    let labels = if prompt <= 257 { [64, 128, 192, 256, 256] } else { DEPTHS };
    let depths = labels.map(|d| if miss == 1 { 0 } else { d.min((prompt - 1) / 64 * 64) });"""),
                 ("shape.len() == 3", "shape.len() == 4"),
                 ("'L' => evaluate!", "'E' => evaluate!(crate::slots::DpL1PrefixIndex::new()),\n"
                  "            'L' => evaluate!"),
                 (f"'{code}' => evaluate!", f"'{code}' | 'A' => evaluate!")):
        require(s.count(a) == 1, "unexpected Rust dispatch")
        s = s.replace(a, b)
    path.write_text(s)


def before(crate):
    specialize(crate, ("triple", "blockpre"))


def cases(codes="ETBA"):
    yield from paired(codes, shapes=SHAPES, shuffle=36)


def analyze(rows):
    return stats(rows, "ETBA", comparisons=("ET", "EB", "TB", "BA", "EA"), design=cases)


def replay(folder, patches, mode_name, analyze_run):
    raw, mode, summary = verified_samples(folder)
    source = json.loads((folder / "source.json").read_text())
    for name in patches:
        data = (ROOT / "benchmarks/cpu-owners" / name).read_bytes()
        require(source["patches"][name] == sha(build_input(name, data)), "incorrect build input")
    require(mode == mode_name and analyze_run(raw) == summary, "campaign summary mismatch")
    return summary


def verify_run(folder):
    return replay(folder, PATCHES, "before", analyze)


if __name__ == "__main__":
    execute(__doc__, QUERIES, PATCHES, before, cases, verify_run, analyze)
