"""BLK-015. Apply the per-rank upper bound directly to the eager query."""

import json
import subprocess

from scripts.blk015 import ROOT, sha
from scripts.lazy_owners import verified_samples
from scripts.outside_owners import stats
from scripts.owner_campaign import execute
from scripts.owner_index import TARGET
from scripts.owner_pulse import cases as paired
from scripts.owner_rank import layouts
from scripts.verify_blk015 import require

QUERIES = (
    "BLK-015 Apple M6 CPU query_owners eager skip saturated rank strict maximum all prompt lengths",
    "BLK-015 rank shared first last mixed occupancy misses writer p95 sparse regressions failures",
)
PATCHES = ("bound.patch", "bound_tests.rs", "outside-harness.patch", "lazy.patch")
# Reuse the slot layouts from owner_rank. The final depth is the full strict prefix.
SHAPES = {
    name: (readers, slots, max(1024, prompt), prompt, 128, layout, depth)
    for name, readers, slots, prompt, layout, depth in (
        ("shared", 4, 23, 193, 0, 4), ("dense", 4, 64, 193, 0, 4),
        ("sparse", 1, 1, 193, 0, 4), ("first", 4, 23, 193, 2, 4),
        ("last", 4, 23, 193, 4, 4), ("diverge", 4, 23, 193, 0, 1),
        ("miss", 4, 23, 193, 1, 0), ("one-block", 4, 23, 65, 0, 4),
        ("boundary", 4, 23, 257, 0, 4), ("short-mix", 4, 23, 513, 0, None),
        ("long-deep", 4, 23, 32769, 0, 4), ("long-mix", 4, 23, 32769, 0, None),
        ("long-early", 4, 23, 32769, 0, 0), ("long-last", 4, 23, 32769, 6, 4),
    )
}


def bound(crate, *, single=False):
    # The common builder created the lazy control. Undo its patch before
    # applying the small candidate to the original slot-based owner index.
    for args in (("-R", "lazy.patch"), ("bound.patch",), ("outside-harness.patch",)):
        subprocess.run(["git", "apply", "--whitespace=error", *args], cwd=crate, check=True)
    if single:
        subprocess.run(["git", "apply", "--whitespace=error", "first.patch"], cwd=crate, check=True)
    src = crate / "src"
    code = (crate / TARGET).read_text()
    index = code[code.index("const L1_HASH_BLK:"):code.index("impl PrefixSnapshot {")]
    (src / "bound.rs").write_text(index + '#[cfg(test)]\nmod tests {\ninclude!("../bound_tests.rs");\n}\n')
    # The two extra oracle instances are exact copies of the benchmark arms.
    for name in ("main.rs", "scheduled.rs"):
        path = src / name
        s = path.read_text().replace("mod two_pass;", "use slots as two_pass;").replace("batched", "bound")
        path.write_text(s)
    path = src / "scheduled.rs"
    s = path.read_text()
    for old, new in (("shape.len() == 3", "shape.len() == 4"),
                     ("'T' => evaluate!", "'E' | 'C' => evaluate!"),
                     ("'B' => evaluate!", "'S' | 'A' => evaluate!"),
                     ("let depths = DEPTHS.map(|d| if miss == 1 { 0 } else { d.min(prompt - 1) });", """
    let full = (prompt - 1) / 64 * 64;
    let labels = if prompt <= 513 { [64, 128, 192, 256, full] }
                 else { [64, 512, 4096, 16384, full] };
    let depths = labels.map(|d| if miss == 1 { 0 } else { d.min(full) });""")):
        require(s.count(old) == 1, "unexpected Rust harness")
        s = s.replace(old, new)
    path.write_text(s)
    layouts(crate)


def cases(codes="ECSA"):
    yield from paired(codes, shapes=SHAPES, shuffle=38)


def analyze(rows):
    return stats(rows, "ECSA", comparisons=("ES", "EC", "SA", "CA", "EA"), design=cases)


def verify_run(folder, *, patches=PATCHES, label="bound", analysis=analyze):
    raw, mode, summary = verified_samples(folder, patch_name="bound.patch")
    source = json.loads((folder / "source.json").read_text())
    for name in patches:
        data = (ROOT / "benchmarks/cpu-owners" / name).read_bytes()
        require(source["patches"][name] == sha(data), "incorrect build input")
    require(mode == label and analysis(raw) == summary, "campaign summary mismatch")
    return summary


if __name__ == "__main__":
    execute(__doc__, QUERIES, PATCHES, bound, cases, verify_run, analyze)
