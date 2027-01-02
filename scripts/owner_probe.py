"""BLK-015. Preserve the eager miss probe before reusing the first block hash."""

import subprocess

from scripts.outside_owners import stats
from scripts.owner_bound import verify_run as replay
from scripts.owner_campaign import execute
from scripts.owner_first import PATCHES as DIRECT, SHAPES as PREVIOUS, first
from scripts.owner_index import TARGET
from scripts.owner_pulse import cases as paired
from scripts.verify_blk015 import require

QUERIES = (
    "BLK-015 Apple M6 CPU query_owners retain eager first-block miss probe reuse first hash writer p95",
    "BLK-015 65 token rank bound misses paired service lag burst regression failure",
)
PATCHES = (*DIRECT, "after-probe.patch")
SHAPES = {
    **PREVIOUS,
    "sparse-miss": (4, 1, 1024, 65, 128, 1, 0),
    "dense-miss": (4, 64, 1024, 65, 128, 1, 0),
    "first": (4, 23, 1024, 65, 128, 2, 4),
    "last": (4, 23, 1024, 65, 128, 4, 4),
}


def replace_once(path, old, new):
    text = path.read_text()
    require(text.count(old) == 1, "unexpected owner harness")
    path.write_text(text.replace(old, new))


def probe(crate):
    first(crate)
    src = crate / "src"
    code = (crate / TARGET).read_text()
    for args in (("-R", "first.patch"), ("after-probe.patch",)):
        subprocess.run(["git", "apply", "--whitespace=error", *args], cwd=crate, check=True)
    # Check that the only change to S is moving the direct scan below the probe.
    start = code.index("        if tokens.len() <= 2 * L1_HASH_BLK {", code.index("fn query_owners"))
    middle = code.index("        if !entries", start)
    end = code.index("        let max_strict", middle)
    guarded = (crate / TARGET).read_text()
    require(guarded == code[:start] + code[middle:end] + code[start:middle] + code[end:],
            "candidate differs outside probe order")
    index = guarded[guarded.index("const L1_HASH_BLK:"):guarded.index("impl PrefixSnapshot {")]
    (src / "guarded.rs").write_text(index + '#[cfg(test)]\nmod tests {\ninclude!("../bound_tests.rs");\n}\n')
    # The serial oracle already checks the slots index. Use its duplicate for G.
    replace_once(src / "main.rs", "use slots as two_pass;", "mod guarded;\nuse guarded as two_pass;")
    path = src / "scheduled.rs"
    replace_once(path, "'E' | 'C' => evaluate!(crate::two_pass::DpL1PrefixIndex::new()),",
                 "'E' => evaluate!(crate::slots::DpL1PrefixIndex::new()),\n"
                 "            'G' | 'A' => evaluate!(crate::guarded::DpL1PrefixIndex::new()),")
    replace_once(path, "'S' | 'A' => evaluate!", "'S' => evaluate!")


def cases(codes="ESGA"):
    for name, load, seed, order, trace, config in paired(codes, shapes=SHAPES, shuffle=40):
        trace["gaps_us"] = ([1530] + [10] * 7) * 64 if name.startswith("burst-") else [200] * 512
        yield name, load, seed, order, trace, config


def analyze(rows):
    return stats(rows, "ESGA", comparisons=("ES", "EG", "SG", "GA", "EA"), design=cases)


def verify_run(folder):
    return replay(folder, patches=PATCHES, label="probe", analysis=analyze)


if __name__ == "__main__":
    execute(__doc__, QUERIES, PATCHES, probe, cases, verify_run, analyze)
